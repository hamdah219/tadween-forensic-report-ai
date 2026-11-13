"""Review, approval (I3), PDF export (I4), and audit coverage."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.approval.models import Approval
from apps.audit.models import AuditEvent
from apps.cases.models import Case
from apps.export.models import PdfExport
from apps.export.services import export_report_pdf
from apps.findings.services import save_findings_revision
from apps.generation.result_writer import save_template_only_without_job
from apps.generation.template_only import build_template_only_draft
from apps.report_templates.models import TemplateVersion
from apps.review.models import DraftingSession, ReportVersion
from apps.review.services import save_edited_version, submit_version
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture
def rich_template(db) -> TemplateVersion:
    """Active fingerprint template with conclusion phrases."""
    return TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Items Received", "Examination", "Results", "Limitations"],
        conclusion_phrases=SAMPLE_PHRASES,
        prompt_version="fingerprint/v1",
        status=TemplateVersion.Status.ACTIVE,
    )


@pytest.fixture
def supervisor_role(section, supervisor) -> UserRole:
    """Supervisor role in the case section."""
    return UserRole.objects.create(
        user=supervisor,
        section=section,
        role=UserRole.Role.SUPERVISOR,
    )


def _seed_draft(case, expert, rich_template) -> ReportVersion:
    """Save findings and a template-only draft for the expert."""
    revision, errors = save_findings_revision(
        case=case,
        user=expert,
        raw_findings=sample_findings(),
        template=rich_template,
    )
    assert not errors and revision is not None
    sections = build_template_only_draft(revision.findings, SAMPLE_PHRASES)
    return save_template_only_without_job(
        case=case,
        revision=revision,
        template=rich_template,
        user=expert,
        sections=sections,
    )


def test_end_to_end_review_approve_export(
    case,
    expert,
    supervisor,
    supervisor_role,
    rich_template,
    settings,
    tmp_path,
) -> None:
    """Expert findings → draft → edit → submit → supervisor approves → PDF."""
    settings.PDF_EXPORTS_DIR = str(tmp_path / "pdfs")
    draft = _seed_draft(case, expert, rich_template)
    assert draft.state == ReportVersion.State.DRAFT
    assert AuditEvent.objects.filter(action="findings.saved").exists()
    assert AuditEvent.objects.filter(action="report_version.created").exists()

    edited_sections = []
    for section in draft.sections:
        item = dict(section)
        if item.get("heading") == "Results":
            item["text"] = str(item.get("text", "")) + " Edited by expert."
        edited_sections.append(item)
    edited = save_edited_version(
        case=case,
        user=expert,
        base=draft,
        sections=edited_sections,
    )
    assert edited.version_no == draft.version_no + 1
    assert edited.source == ReportVersion.Source.MANUAL
    session = DraftingSession.objects.get(case=case, expert=expert)
    assert session.edit_count >= 1
    assert AuditEvent.objects.filter(action="report_version.edited").exists()

    submitted = submit_version(case=case, user=expert, report=edited)
    assert submitted.state == ReportVersion.State.SUBMITTED
    case.refresh_from_db()
    assert case.status == Case.Status.REPORT_SUBMITTED
    session.refresh_from_db()
    assert session.submitted_at is not None
    assert AuditEvent.objects.filter(action="report_version.submitted").exists()

    api = APIClient()
    api.force_authenticate(user=supervisor)
    response = api.post(
        f"/api/v1/report-versions/{edited.id}/approve",
        {"version_number": edited.version_no, "decision": "approved"},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert response.json()["report_version_id"] == edited.id
    edited.refresh_from_db()
    assert edited.state == ReportVersion.State.APPROVED
    assert Approval.objects.filter(
        report_version=edited,
        decision=Approval.Decision.APPROVED,
        approver=supervisor,
    ).exists()
    session.refresh_from_db()
    assert session.approved_at is not None
    assert AuditEvent.objects.filter(action="report_version.approved").exists()

    pdf_response = api.get(f"/api/v1/report-versions/{edited.id}/pdf")
    assert pdf_response.status_code == 200
    assert pdf_response["Content-Type"] == "application/pdf"
    pdf_bytes = pdf_response.content
    assert pdf_bytes[:4] == b"%PDF"
    export = PdfExport.objects.get(report_version=edited)
    assert export.sha256 == hashlib.sha256(pdf_bytes).hexdigest()
    assert Path(export.file_path).is_file()
    edited.refresh_from_db()
    assert edited.state == ReportVersion.State.EXPORTED
    assert AuditEvent.objects.filter(action="report_version.exported").exists()

    actions = set(AuditEvent.objects.filter(case=case).values_list("action", flat=True))
    for required in {
        "findings.saved",
        "report_version.created",
        "report_version.edited",
        "report_version.submitted",
        "report_version.approved",
        "report_version.exported",
    }:
        assert required in actions


def test_self_approval_forbidden(
    case,
    expert,
    rich_template,
) -> None:
    """Author cannot approve their own submitted version."""
    draft = _seed_draft(case, expert, rich_template)
    submit_version(case=case, user=expert, report=draft)
    api = APIClient()
    api.force_authenticate(user=expert)
    response = api.post(
        f"/api/v1/report-versions/{draft.id}/approve",
        {"version_number": draft.version_no, "decision": "approved"},
        format="json",
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "self_approval_forbidden"


def test_version_changed_when_newer_exists(
    case,
    expert,
    supervisor,
    supervisor_role,
    rich_template,
) -> None:
    """Approving a stale version_number returns version_changed."""
    draft = _seed_draft(case, expert, rich_template)
    submit_version(case=case, user=expert, report=draft)
    # Expert creates a newer version while supervisor still has the old number.
    newer = save_edited_version(
        case=case,
        user=expert,
        base=draft,
        sections=draft.sections,
    )
    api = APIClient()
    api.force_authenticate(user=supervisor)
    response = api.post(
        f"/api/v1/report-versions/{draft.id}/approve",
        {"version_number": draft.version_no, "decision": "approved"},
        format="json",
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "version_changed"
    assert newer.version_no > draft.version_no


def test_export_unapproved_not_approved(
    case,
    expert,
    rich_template,
    settings,
    tmp_path,
) -> None:
    """PDF export of a draft returns 409 not_approved."""
    settings.PDF_EXPORTS_DIR = str(tmp_path / "pdfs")
    draft = _seed_draft(case, expert, rich_template)
    result = export_report_pdf(user=expert, version_id=draft.id)
    assert result.status_code == 409
    assert result.body is not None
    assert result.body["error"]["code"] == "not_approved"


def test_review_page_shows_draft(
    case,
    expert,
    rich_template,
) -> None:
    """Assigned expert can open the review page with the draft and findings."""
    draft = _seed_draft(case, expert, rich_template)
    client = Client()
    assert client.login(username="expert1", password="x")
    response = client.get(reverse("review_page", args=[case.id]))
    assert response.status_code == 200
    body = response.content.decode()
    assert "Review" in body
    assert str(draft.version_no) in body
    assert "Source references" in body or "source_references" in body
