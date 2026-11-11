"""Approved PDF export records."""

from django.conf import settings
from django.db import models

from apps.review.models import ReportVersion


class PdfExport(models.Model):
    """One PDF file written for an approved report version."""

    report_version = models.ForeignKey(
        ReportVersion,
        on_delete=models.PROTECT,
        related_name="pdf_exports",
    )
    file_path = models.TextField()
    sha256 = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pdf_exports",
    )
    created_at = models.DateTimeField()

    class Meta:
        db_table = "pdf_export"

    def __str__(self) -> str:
        """Return the file path."""
        return self.file_path
