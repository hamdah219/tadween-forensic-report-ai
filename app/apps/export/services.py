"""I4 PDF export with WeasyPrint."""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from weasyprint import HTML

from apps.accounts.permissions import can_view_case
from apps.audit.services import record_audit
from apps.export.models import PdfExport
from apps.review.models import ReportVersion

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PdfResult:
    """HTTP outcome for I4."""

    status_code: int
    body: dict[str, Any] | None = None
    pdf_bytes: bytes | None = None
    file_name: str | None = None


def pdf_exports_dir() -> Path:
    """Return the pdf_exports directory from settings."""
    path = Path(settings.PDF_EXPORTS_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_pdf_html(report: ReportVersion) -> str:
    """Render the PDF HTML template for one report version."""
    approval = getattr(report, "approval", None)
    return render_to_string(
        "export/report_pdf.html",
        {
            "report": report,
            "case": report.case,
            "sections": report.sections,
            "approval": approval,
            "input_revision": report.input_revision,
        },
    )


def write_pdf_file(report: ReportVersion, html: str) -> tuple[Path, str, bytes]:
    """
    Write PDF to a temp file, rename into pdf_exports, return path, sha256, bytes.
    """
    target_dir = pdf_exports_dir()
    file_name = f"{report.case.case_number}_v{report.version_no}.pdf"
    final_path = target_dir / file_name
    pdf_bytes = HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    fd, tmp_name = tempfile.mkstemp(suffix=".pdf", dir=str(target_dir))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(pdf_bytes)
        os.replace(tmp_name, final_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return final_path, digest, pdf_bytes


def export_report_pdf(
    *,
    user: AbstractBaseUser,
    version_id: int,
) -> PdfResult:
    """
    Build or return the PDF for an approved report version (Section C I4).

    Writes the file first, then records PdfExport, state exported, and AuditEvent
    in one transaction.
    """
    report = (
        ReportVersion.objects.select_related(
            "case",
            "case__section",
            "case__assigned_expert",
            "input_revision",
            "template_version",
            "created_by",
            "approval",
            "approval__approver",
        )
        .filter(pk=version_id)
        .first()
    )
    if report is None:
        return PdfResult(
            status_code=404,
            body={
                "error": {
                    "code": "not_found",
                    "message": "Report version not found",
                    "fields": {},
                }
            },
        )
    if not can_view_case(user, report.case):
        return PdfResult(
            status_code=403,
            body={
                "error": {
                    "code": "forbidden",
                    "message": "You cannot view this report",
                    "fields": {},
                }
            },
        )
    if report.state not in {
        ReportVersion.State.APPROVED,
        ReportVersion.State.EXPORTED,
    }:
        return PdfResult(
            status_code=409,
            body={
                "error": {
                    "code": "not_approved",
                    "message": "Only an approved report version can be exported",
                    "fields": {},
                }
            },
        )

    existing = (
        PdfExport.objects.filter(report_version=report).order_by("-created_at").first()
    )
    if existing is not None and Path(existing.file_path).is_file():
        pdf_bytes = Path(existing.file_path).read_bytes()
        return PdfResult(
            status_code=200,
            pdf_bytes=pdf_bytes,
            file_name=Path(existing.file_path).name,
        )

    html = build_pdf_html(report)
    final_path, digest, pdf_bytes = write_pdf_file(report, html)

    with transaction.atomic():
        locked = ReportVersion.objects.select_for_update().get(pk=report.pk)
        if locked.state not in {
            ReportVersion.State.APPROVED,
            ReportVersion.State.EXPORTED,
        }:
            return PdfResult(
                status_code=409,
                body={
                    "error": {
                        "code": "not_approved",
                        "message": "Only an approved report version can be exported",
                        "fields": {},
                    }
                },
            )
        export = PdfExport.objects.create(
            report_version=locked,
            file_path=str(final_path),
            sha256=digest,
            created_by=user,
            created_at=timezone.now(),
        )
        locked.state = ReportVersion.State.EXPORTED
        locked.save(update_fields=["state"])
        record_audit(
            case=locked.case,
            actor=user,
            action="report_version.exported",
            object_type="pdf_export",
            object_id=str(export.id),
            details={
                "report_version_id": locked.id,
                "version_no": locked.version_no,
                "sha256": digest,
                "file_path": str(final_path),
            },
        )
    logger.info("Exported PDF for report version %s (%s)", report.id, digest)
    return PdfResult(
        status_code=200,
        pdf_bytes=pdf_bytes,
        file_name=final_path.name,
    )
