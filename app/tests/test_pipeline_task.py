"""Tests for generation.run_job.v1 with mocked Ollama."""

from __future__ import annotations

import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.utils import timezone

from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.generation.ollama_client import OllamaClientError, OllamaResult
from apps.generation.tasks import run_job
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings

pytestmark = pytest.mark.django_db


def _rich_template(db) -> TemplateVersion:
    """Active template with full conclusion phrases."""
    return TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Items Received", "Examination", "Results", "Limitations"],
        conclusion_phrases=SAMPLE_PHRASES,
        prompt_version="fingerprint/v1",
        status=TemplateVersion.Status.ACTIVE,
    )


def _job_for(
    case,
    expert,
    template: TemplateVersion,
    findings: dict | None = None,
) -> GenerationJob:
    """Create a queued job with a findings revision."""
    revision = InputRevision.objects.create(
        case=case,
        revision_no=1,
        findings=findings or sample_findings(),
        created_by=expert,
        created_at=timezone.now(),
    )
    now = timezone.now()
    return GenerationJob.objects.create(
        case=case,
        input_revision=revision,
        template_version=template,
        requested_by=expert,
        idempotency_key=uuid4(),
        request_hash="hash",
        idempotency_expires_at=now + timedelta(hours=24),
        status=GenerationJob.Status.QUEUED,
        created_at=now,
    )


def _ai_response_json() -> str:
    """Minimal model JSON that merge_conclusions can complete."""
    return json.dumps(
        {
            "sections": [
                {
                    "heading": "Items Received",
                    "text": "Item E01: Glass tumbler from kitchen counter Loc A.",
                    "source_references": ["E01"],
                },
                {
                    "heading": "Examination",
                    "text": "Item E01 was examined according to the laboratory method.",
                    "source_references": ["E01"],
                },
                {
                    "heading": "Results",
                    "text": (
                        "Latent print L1 is of no value for comparison. "
                        "Latent print L2 is of value for comparison."
                    ),
                    "source_references": ["L1", "L2"],
                },
                {
                    "heading": "Limitations",
                    "text": (
                        "Results relate only to the items examined. "
                        "Laboratory standard limitations per SOP. "
                        "Smearing on latent L1 may have resulted from handling before recovery."
                    ),
                    "source_references": [],
                },
            ]
        }
    )


def _ollama_ok() -> OllamaResult:
    return OllamaResult(
        response_text=_ai_response_json(),
        prompt_eval_count=100,
        eval_count=50,
        total_duration_ns=1_500_000_000,
        load_duration_ns=1,
        eval_duration_ns=1,
        raw={},
    )


def test_success_saves_ai_draft(case, expert, settings) -> None:
    """Mocked Ollama success saves an ai_draft ReportVersion."""
    settings.AI_DRAFTING_ENABLED = True
    template = _rich_template(None)
    job = _job_for(case, expert, template)
    with patch("apps.generation.eval_pipeline.generate", return_value=_ollama_ok()):
        run_job(str(job.id))
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.COMPLETED
    assert job.model == settings.OLLAMA_MODEL
    report = ReportVersion.objects.get(generation_job=job)
    assert report.source == ReportVersion.Source.AI_DRAFT
    assert any(section["heading"] == "Conclusions" for section in report.sections)


@pytest.mark.parametrize(
    ("exc", "code"),
    [
        (OllamaClientError("ollama_timeout", "t"), "ollama_timeout"),
        (OllamaClientError("ollama_unavailable", "u"), "ollama_unavailable"),
        (OllamaClientError("invalid_output", "i"), "invalid_output"),
    ],
)
def test_failure_codes_stored(case, expert, settings, exc, code) -> None:
    """Each mapped Ollama failure code is stored on the job."""
    settings.AI_DRAFTING_ENABLED = True
    template = _rich_template(None)
    job = _job_for(case, expert, template)
    with patch("apps.generation.eval_pipeline.generate", side_effect=exc):
        run_job(str(job.id))
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.FAILED
    assert job.error_code == code
    assert not ReportVersion.objects.filter(generation_job=job).exists()


def test_invented_fact_failure(case, expert, settings) -> None:
    """Validator invented_fact is stored when the draft adds a microscope."""
    settings.AI_DRAFTING_ENABLED = True
    template = _rich_template(None)
    job = _job_for(case, expert, template)
    bad = json.loads(_ai_response_json())
    bad["sections"][1]["text"] += " Examined under a high-resolution microscope."
    result = OllamaResult(
        response_text=json.dumps(bad),
        prompt_eval_count=10,
        eval_count=5,
        total_duration_ns=1,
        load_duration_ns=1,
        eval_duration_ns=1,
        raw={},
    )
    with patch("apps.generation.eval_pipeline.generate", return_value=result):
        run_job(str(job.id))
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.FAILED
    assert job.error_code == "invented_fact"


def test_newer_revision_supersedes(case, expert, settings) -> None:
    """A newer revision during the job marks superseded and saves nothing."""
    settings.AI_DRAFTING_ENABLED = True
    template = _rich_template(None)
    job = _job_for(case, expert, template)

    def _generate_and_bump(*args, **kwargs):
        InputRevision.objects.create(
            case=case,
            revision_no=2,
            findings=sample_findings(examiner_notes="newer edit"),
            created_by=expert,
            created_at=timezone.now(),
        )
        return _ollama_ok()

    with patch("apps.generation.eval_pipeline.generate", side_effect=_generate_and_bump):
        run_job(str(job.id))
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.SUPERSEDED
    assert not ReportVersion.objects.filter(generation_job=job).exists()


def test_ai_disabled_template_only_no_ollama(case, expert, settings) -> None:
    """AI_DRAFTING_ENABLED=false saves template_only and does not call Ollama."""
    settings.AI_DRAFTING_ENABLED = False
    template = _rich_template(None)
    job = _job_for(case, expert, template)
    with patch("apps.generation.eval_pipeline.generate") as generate_mock:
        run_job(str(job.id))
    generate_mock.assert_not_called()
    job.refresh_from_db()
    assert job.status == GenerationJob.Status.COMPLETED
    report = ReportVersion.objects.get(generation_job=job)
    assert report.source == ReportVersion.Source.TEMPLATE_ONLY
