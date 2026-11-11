"""Case records and assignment."""

import uuid

from django.conf import settings
from django.db import models

from apps.accounts.models import Section


class Case(models.Model):
    """One forensic case assigned to an expert in a section."""

    class Status(models.TextChoices):
        OPEN = "open", "open"
        REPORT_SUBMITTED = "report_submitted", "report_submitted"
        APPROVED = "approved", "approved"
        CLOSED = "closed", "closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case_number = models.TextField(unique=True)
    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="cases",
    )
    report_type = models.TextField()
    assigned_expert = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_cases",
    )
    status = models.TextField(choices=Status.choices)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "case"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["open", "report_submitted", "approved", "closed"]),
                name="case_status_check",
            ),
        ]

    def __str__(self) -> str:
        """Return the case number."""
        return self.case_number
