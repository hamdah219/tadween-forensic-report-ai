"""Review page: draft beside findings, edit, and submit."""

from __future__ import annotations

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from apps.accounts.permissions import can_approve, can_edit_findings, can_view_case
from apps.api.errors import forbidden, not_found
from apps.cases.models import Case
from apps.review.models import ReportVersion
from apps.review.services import (
    ensure_session_for_draft,
    latest_report_version,
    parse_sections_from_post,
    save_edited_version,
    submit_version,
)

logger = logging.getLogger(__name__)


@login_required
def review_page(request: HttpRequest, case_id: str) -> HttpResponse:
    """Show the latest draft beside findings; expert may edit and submit."""
    case = Case.objects.select_related("section", "assigned_expert").filter(pk=case_id).first()
    if case is None:
        return not_found("Case not found")
    if not can_view_case(request.user, case):
        return forbidden("You cannot view this case")

    report = latest_report_version(case)
    can_edit = can_edit_findings(request.user, case) and report is not None
    can_submit = (
        can_edit
        and report is not None
        and report.state == ReportVersion.State.DRAFT
    )
    supervisor_can_approve = (
        report is not None
        and report.state == ReportVersion.State.SUBMITTED
        and can_approve(request.user, report)
    )

    if report is not None and can_edit_findings(request.user, case):
        ensure_session_for_draft(
            case=case,
            expert=request.user,
            source=report.source,
        )

    if request.method == "POST":
        if report is None:
            messages.error(request, "No draft to review yet.")
            return redirect("review_page", case_id=case.id)
        if not can_edit_findings(request.user, case):
            return forbidden("Only the assigned expert can edit or submit")
        action = request.POST.get("action", "save")
        if action == "save":
            sections = parse_sections_from_post(request.POST)
            if not sections:
                messages.error(request, "No sections to save.")
                return redirect("review_page", case_id=case.id)
            save_edited_version(
                case=case,
                user=request.user,
                base=report,
                sections=sections,
            )
            messages.success(request, "Saved a new report version.")
            return redirect("review_page", case_id=case.id)
        if action == "submit":
            if report.state != ReportVersion.State.DRAFT:
                messages.error(request, "Only a draft can be submitted.")
                return redirect("review_page", case_id=case.id)
            submit_version(case=case, user=request.user, report=report)
            messages.success(request, f"Submitted version {report.version_no}.")
            return redirect("review_page", case_id=case.id)
        messages.error(request, "Unknown action.")
        return redirect("review_page", case_id=case.id)

    findings = None
    if report is not None:
        findings = report.input_revision.findings

    return render(
        request,
        "review/review.html",
        {
            "case": case,
            "report": report,
            "findings": findings if isinstance(findings, dict) else {},
            "can_edit": can_edit and report.state == ReportVersion.State.DRAFT,
            "can_submit": can_submit,
            "supervisor_can_approve": supervisor_can_approve,
        },
    )
