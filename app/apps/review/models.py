"""Report versions and drafting sessions used in review."""

from django.conf import settings
from django.db import models

from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.report_templates.models import TemplateVersion


class ReportVersion(models.Model):
    """One draft or approved report version for a case."""

    class Source(models.TextChoices):
        AI_DRAFT = "ai_draft", "ai_draft"
        TEMPLATE_ONLY = "template_only", "template_only"
        MANUAL = "manual", "manual"

    class State(models.TextChoices):
        DRAFT = "draft", "draft"
        SUBMITTED = "submitted", "submitted"
        APPROVED = "approved", "approved"
        EXPORTED = "exported", "exported"

    case = models.ForeignKey(
        Case,
        on_delete=models.PROTECT,
        related_name="report_versions",
    )
    version_no = models.IntegerField()
    source = models.TextField(choices=Source.choices)
    generation_job = models.OneToOneField(
        GenerationJob,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="report_version",
    )
    input_revision = models.ForeignKey(
        InputRevision,
        on_delete=models.PROTECT,
        related_name="report_versions",
    )
    template_version = models.ForeignKey(
        TemplateVersion,
        on_delete=models.PROTECT,
        related_name="report_versions",
    )
    sections = models.JSONField()
    state = models.TextField(choices=State.choices)
    content_hash = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="report_versions",
    )
    created_at = models.DateTimeField()

    class Meta:
        db_table = "report_version"
        constraints = [
            models.UniqueConstraint(
                fields=["case", "version_no"],
                name="report_version_case_version_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(source__in=["ai_draft", "template_only", "manual"]),
                name="report_version_source_check",
            ),
            models.CheckConstraint(
                condition=models.Q(state__in=["draft", "submitted", "approved", "exported"]),
                name="report_version_state_check",
            ),
        ]

    def __str__(self) -> str:
        """Return case id and version number."""
        return f"{self.case_id}:v{self.version_no}"

    def save(self, *args: object, **kwargs: object) -> None:
        """
        Block content updates once approved or exported.

        State may move from approved to exported after PDF write.
        """
        if self.pk is not None:
            existing = ReportVersion.objects.filter(pk=self.pk).first()
            if existing is not None:
                if existing.state == self.State.EXPORTED:
                    raise ValueError("Exported ReportVersion rows cannot be updated")
                if existing.state == self.State.APPROVED:
                    only_export = self.state == self.State.EXPORTED
                    content_same = (
                        self.sections == existing.sections
                        and self.content_hash == existing.content_hash
                        and self.source == existing.source
                    )
                    if not (only_export and content_same):
                        raise ValueError("Approved ReportVersion rows cannot be updated")
        super().save(*args, **kwargs)


class DraftingSession(models.Model):
    """Timing and edit counts for the baseline comparison."""

    class Method(models.TextChoices):
        AI = "ai", "ai"
        TEMPLATE_ONLY = "template_only", "template_only"

    case = models.ForeignKey(
        Case,
        on_delete=models.PROTECT,
        related_name="drafting_sessions",
    )
    method = models.TextField(choices=Method.choices)
    expert = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="drafting_sessions",
    )
    opened_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    edit_count = models.IntegerField(default=0)
    change_request_count = models.IntegerField(default=0)

    class Meta:
        db_table = "drafting_session"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(method__in=["ai", "template_only"]),
                name="drafting_session_method_check",
            ),
        ]

    def __str__(self) -> str:
        """Return case id and method."""
        return f"{self.case_id}:{self.method}"
