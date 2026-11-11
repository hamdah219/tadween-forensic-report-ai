"""Generation job rows. Status lives in postgres, not Celery."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.report_templates.models import TemplateVersion


class GenerationJob(models.Model):
    """One AI or template-only drafting job for a case revision."""

    class Status(models.TextChoices):
        QUEUED = "queued", "queued"
        PROCESSING = "processing", "processing"
        COMPLETED = "completed", "completed"
        FAILED = "failed", "failed"
        SUPERSEDED = "superseded", "superseded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(
        Case,
        on_delete=models.PROTECT,
        related_name="generation_jobs",
    )
    input_revision = models.ForeignKey(
        InputRevision,
        on_delete=models.PROTECT,
        related_name="generation_jobs",
    )
    template_version = models.ForeignKey(
        TemplateVersion,
        on_delete=models.PROTECT,
        related_name="generation_jobs",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="generation_jobs",
    )
    idempotency_key = models.UUIDField()
    request_hash = models.TextField()
    idempotency_expires_at = models.DateTimeField()
    status = models.TextField(choices=Status.choices)
    error_code = models.TextField(null=True, blank=True)
    model = models.TextField(null=True, blank=True)
    prompt_version = models.TextField(null=True, blank=True)
    seed = models.IntegerField(null=True, blank=True)
    prompt_eval_count = models.IntegerField(null=True, blank=True)
    eval_count = models.IntegerField(null=True, blank=True)
    total_duration_ms = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "generation_job"
        constraints = [
            models.UniqueConstraint(
                fields=["requested_by", "idempotency_key"],
                name="generation_job_requester_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "queued",
                        "processing",
                        "completed",
                        "failed",
                        "superseded",
                    ]
                ),
                name="generation_job_status_check",
            ),
        ]
        indexes = [
            models.Index(
                fields=["created_at"],
                name="generation_job_queued_created",
                condition=Q(status="queued"),
            ),
            models.Index(fields=["case"], name="generation_job_case_idx"),
        ]

    def __str__(self) -> str:
        """Return the job id and status."""
        return f"{self.id}:{self.status}"
