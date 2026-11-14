"""Celery task generation.run_job.v1 — full AI / template-only pipeline."""

from __future__ import annotations

import logging
import time
from typing import Any

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.utils import timezone

from apps.generation.eval_pipeline import run_ai_pipeline, run_template_only_pipeline
from apps.generation.metrics import (
    generation_duration_seconds,
    record_job_result,
)
from apps.generation.metrics import (
    prompt_eval_count as prompt_eval_metric,
)
from apps.generation.models import GenerationJob
from apps.generation.ollama_client import OllamaClientError
from apps.generation.result_writer import mark_job_failed, save_draft
from apps.review.models import ReportVersion

logger = logging.getLogger(__name__)


def load_job(job_id: str) -> GenerationJob | None:
    """Load the job with case, revision, and template."""
    return (
        GenerationJob.objects.select_related(
            "case",
            "template_version",
            "input_revision",
            "requested_by",
        )
        .filter(pk=job_id)
        .first()
    )


def mark_processing(job: GenerationJob) -> GenerationJob:
    """Mark the job processing and set started_at."""
    job.status = GenerationJob.Status.PROCESSING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at"])
    return job


def validate_revision_notes(findings: dict[str, Any]) -> str | None:
    """Return input_too_large when examiner_notes exceed the limit."""
    notes = findings.get("examiner_notes", "") if isinstance(findings, dict) else ""
    if not isinstance(notes, str):
        notes = ""
    if len(notes) > settings.INPUT_CHAR_LIMIT:
        return "input_too_large"
    return None


def build_ai_draft(
    job: GenerationJob,
    findings: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Pseudonymize → prompt → ollama → parse → conclusions → restore → validate.

    Returns (sections, meta). Raises PipelineError when validation fails.
    """
    phrases = job.template_version.conclusion_phrases or {}
    prompt_version = job.template_version.prompt_version or "fingerprint/v1"
    if "/" not in prompt_version:
        prompt_version = f"{job.case.report_type}/{prompt_version}"
    sections, validation, meta = run_ai_pipeline(
        findings,
        phrases,
        model=settings.OLLAMA_MODEL,
        seed=1,
        prompt_version=prompt_version,
        report_type=job.case.report_type,
    )
    if meta.get("prompt_eval_count") is not None:
        prompt_eval_metric.observe(meta["prompt_eval_count"])
    if not validation.ok:
        logger.warning(
            "validation failed for job pipeline: %s %s (%s)",
            validation.validator,
            validation.code,
            validation.message,
        )
        raise PipelineError(validation.code or "invalid_output", validation.message)
    meta = {
        **meta,
        "source": ReportVersion.Source.AI_DRAFT,
    }
    return sections, meta


class PipelineError(Exception):
    """Pipeline failure with a job error code."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message


def run_template_only_path(
    job: GenerationJob,
    findings: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build a template-only draft with no Ollama call."""
    phrases = job.template_version.conclusion_phrases or {}
    sections, _validation, meta = run_template_only_pipeline(findings, phrases)
    meta = {
        **meta,
        "prompt_version": job.template_version.prompt_version,
        "source": ReportVersion.Source.TEMPLATE_ONLY,
    }
    return sections, meta

@shared_task(
    bind=True,
    name="generation.run_job.v1",
    acks_late=True,
    soft_time_limit=180,
    time_limit=200,
)
def run_job(self, job_id: str) -> None:
    """
    Run one generation job (Sections C I5–I7 and D).

    load → processing → template-only or AI pipeline → validate → save.
    On failure, mark the job failed; findings stay unchanged.
    """
    started = time.monotonic()
    job = load_job(job_id)
    if job is None:
        logger.error("generation.run_job.v1: job %s not found", job_id)
        return
    if job.status != GenerationJob.Status.QUEUED:
        logger.info(
            "generation.run_job.v1: skip job %s in status %s",
            job_id,
            job.status,
        )
        return

    mark_processing(job)
    findings = job.input_revision.findings
    if not isinstance(findings, dict):
        findings = {}

    notes_error = validate_revision_notes(findings)
    if notes_error:
        mark_job_failed(job_id, notes_error)
        record_job_result(GenerationJob.Status.FAILED, notes_error)
        generation_duration_seconds.observe(time.monotonic() - started)
        return

    try:
        if not settings.AI_DRAFTING_ENABLED:
            sections, meta = run_template_only_path(job, findings)
        else:
            sections, meta = build_ai_draft(job, findings)
    except SoftTimeLimitExceeded:
        mark_job_failed(job_id, "ollama_timeout")
        record_job_result(GenerationJob.Status.FAILED, "ollama_timeout")
        generation_duration_seconds.observe(time.monotonic() - started)
        return
    except OllamaClientError as exc:
        mark_job_failed(job_id, exc.code)
        record_job_result(GenerationJob.Status.FAILED, exc.code)
        generation_duration_seconds.observe(time.monotonic() - started)
        return
    except PipelineError as exc:
        mark_job_failed(job_id, exc.code)
        record_job_result(GenerationJob.Status.FAILED, exc.code)
        generation_duration_seconds.observe(time.monotonic() - started)
        return
    except Exception:
        logger.exception("generation.run_job.v1: unexpected error for job %s", job_id)
        mark_job_failed(job_id, "invalid_output")
        record_job_result(GenerationJob.Status.FAILED, "invalid_output")
        generation_duration_seconds.observe(time.monotonic() - started)
        return

    outcome = save_draft(
        job_id=job_id,
        sections=sections,
        source=meta["source"],
        model=meta["model"],
        prompt_version=meta["prompt_version"],
        seed=meta["seed"],
        prompt_eval_count=meta["prompt_eval_count"],
        eval_count=meta["eval_count"],
        total_duration_ms=meta["total_duration_ms"],
    )
    record_job_result(outcome.status, None)
    generation_duration_seconds.observe(time.monotonic() - started)
    logger.info(
        "generation.run_job.v1: job %s finished as %s",
        job_id,
        outcome.status,
    )
