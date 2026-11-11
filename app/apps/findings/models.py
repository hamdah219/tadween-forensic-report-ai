"""Structured findings revisions. Rows are never updated."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.cases.models import Case


class InputRevision(models.Model):
    """One findings snapshot for a case. A new edit inserts a new row."""

    case = models.ForeignKey(
        Case,
        on_delete=models.PROTECT,
        related_name="input_revisions",
    )
    revision_no = models.IntegerField()
    findings = models.JSONField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="input_revisions",
    )
    created_at = models.DateTimeField()

    class Meta:
        db_table = "input_revision"
        constraints = [
            models.UniqueConstraint(
                fields=["case", "revision_no"],
                name="input_revision_case_revision_uniq",
            ),
        ]

    def __str__(self) -> str:
        """Return case id and revision number."""
        return f"{self.case_id}:r{self.revision_no}"

    def clean(self) -> None:
        """Reject examiner_notes over INPUT_CHAR_LIMIT."""
        findings = self.findings if isinstance(self.findings, dict) else {}
        notes = findings.get("examiner_notes", "")
        if not isinstance(notes, str):
            raise ValidationError({"findings": "examiner_notes must be a string"})
        limit = settings.INPUT_CHAR_LIMIT
        if len(notes) > limit:
            raise ValidationError(
                {"findings": (f"examiner_notes exceeds {limit} characters (got {len(notes)})")}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        """Insert only. Existing rows cannot be updated."""
        if self.pk is not None and InputRevision.objects.filter(pk=self.pk).exists():
            raise ValueError("InputRevision rows cannot be updated")
        self.full_clean()
        super().save(*args, **kwargs)
