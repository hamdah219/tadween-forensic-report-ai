"""Celery task generation.run_job.v1 — full AI / template-only pipeline."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.conf import settings
from django.utils import timezone

from apps.generation.conclusions import merge_conclusions
from apps.generation.limitations import assemble_limitations_section
from apps.generation.metrics import (
    generation_duration_seconds,
    record_job_result,
)
from apps.generation.metrics import (
    prompt_eval_count as prompt_eval_metric,
)
from apps.generation.models import GenerationJob
from apps.generation.ollama_client import OllamaClientError, generate
from apps.generation.output_validator import validate_all
from apps.generation.placeholders import pseudonymize, restore
from apps.generation.prompt_builder import build_prompt
from apps.generation.references import sanitize_source_references
from apps.generation.result_writer import mark_job_failed, save_draft
from apps.generation.system_fields import (
    findings_for_model,
    insert_examination_system_sentence,
)
from apps.generation.template_only import build_template_only_draft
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


def parse_model_sections(response_text: str) -> list[dict[str, Any]]:
    """Parse the Ollama JSON response into section objects."""
    try:
        body = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise OllamaClientError("invalid_output", "Model output was not valid JSON") from exc
    if not isinstance(body, dict) or not isinstance(body.get("sections"), list):
        raise OllamaClientError(
            "invalid_output",
            "Model output must be an object with a sections array",
        )
    sections = body["sections"]
    if not all(isinstance(section, dict) for section in sections):
        raise OllamaClientError("invalid_output", "Each section must be an object")
    return sections


def restore_section_texts(
    sections: list[dict[str, Any]],
    mapping: dict[str, str],
) -> list[dict[str, Any]]:
    """Restore placeholders in every section text. Software only."""
    restored: list[dict[str, Any]] = []
    for section in sections:
        item = dict(section)
        text = item.get("text", "")
        if isinstance(text, str) and mapping:
            item["text"] = restore(text, mapping)
        restored.append(item)
    return restored


def build_ai_draft(
    job: GenerationJob,
    findings: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Pseudonymize → prompt → ollama → parse → conclusions → restore → validate.

    Returns (sections, meta) where meta holds model/prompt/seed/token fields.
    Raises OllamaClientError or returns via validate failure as OllamaClientError
    with validator codes mapped through a ValueError subclass — callers catch
    PipelineError.
    """
    phrases = job.template_version.conclusion_phrases or {}
    # Examiner, verifier, and examination date stay out of the model.
    model_findings = findings_for_model(findings)
    pseudo_findings, mapping = pseudonymize(model_findings)
    section_list = [
        "Items Received",
        "Examination",
        "Results",
        "Limitations",
    ]
    prompt_version = job.template_version.prompt_version or "fingerprint/v1"
    if "/" not in prompt_version:
        prompt_version = f"{job.case.report_type}/{prompt_version}"
    built = build_prompt(
        findings=pseudo_findings,
        section_list=section_list,
        report_type=job.case.report_type,
        prompt_version=prompt_version,
    )
    seed = 1
    result = generate(
        system=built.system,
        user=built.user,
        schema=built.schema,
        seed=seed,
    )
    if result.prompt_eval_count is not None:
        prompt_eval_metric.observe(result.prompt_eval_count)

    model_sections = parse_model_sections(result.response_text)
    model_sections = sanitize_source_references(model_sections, findings)
    # Conclusions from original findings (real IDs); discard any model Conclusions.
    merged = merge_conclusions(model_sections, findings, phrases)
    sections = restore_section_texts(merged, mapping)
    sections = assemble_limitations_section(sections, findings, phrases)
    sections = insert_examination_system_sentence(
        sections,
        findings,
        conclusion_phrases=phrases,
    )
    validation = validate_all(sections, findings, phrases)
    if not validation.ok:
        logger.warning(
            "validation failed for job pipeline: %s %s (%s)",
            validation.validator,
            validation.code,
            validation.message,
        )
        raise PipelineError(validation.code or "invalid_output", validation.message)

    duration_ms = None
    if result.total_duration_ns is not None:
        duration_ms = round(result.total_duration_ns / 1_000_000)
    meta = {
        "model": settings.OLLAMA_MODEL,
        "prompt_version": built.prompt_version,
        "seed": seed,
        "prompt_eval_count": result.prompt_eval_count,
        "eval_count": result.eval_count,
        "total_duration_ms": duration_ms,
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
    sections = build_template_only_draft(findings, phrases)
    sections = insert_examination_system_sentence(
        sections,
        findings,
        conclusion_phrases=phrases,
    )
    meta = {
        "model": None,
        "prompt_version": job.template_version.prompt_version,
        "seed": None,
        "prompt_eval_count": None,
        "eval_count": None,
        "total_duration_ms": None,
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
