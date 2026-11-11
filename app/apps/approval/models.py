"""Supervisor approval of one exact report version."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.review.models import ReportVersion


class Approval(models.Model):
    """One approval decision for one report version."""

    class Decision(models.TextChoices):
        APPROVED = "approved", "approved"
        CHANGES_REQUESTED = "changes_requested", "changes_requested"

    report_version = models.OneToOneField(
        ReportVersion,
        on_delete=models.PROTECT,
        related_name="approval",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approvals",
    )
    decision = models.TextField(choices=Decision.choices)
    comment = models.TextField(null=True, blank=True)
    decided_at = models.DateTimeField()

    class Meta:
        db_table = "approval"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(decision__in=["approved", "changes_requested"]),
                name="approval_decision_check",
            ),
        ]

    def __str__(self) -> str:
        """Return version id and decision."""
        return f"{self.report_version_id}:{self.decision}"

    def clean(self) -> None:
        """Reject self-approval in the application layer."""
        if self.report_version_id is None or self.approver_id is None:
            return
        created_by_id = self.report_version.created_by_id
        if self.approver_id == created_by_id:
            raise ValidationError(
                {"approver": "self_approval_forbidden"},
                code="self_approval_forbidden",
            )

    def save(self, *args: object, **kwargs: object) -> None:
        """Validate before insert or update."""
        self.full_clean()
        super().save(*args, **kwargs)
