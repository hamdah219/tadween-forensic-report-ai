"""Tests for generation job API I1/I2 and the SIMULATED Celery task."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.generation.services import create_generation_job
from apps.generation.tasks import run_job
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion

pytestmark = pytest.mark.django_db


@pytest.fixture
def ai_enabled(settings) -> None:
    """Turn on AI drafting for I1 success paths."""
    settings.AI_DRAFTING_ENABLED = True


@pytest.fixture
def api(expert: object) -> APIClient:
    """Authenticated API client as the assigned expert."""
    client = APIClient()
    client.force_authenticate(user=expert)
    return client


def _body(case: Case, revision: InputRevision, template: TemplateVersion) -> dict:
    """Build a valid I1 JSON body."""
    return {
        "case_id": str(case.id),
        "report_type": case.report_type,
        "input_revision_id": revision.id,
        "template_version_id": template.id,
    }


def _post(api: APIClient, payload: dict, key: str | None = None):
    """POST /api/v1/generation-jobs with an optional Idempotency-Key."""
    headers = {}
    if key is not None:
        headers["HTTP_IDEMPOTENCY_KEY"] = key
    return api.post(
        reverse("api_create_generation_job"),
        payload,
        format="json",
        **headers,
    )


def test_i1_requires_authentication(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
) -> None:
    """Unauthenticated POST returns 401 not_authenticated."""
    client = APIClient()
    response = client.post(
        reverse("api_create_generation_job"),
        _body(case, revision, template),
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_i1_validation_error_missing_fields(api: APIClient, ai_enabled: None) -> None:
    """Missing body fields return 400 validation_error."""
    response = _post(api, {}, key=str(uuid4()))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "case_id" in response.json()["error"]["fields"]


def test_i1_validation_error_missing_idempotency_key(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    ai_enabled: None,
) -> None:
    """Missing Idempotency-Key returns 400 validation_error."""
    response = _post(api, _body(case, revision, template), key=None)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_i1_forbidden_for_non_expert(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    supervisor: object,
    ai_enabled: None,
) -> None:
    """A supervisor who can view but not edit gets 403."""
    from apps.accounts.models import UserRole

    UserRole.objects.create(
        user=supervisor,
        section=case.section,
        role=UserRole.Role.SUPERVISOR,
    )
    client = APIClient()
    client.force_authenticate(user=supervisor)
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay"):
            response = _post(
                client,
                _body(case, revision, template),
                key=str(uuid4()),
            )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_i1_not_found_unknown_case(
    api: APIClient,
    revision: InputRevision,
    template: TemplateVersion,
    ai_enabled: None,
) -> None:
    """Unknown case_id returns 404 not_found."""
    payload = {
        "case_id": str(uuid4()),
        "report_type": "fingerprint",
        "input_revision_id": revision.id,
        "template_version_id": template.id,
    }
    response = _post(api, payload, key=str(uuid4()))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_i1_revision_not_latest(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    ai_enabled: None,
) -> None:
    """Stale input_revision_id returns 409 revision_not_latest."""
    InputRevision.objects.create(
        case=case,
        revision_no=2,
        findings={"examiner_notes": "newer"},
        created_by=expert,
        created_at=timezone.now(),
    )
    with patch("apps.generation.services.redis_is_available", return_value=True):
        response = _post(api, _body(case, revision, template), key=str(uuid4()))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "revision_not_latest"


def test_i1_input_too_large(
    api: APIClient,
    case: Case,
    template: TemplateVersion,
    expert: object,
    ai_enabled: None,
    settings,
) -> None:
    """Stored examiner_notes over the limit return 413 input_too_large."""
    oversized = InputRevision(
        case=case,
        revision_no=1,
        findings={"examiner_notes": "x" * (settings.INPUT_CHAR_LIMIT + 1)},
        created_by=expert,
        created_at=timezone.now(),
    )
    InputRevision.objects.bulk_create([oversized])
    oversized = InputRevision.objects.get(case=case, revision_no=1)
    with patch("apps.generation.services.redis_is_available", return_value=True):
        response = _post(api, _body(case, oversized, template), key=str(uuid4()))
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "input_too_large"


@pytest.mark.django_db(transaction=True)
def test_i1_notes_at_limit_accepted(
    api: APIClient,
    case: Case,
    template: TemplateVersion,
    expert: object,
    ai_enabled: None,
    settings,
) -> None:
    """examiner_notes of exactly INPUT_CHAR_LIMIT is accepted."""
    revision = InputRevision.objects.create(
        case=case,
        revision_no=1,
        findings={"examiner_notes": "y" * settings.INPUT_CHAR_LIMIT},
        created_by=expert,
        created_at=timezone.now(),
    )
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay") as delay:
            response = _post(api, _body(case, revision, template), key=str(uuid4()))
    assert response.status_code == 202
    delay.assert_called_once()


def test_i1_queue_full_at_eleventh_job(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    ai_enabled: None,
    settings,
) -> None:
    """The 11th waiting job returns 503 queue_full with Retry-After 30."""
    now = timezone.now()
    for _ in range(settings.QUEUE_LIMIT):
        GenerationJob.objects.create(
            case=case,
            input_revision=revision,
            template_version=template,
            requested_by=expert,
            idempotency_key=uuid4(),
            request_hash=str(uuid4()),
            idempotency_expires_at=now + timedelta(hours=24),
            status=GenerationJob.Status.QUEUED,
            created_at=now,
        )
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay"):
            response = _post(api, _body(case, revision, template), key=str(uuid4()))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "queue_full"
    assert response["Retry-After"] == "30"


def test_i1_queue_unavailable_when_redis_down(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    ai_enabled: None,
) -> None:
    """Redis down before enqueue returns 503 queue_unavailable."""
    with patch("apps.generation.services.redis_is_available", return_value=False):
        response = _post(api, _body(case, revision, template), key=str(uuid4()))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "queue_unavailable"


def test_i1_idempotency_same_key_same_body(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    ai_enabled: None,
) -> None:
    """Same Idempotency-Key and body returns 200 with the existing job."""
    key = str(uuid4())
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay"):
            first = _post(api, _body(case, revision, template), key=key)
            second = _post(api, _body(case, revision, template), key=key)
    assert first.status_code == 202
    assert second.status_code == 200
    assert first.json()["job_id"] == second.json()["job_id"]


def test_i1_idempotency_conflict(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    ai_enabled: None,
) -> None:
    """Same Idempotency-Key with a different body returns 409."""
    key = str(uuid4())
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay"):
            first = _post(api, _body(case, revision, template), key=key)
            other = _body(case, revision, template)
            other["report_type"] = "fingerprint"
            # Change template id to alter the hash while staying on same case type.
            other_template = TemplateVersion.objects.create(
                report_type="fingerprint",
                version_no=2,
                form_schema={},
                section_list=[],
                conclusion_phrases={},
                prompt_version="v2",
                status=TemplateVersion.Status.ACTIVE,
            )
            other["template_version_id"] = other_template.id
            second = _post(api, other, key=key)
    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "idempotency_conflict"


def test_i1_ai_disabled_returns_409(
    api: APIClient,
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    settings,
) -> None:
    """When AI_DRAFTING_ENABLED is false, POST returns 409 with a clear message."""
    settings.AI_DRAFTING_ENABLED = False
    response = _post(api, _body(case, revision, template), key=str(uuid4()))
    assert response.status_code == 409
    assert "AI drafting is disabled" in response.json()["error"]["message"]


@pytest.mark.django_db(transaction=True)
def test_advisory_lock_one_202_one_503(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    settings,
) -> None:
    """Two simultaneous POSTs at 9 waiting jobs yield one 202 and one 503."""
    settings.AI_DRAFTING_ENABLED = True
    settings.QUEUE_LIMIT = 10
    now = timezone.now()
    for _ in range(9):
        GenerationJob.objects.create(
            case=case,
            input_revision=revision,
            template_version=template,
            requested_by=expert,
            idempotency_key=uuid4(),
            request_hash=str(uuid4()),
            idempotency_expires_at=now + timedelta(hours=24),
            status=GenerationJob.Status.QUEUED,
            created_at=now,
        )

    payload = _body(case, revision, template)
    keys = [str(uuid4()), str(uuid4())]

    def _once(key: str) -> int:
        from django.db import close_old_connections

        close_old_connections()
        try:
            client = APIClient()
            client.force_authenticate(user=expert)
            with patch("apps.generation.services.redis_is_available", return_value=True):
                with patch("apps.generation.tasks.run_job.delay"):
                    response = client.post(
                        reverse("api_create_generation_job"),
                        payload,
                        format="json",
                        HTTP_IDEMPOTENCY_KEY=key,
                    )
            return response.status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(_once, keys))
    assert sorted(statuses) == [202, 503]
    assert GenerationJob.objects.filter(status=GenerationJob.Status.QUEUED).count() == 10


@pytest.mark.django_db(transaction=True)
def test_task_sent_only_after_commit(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    settings,
) -> None:
    """If the outer transaction rolls back, run_job.delay is not called."""
    settings.AI_DRAFTING_ENABLED = True
    calls: list[object] = []

    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch(
            "apps.generation.tasks.run_job.delay",
            side_effect=lambda *args, **kwargs: calls.append(args),
        ):
            with pytest.raises(RuntimeError):
                with transaction.atomic():
                    result = create_generation_job(
                        user=expert,
                        idempotency_key_raw=str(uuid4()),
                        body=_body(case, revision, template),
                    )
                    assert result.status_code == 202
                    raise RuntimeError("force rollback")
    assert calls == []
    assert GenerationJob.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_task_sent_after_successful_commit(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    settings,
) -> None:
    """A successful create calls run_job.delay once after commit."""
    settings.AI_DRAFTING_ENABLED = True
    with patch("apps.generation.services.redis_is_available", return_value=True):
        with patch("apps.generation.tasks.run_job.delay") as delay:
            result = create_generation_job(
                user=expert,
                idempotency_key_raw=str(uuid4()),
                body=_body(case, revision, template),
            )
    assert result.status_code == 202
    delay.assert_called_once()


def test_simulated_task_completes_with_placeholder(
    job: GenerationJob,
) -> None:
    """SIMULATED task marks the job completed and stores a placeholder draft."""
    run_job(str(job.id))
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.COMPLETED
    assert job.model == "SIMULATED"
    report = ReportVersion.objects.get(generation_job=job)
    assert "SIMULATED" in report.sections[0]["heading"]


def test_i2_returns_completed_draft(
    api: APIClient,
    job: GenerationJob,
) -> None:
    """GET job after the SIMULATED task returns sections and versions."""
    run_job(str(job.id))
    response = api.get(reverse("api_get_generation_job", args=[job.id]))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["sections"][0]["heading"] == "SIMULATED"
    assert "versions" in body
