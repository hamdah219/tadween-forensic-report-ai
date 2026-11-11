"""Findings entry page for the assigned expert."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from apps.accounts.permissions import can_edit_findings, can_view_case
from apps.api.errors import forbidden, not_found
from apps.cases.models import Case
from apps.findings.forms import findings_form_context, parse_findings_post
from apps.findings.services import active_template_for, latest_revision, save_findings_revision


@login_required
def findings_edit(request: HttpRequest, case_id: str) -> HttpResponse:
    """Show and save findings. Only the assigned expert may edit."""
    case = Case.objects.select_related("section", "assigned_expert").filter(pk=case_id).first()
    if case is None:
        return not_found("Case not found")
    if not can_view_case(request.user, case):
        return forbidden("You cannot view this case")

    template = active_template_for(case)
    current = latest_revision(case)
    can_edit = can_edit_findings(request.user, case)

    if request.method == "POST":
        if not can_edit:
            return forbidden("Only the assigned expert can edit findings")
        raw = parse_findings_post(request.POST)
        revision, errors = save_findings_revision(
            case=case,
            user=request.user,
            raw_findings=raw,
            template=template,
        )
        if errors:
            context = {
                "case": case,
                "template": template,
                "can_edit": can_edit,
                "revision": current,
                **findings_form_context(
                    raw,
                    errors=errors,
                    conclusion_phrases=(
                        template.conclusion_phrases if template is not None else {}
                    ),
                ),
            }
            return render(request, "findings/edit.html", context, status=400)
        messages.success(request, f"Saved findings revision {revision.revision_no}.")
        return redirect("findings_edit", case_id=case.id)

    findings = current.findings if current is not None else None
    context = {
        "case": case,
        "template": template,
        "can_edit": can_edit,
        "revision": current,
        **findings_form_context(
            findings if isinstance(findings, dict) else None,
            conclusion_phrases=(template.conclusion_phrases if template is not None else {}),
        ),
    }
    return render(request, "findings/edit.html", context)
