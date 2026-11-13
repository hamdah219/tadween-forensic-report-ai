"""Save generation results under the I7 rules."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record_audit
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.review.models import ReportVersion

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SaveResult:
    """Outcome of save_draft."""

    status: str
    report_version_id: int | None = None


def content_hash_for(sections: list[dict[str, Any]]) -> str:
    """Return a stable hash of the draft sections."""
    payload = json.dumps(sections, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def mark_job_failed(job_id: str, error_code: str) -> None:
    """Mark a processing job failed with a Section C/D error code."""
    updated = GenerationJob.objects.filter(
        pk=job_id,
        status=GenerationJob.Status.PROCESSING,
    ).update(
        status=GenerationJob.Status.FAILED,
        error_code=error_code,
        finished_at=timezone.now(),
    )
    if updated:
        logger.info("Job %s failed with %s", job_id, error_code)


@transaction.atomic
def save_draft(
    *,
    job_id: str,
    sections: list[dict[str, Any]],
    source: str,
    model: str | None,
    prompt_version: str | None,
    seed: int | None,
    prompt_eval_count: int | None = None,
    eval_count: int | None = None,
    total_duration_ms: int | None = None,
) -> SaveResult:
    """
    Save a ReportVersion only if the job is still processing and its revision
    is still the latest. Otherwise mark the job superseded and save nothing.
    """
    job = (
        GenerationJob.objects.select_for_update()
        .select_related("case", "template_version", "input_revision", "requested_by")
        .filter(pk=job_id)
        .first()
    )
    if job is None:
        logger.error("result_writer: job %s not found", job_id)
        return SaveResult(status="missing")

    if job.status != GenerationJob.Status.PROCESSING:
        logger.info(
            "result_writer: skip save for job %s in status %s",
            job_id,
            job.status,
        )
        return SaveResult(status=job.status)

    latest_id = (
        InputRevision.objects.filter(case_id=job.case_id)
        .order_by("-revision_no")
        .values_list("id", flat=True)
        .first()
    )
    if latest_id != job.input_revision_id:
        job.status = GenerationJob.Status.SUPERSEDED
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "finished_at"])
        logger.info(
            "result_writer: job %s superseded (revision %s, latest %s)",
            job_id,
            job.input_revision_id,
            latest_id,
        )
        return SaveResult(status=GenerationJob.Status.SUPERSEDED)

    last_no = (
        ReportVersion.objects.filter(case_id=job.case_id)
        .order_by("-version_no")
        .values_list("version_no", flat=True)
        .first()
    )
    version_no = 1 if last_no is None else int(last_no) + 1
    report = ReportVersion.objects.create(
        case=job.case,
        version_no=version_no,
        source=source,
        generation_job=job,
        input_revision=job.input_revision,
        template_version=job.template_version,
        sections=sections,
        state=ReportVersion.State.DRAFT,
        content_hash=content_hash_for(sections),
        created_by=job.requested_by,
        created_at=timezone.now(),
    )
    from apps.review.services import ensure_session_for_draft

    ensure_session_for_draft(
        case=job.case,
        expert=job.requested_by,
        source=source,
    )
    record_audit(
        case=job.case,
        actor=job.requested_by,
        action="report_version.created",
        object_type="report_version",
        object_id=str(report.id),
        details={"version_no": report.version_no, "source": source, "job_id": str(job.id)},
    )
    job.status = GenerationJob.Status.COMPLETED
    job.model = model
    job.prompt_version = prompt_version
    job.seed = seed
    job.prompt_eval_count = prompt_eval_count
    job.eval_count = eval_count
    job.total_duration_ms = total_duration_ms
    job.finished_at = timezone.now()
    job.save(
        update_fields=[
            "status",
            "model",
            "prompt_version",
            "seed",
            "prompt_eval_count",
            "eval_count",
            "total_duration_ms",
            "finished_at",
        ]
    )
    logger.info(
        "result_writer: saved report version %s for job %s (%s)",
        report.id,
        job_id,
        source,
    )
    return SaveResult(
        status=GenerationJob.Status.COMPLETED,
        report_version_id=report.id,
    )


@transaction.atomic
def save_template_only_without_job(
    *,
    case,
    revision: InputRevision,
    template,
    user,
    sections: list[dict[str, Any]],
) -> ReportVersion:
    """Save a template-only ReportVersion from the web fallback button (no job)."""
    last_no = (
        ReportVersion.objects.filter(case_id=case.id)
        .order_by("-version_no")
        .values_list("version_no", flat=True)
        .first()
    )
    version_no = 1 if last_no is None else int(last_no) + 1
    report = ReportVersion.objects.create(
        case=case,
        version_no=version_no,
        source=ReportVersion.Source.TEMPLATE_ONLY,
        generation_job=None,
        input_revision=revision,
        template_version=template,
        sections=sections,
        state=ReportVersion.State.DRAFT,
        content_hash=content_hash_for(sections),
        created_by=user,
        created_at=timezone.now(),
    )
    from apps.review.services import ensure_session_for_draft

    ensure_session_for_draft(
        case=case,
        expert=user,
        source=ReportVersion.Source.TEMPLATE_ONLY,
    )
    record_audit(
        case=case,
        actor=user,
        action="report_version.created",
        object_type="report_version",
        object_id=str(report.id),
        details={
            "version_no": report.version_no,
            "source": ReportVersion.Source.TEMPLATE_ONLY,
        },
    )
    return report
