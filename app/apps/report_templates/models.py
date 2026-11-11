"""Versioned report templates loaded from Git."""

from django.db import models


class TemplateVersion(models.Model):
    """One immutable template version for a report type."""

    class Status(models.TextChoices):
        ACTIVE = "active", "active"
        RETIRED = "retired", "retired"

    report_type = models.TextField()
    version_no = models.IntegerField()
    form_schema = models.JSONField()
    section_list = models.JSONField()
    conclusion_phrases = models.JSONField()
    prompt_version = models.TextField()
    status = models.TextField(choices=Status.choices)

    class Meta:
        db_table = "template_version"
        constraints = [
            models.UniqueConstraint(
                fields=["report_type", "version_no"],
                name="template_version_type_version_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "retired"]),
                name="template_version_status_check",
            ),
        ]

    def __str__(self) -> str:
        """Return report type and version number."""
        return f"{self.report_type}:v{self.version_no}"
