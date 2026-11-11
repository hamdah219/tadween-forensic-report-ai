"""Create generation jobs with queue limit, idempotency, and send-after-commit."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

import redis
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.accounts.permissions import can_edit_findings, can_view_case
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.report_templates.models import TemplateVersion

logger = logging.getLogger(__name__)

# Fixed advisory lock key for the generation waiting-job limit (Section C I1).
GENERATION_QUEUE_LOCK_KEY = 74123001


@dataclass
class JobCreateResult:
    """Outcome of create_generation_job."""

    status_code: int
    body: dict[str, Any]
    headers: dict[str, str] | None = None


def compute_request_hash(
    *,
    case_id: str,
    report_type: str,
    input_revision_id: str,
    template_version_id: str,
) -> str:
    """Return a stable hash of the I1 request body fields."""
    payload = json.dumps(
        {
            "case_id": str(case_id),
            "report_type": report_type,
            "input_revision_id": str(input_revision_id),
            "template_version_id": str(template_version_id),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def job_created_body(job: GenerationJob) -> dict[str, Any]:
    """Build the I1 success body."""
    return {
        "job_id": str(job.id),
        "status": job.status,
        "poll_url": f"/api/v1/generation-jobs/{job.id}",
        "created_at": job.created_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def redis_is_available() -> bool:
    """Return True when redis answers PING."""
    client = None
    try:
        client = redis.Redis.from_url(settings.REDIS_URL)
        return bool(client.ping())
    except Exception:
        logger.exception("Redis unavailable for generation queue")
        return False
    finally:
        if client is not None:
            client.close()


def _waiting_job_count() -> int:
    """Count jobs still waiting (status queued)."""
    return GenerationJob.objects.filter(status=GenerationJob.Status.QUEUED).count()


def _acquire_queue_lock() -> None:
    """Take a transaction-scoped PostgreSQL advisory lock for the queue limit."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [GENERATION_QUEUE_LOCK_KEY])


