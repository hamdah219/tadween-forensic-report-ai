"""HTML helpers for supervisor approve / request-changes actions."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect

from apps.api.errors import not_found
from apps.approval.services import approve_report_version
from apps.review.models import ReportVersion


@login_required
def approve_action(request: HttpRequest, version_id: int) -> HttpResponse:
    """POST from the review page: approve or request changes, then redirect."""
    if request.method != "POST":
        return redirect("case_list")
    report = ReportVersion.objects.select_related("case").filter(pk=version_id).first()
    if report is None:
        return not_found("Report version not found")
    try:
        version_number = int(request.POST.get("version_number", ""))
    except (TypeError, ValueError):
        version_number = None
    result = approve_report_version(
        user=request.user,
        version_id=version_id,
        version_number=version_number,
        decision=str(request.POST.get("decision", "")),
        comment=request.POST.get("comment") or None,
    )
    if result.status_code == 200:
        decision = result.body.get("decision")
        messages.success(request, f"Decision recorded: {decision}.")
    else:
        error = result.body.get("error", {})
        messages.error(
            request,
            f"{error.get('code')}: {error.get('message')}",
        )
    return redirect("review_page", case_id=report.case_id)
