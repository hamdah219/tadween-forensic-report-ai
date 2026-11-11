"""Celery tasks for generation jobs."""

from __future__ import annotations

import hashlib
import json
import logging

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.generation.models import GenerationJob
from apps.review.models import ReportVersion

logger = logging.getLogger(__name__)

# SIMULATED — replaced by the AI pipeline in the next step.
SIMULATED_SECTIONS = [
    {
        "heading": "SIMULATED",
        "text": ("Placeholder draft. SIMULATED — replaced by the AI pipeline in the next step."),
        "source_references": [],
    }
]


@shared_task(
    bind=True,
    name="generation.run_job.v1",
    acks_late=True,
    soft_time_limit=180,
    time_limit=200,
)
def run_job(self, job_id: str) -> None:
    """
    Run one generation job.

    SIMULATED — replaced by the AI pipeline in the next step.
    Marks the job processing, then completed with a fixed placeholder draft.
    """
    job = (
        GenerationJob.objects.select_related("case", "template_version", "input_revision")
        .filter(pk=job_id)
        .first()
    )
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

    now = timezone.now()
    job.status = GenerationJob.Status.PROCESSING
    job.started_at = now
    job.save(update_fields=["status", "started_at"])

    # SIMULATED — replaced by the AI pipeline in the next step.
    sections = SIMULATED_SECTIONS
    content_hash = hashlib.sha256(
        json.dumps(sections, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    with transaction.atomic():
        job = (
            GenerationJob.objects.select_for_update()
            .select_related("case", "template_version")
            .get(pk=job_id)
        )
        if job.status != GenerationJob.Status.PROCESSING:
            return
        last_no = (
            ReportVersion.objects.filter(case_id=job.case_id)
            .order_by("-version_no")
            .values_list("version_no", flat=True)
            .first()
        )
        version_no = 1 if last_no is None else int(last_no) + 1
        ReportVersion.objects.create(
            case=job.case,
            version_no=version_no,
            source=ReportVersion.Source.AI_DRAFT,
            generation_job=job,
            input_revision=job.input_revision,
            template_version=job.template_version,
            sections=sections,
            state=ReportVersion.State.DRAFT,
            content_hash=content_hash,
            created_by=job.requested_by,
            created_at=timezone.now(),
        )
        job.status = GenerationJob.Status.COMPLETED
        job.model = "SIMULATED"
        job.prompt_version = job.template_version.prompt_version
        job.seed = 1
        job.finished_at = timezone.now()
        job.save(
            update_fields=[
                "status",
                "model",
                "prompt_version",
                "seed",
                "finished_at",
            ]
        )
    logger.info(
        "generation.run_job.v1: SIMULATED completion for job %s (application %s)",
        job_id,
        getattr(settings, "APPLICATION_VERSION", "0.1.0"),
    )