def create_generation_job(
    *,
    user: AbstractBaseUser,
    idempotency_key_raw: str | None,
    body: dict[str, Any],
) -> JobCreateResult:
    """
    Validate and enqueue a generation job (Section C I1).

    The Celery task is sent only after the insert commits.
    """
    from apps.generation.tasks import run_job

    if not settings.AI_DRAFTING_ENABLED:
        # Interim: template-only drafting arrives in the next step.
        return JobCreateResult(
            status_code=409,
            body={
                "error": {
                    "code": "validation_error",
                    "message": (
                        "AI drafting is disabled. Use template-only drafting on the case page."
                    ),
                    "fields": {"AI_DRAFTING_ENABLED": ["false"]},
                }
            },
        )

    if not idempotency_key_raw:
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "Idempotency-Key header is required",
                    "fields": {"Idempotency-Key": ["Required"]},
                }
            },
        )
    try:
        idempotency_key = uuid.UUID(str(idempotency_key_raw))
    except (ValueError, TypeError, AttributeError):
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "Idempotency-Key must be a UUID",
                    "fields": {"Idempotency-Key": ["Invalid UUID"]},
                }
            },
        )

    fields: dict[str, list[str]] = {}
    case_id = body.get("case_id")
    report_type = body.get("report_type")
    input_revision_id = body.get("input_revision_id")
    template_version_id = body.get("template_version_id")
    if not case_id:
        fields.setdefault("case_id", []).append("Required")
    if not report_type:
        fields.setdefault("report_type", []).append("Required")
    if input_revision_id in (None, ""):
        fields.setdefault("input_revision_id", []).append("Required")
    if template_version_id in (None, ""):
        fields.setdefault("template_version_id", []).append("Required")
    if fields:
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "Invalid request",
                    "fields": fields,
                }
            },
        )

    try:
        case_uuid = UUID(str(case_id))
    except (ValueError, TypeError, AttributeError):
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "case_id must be a UUID",
                    "fields": {"case_id": ["Invalid UUID"]},
                }
            },
        )

    req_hash = compute_request_hash(
        case_id=str(case_uuid),
        report_type=str(report_type),
        input_revision_id=str(input_revision_id),
        template_version_id=str(template_version_id),
    )

    now = timezone.now()
    existing = (
        GenerationJob.objects.filter(
            requested_by=user,
            idempotency_key=idempotency_key,
            idempotency_expires_at__gt=now,
        )
        .select_related("case")
        .first()
    )
    if existing is not None:
        if existing.request_hash == req_hash:
            return JobCreateResult(status_code=200, body=job_created_body(existing))
        return JobCreateResult(
            status_code=409,
            body={
                "error": {
                    "code": "idempotency_conflict",
                    "message": "Idempotency-Key was reused with a different body",
                    "fields": {},
                }
            },
        )

    case = Case.objects.filter(pk=case_uuid).select_related("section").first()
    if case is None:
        return JobCreateResult(
            status_code=404,
            body={
                "error": {
                    "code": "not_found",
                    "message": "Case not found",
                    "fields": {},
                }
            },
        )
    if not can_edit_findings(user, case):
        # Permission on the case for creating a draft: assigned expert.
        if not can_view_case(user, case):
            return JobCreateResult(
                status_code=404,
                body={
                    "error": {
                        "code": "not_found",
                        "message": "Case not found",
                        "fields": {},
                    }
                },
            )
        return JobCreateResult(
            status_code=403,
            body={
                "error": {
                    "code": "forbidden",
                    "message": "Only the assigned expert can create a generation job",
                    "fields": {},
                }
            },
        )

    if case.report_type != str(report_type):
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "report_type does not match the case",
                    "fields": {"report_type": ["Does not match case.report_type"]},
                }
            },
        )

    revision = InputRevision.objects.filter(pk=input_revision_id, case=case).first()
    if revision is None:
        return JobCreateResult(
            status_code=404,
            body={
                "error": {
                    "code": "not_found",
                    "message": "Input revision not found",
                    "fields": {},
                }
            },
        )
    latest = (
        InputRevision.objects.filter(case=case)
        .order_by("-revision_no")
        .values_list("id", flat=True)
        .first()
    )
    if latest != revision.id:
        return JobCreateResult(
            status_code=409,
            body={
                "error": {
                    "code": "revision_not_latest",
                    "message": "input_revision_id is not the latest revision for this case",
                    "fields": {},
                }
            },
        )

    notes = ""
    if isinstance(revision.findings, dict):
        notes = revision.findings.get("examiner_notes", "") or ""
    if not isinstance(notes, str):
        notes = ""
    if len(notes) > settings.INPUT_CHAR_LIMIT:
        return JobCreateResult(
            status_code=413,
            body={
                "error": {
                    "code": "input_too_large",
                    "message": (f"examiner_notes exceeds {settings.INPUT_CHAR_LIMIT} characters"),
                    "fields": {"examiner_notes": ["Too long"]},
                }
            },
        )

    template = TemplateVersion.objects.filter(pk=template_version_id).first()
    if template is None:
        return JobCreateResult(
            status_code=404,
            body={
                "error": {
                    "code": "not_found",
                    "message": "Template version not found",
                    "fields": {},
                }
            },
        )
    if template.report_type != case.report_type:
        return JobCreateResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "template_version_id does not match the case report type",
                    "fields": {"template_version_id": ["Wrong report type"]},
                }
            },
        )

    if not redis_is_available():
        return JobCreateResult(
            status_code=503,
            body={
                "error": {
                    "code": "queue_unavailable",
                    "message": "The generation queue is unavailable",
                    "fields": {},
                }
            },
        )

    send_failed: list[str] = []

    def _enqueue(job_id: str) -> None:
        try:
            run_job.delay(job_id)
        except Exception:
            logger.exception("Failed to enqueue generation job %s", job_id)
            GenerationJob.objects.filter(pk=job_id).update(
                status=GenerationJob.Status.FAILED,
                error_code="queue_unavailable",
                finished_at=timezone.now(),
            )
            send_failed.append(job_id)

    try:
        with transaction.atomic():
            _acquire_queue_lock()
            waiting = _waiting_job_count()
            if waiting >= settings.QUEUE_LIMIT:
                return JobCreateResult(
                    status_code=503,
                    body={
                        "error": {
                            "code": "queue_full",
                            "message": "queue full, retry later",
                            "fields": {},
                        }
                    },
                    headers={"Retry-After": "30"},
                )

            job = GenerationJob.objects.create(
                case=case,
                input_revision=revision,
                template_version=template,
                requested_by=user,
                idempotency_key=idempotency_key,
                request_hash=req_hash,
                idempotency_expires_at=now + timedelta(hours=24),
                status=GenerationJob.Status.QUEUED,
                created_at=now,
            )
            job_id = str(job.id)
            transaction.on_commit(lambda: _enqueue(job_id))
    except IntegrityError:
        raced = (
            GenerationJob.objects.filter(
                requested_by=user,
                idempotency_key=idempotency_key,
            )
            .order_by("-created_at")
            .first()
        )
        if raced is not None and raced.request_hash == req_hash:
            return JobCreateResult(status_code=200, body=job_created_body(raced))
        return JobCreateResult(
            status_code=409,
            body={
                "error": {
                    "code": "idempotency_conflict",
                    "message": "Idempotency-Key was reused with a different body",
                    "fields": {},
                }
            },
        )

    if send_failed:
        return JobCreateResult(
            status_code=503,
            body={
                "error": {
                    "code": "queue_unavailable",
                    "message": "The generation queue is unavailable",
                    "fields": {},
                }
            },
        )

    return JobCreateResult(status_code=202, body=job_created_body(job))


def serialize_job(job: GenerationJob) -> dict[str, Any]:
    """Build the I2 poll body for a generation job."""
    body: dict[str, Any] = {
        "job_id": str(job.id),
        "status": job.status,
    }
    if job.status == GenerationJob.Status.COMPLETED:
        report = getattr(job, "report_version", None)
        sections = report.sections if report is not None else []
        body["sections"] = sections
        body["versions"] = {
            "model": job.model or "",
            "prompt": job.prompt_version or "",
            "template": str(job.template_version_id),
            "application": getattr(settings, "APPLICATION_VERSION", "0.1.0"),
        }
    elif job.status == GenerationJob.Status.FAILED:
        body["error"] = {
            "code": job.error_code or "invalid_output",
            "message": _failure_message(job.error_code),
            "fields": {},
        }
    return body


def _failure_message(code: str | None) -> str:
    """Return a short message for a job failure code."""
    messages = {
        "ollama_timeout": (
            "Drafting timed out. Write the draft manually. Your findings are saved."
        ),
        "ollama_unavailable": (
            "The model is unavailable. Write the draft manually. Your findings are saved."
        ),
        "invalid_output": "The draft failed validation. Regenerate from the latest findings.",
        "invented_fact": "The draft invented facts. Regenerate from the latest findings.",
        "critical_content_missing": (
            "Required content was missing. Regenerate from the latest findings."
        ),
        "queue_unavailable": "The generation queue is unavailable. Try again later.",
    }
    return messages.get(code or "", "Generation failed.")
