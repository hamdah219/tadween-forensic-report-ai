"""Append-only audit history for casework actions."""

from django.conf import settings
from django.db import models

from apps.cases.models import Case


class AuditEvent(models.Model):
    """One immutable audit row. Insert only."""

    case = models.ForeignKey(
        Case,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    action = models.TextField()
    object_type = models.TextField()
    object_id = models.TextField()
    details = models.JSONField()
    created_at = models.DateTimeField()

    class Meta:
        db_table = "audit_event"
        indexes = [
            models.Index(
                fields=["case", "created_at"],
                name="audit_event_case_created_idx",
            ),
        ]

    def __str__(self) -> str:
        """Return action and object."""
        return f"{self.action}:{self.object_type}:{self.object_id}"

    def save(self, *args: object, **kwargs: object) -> None:
        """Allow insert only."""
        if self.pk is not None and AuditEvent.objects.filter(pk=self.pk).exists():
            raise ValueError("AuditEvent rows cannot be updated")
        super().save(*args, **kwargs)

    def delete(self, *args: object, **kwargs: object) -> tuple[int, dict[str, int]]:
        """Reject deletes. Audit history is append-only."""
        raise ValueError("AuditEvent rows cannot be deleted")
