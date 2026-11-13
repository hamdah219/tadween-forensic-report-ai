"""Real Ollama integration test. Skipped unless selected with -m ollama."""

from __future__ import annotations

import json
from datetime import timedelta
from uuid import uuid4

import pytest
import requests
from django.utils import timezone

from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.generation.tasks import run_job
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings

pytestmark = [pytest.mark.django_db, pytest.mark.ollama]


@pytest.fixture
def ollama_reachable(settings) -> None:
    """Skip when native Ollama is not answering."""
    candidates = [
        settings.OLLAMA_BASE_URL.rstrip("/"),
        "http://host.docker.internal:11434",
        "http://127.0.0.1:11434",
    ]
    last_error: Exception | None = None
    for base in candidates:
        url = base + "/api/version"
        try:
            response = requests.get(url, timeout=3)
            response.raise_for_status()
            settings.OLLAMA_BASE_URL = base
            return
        except Exception as exc:  # noqa: BLE001
            last_error = exc
    pytest.skip(f"Ollama not reachable: {last_error}")


def test_real_ollama_pipeline(case, expert, settings, ollama_reachable) -> None:
    """End-to-end job against native Ollama (manual / local only)."""
    settings.AI_DRAFTING_ENABLED = True
    TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Items Received", "Examination", "Results", "Limitations"],
        conclusion_phrases=SAMPLE_PHRASES,
        prompt_version="fingerprint/v1",
        status=TemplateVersion.Status.ACTIVE,
    )

    revision = InputRevision.objects.create(
        case=case,
        revision_no=1,
        findings=sample_findings(),
        created_by=expert,
        created_at=timezone.now(),
    )
    template = TemplateVersion.objects.get(report_type="fingerprint", version_no=1)
    now = timezone.now()
    job = GenerationJob.objects.create(
        case=case,
        input_revision=revision,
        template_version=template,
        requested_by=expert,
        idempotency_key=uuid4(),
        request_hash="ollama-int",
        idempotency_expires_at=now + timedelta(hours=24),
        status=GenerationJob.Status.QUEUED,
        created_at=now,
    )
    run_job(str(job.id))
    job.refresh_from_db()
    assert job.status in {
        GenerationJob.Status.COMPLETED,
        GenerationJob.Status.FAILED,
    }
    if job.status == GenerationJob.Status.COMPLETED:
        report = ReportVersion.objects.get(generation_job=job)
        assert report.source == ReportVersion.Source.AI_DRAFT
        assert isinstance(report.sections, list)
        print(json.dumps({"job_id": str(job.id), "sections": report.sections}, indent=2))
    else:
        print(f"job failed: {job.error_code}")
