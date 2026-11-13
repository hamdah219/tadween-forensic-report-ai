"""Findings entry page for the assigned expert."""

from __future__ import annotations

import logging
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from apps.accounts.permissions import can_edit_findings, can_view_case
from apps.api.errors import forbidden, not_found
from apps.cases.models import Case
from apps.findings.forms import findings_form_context, parse_findings_post
from apps.findings.services import active_template_for, latest_revision, save_findings_revision
from apps.generation.metrics import read_ollama_status
from apps.generation.models import GenerationJob
from apps.generation.result_writer import save_template_only_without_job
from apps.generation.services import create_generation_job
from apps.generation.template_only import build_template_only_draft

logger = logging.getLogger(__name__)


def _page_context(
    *,
    case: Case,
    template,
    can_edit: bool,
    revision,
    findings_data: dict | None,
    errors: dict | None = None,
) -> dict:
    """Build the findings page template context."""
    latest_job = None
    if revision is not None:
        latest_job = (
            GenerationJob.objects.filter(case=case, input_revision=revision)
            .order_by("-created_at")
            .first()
        )
    ollama_status = read_ollama_status()
    return {
        "case": case,
        "template": template,
        "can_edit": can_edit,
        "revision": revision,
        "latest_job": latest_job,
        "ollama_status": ollama_status,
        "show_ollama_banner": ollama_status != "up",
        **findings_form_context(
            findings_data,
            errors=errors,
            conclusion_phrases=(template.conclusion_phrases if template is not None else {}),
        ),
    }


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
        action = request.POST.get("action", "save")

        if action == "generate_draft":
            if current is None or template is None:
                messages.error(request, "Save findings and load a template before generating.")
                return redirect("findings_edit", case_id=case.id)
            result = create_generation_job(
                user=request.user,
                idempotency_key_raw=str(uuid.uuid4()),
                body={
                    "case_id": str(case.id),
                    "report_type": case.report_type,
                    "input_revision_id": current.id,
                    "template_version_id": template.id,
                },
            )
            if result.status_code in {200, 202}:
                messages.success(
                    request,
                    f"Generation job {result.body.get('job_id')} queued "
                    f"(status {result.body.get('status')}).",
                )
            else:
                error = result.body.get("error", {})
                messages.error(
                    request,
                    f"Could not queue job: {error.get('code')} — {error.get('message')}",
                )
            return redirect("findings_edit", case_id=case.id)

        if action == "template_only_draft":
            if current is None or template is None:
                messages.error(request, "Save findings and load a template first.")
                return redirect("findings_edit", case_id=case.id)
            findings = current.findings if isinstance(current.findings, dict) else {}
            sections = build_template_only_draft(findings, template.conclusion_phrases or {})
            report = save_template_only_without_job(
                case=case,
                revision=current,
                template=template,
                user=request.user,
                sections=sections,
            )
            messages.success(
                request,
                f"Created template-only draft version {report.version_no}.",
            )
            return redirect("findings_edit", case_id=case.id)

        raw = parse_findings_post(request.POST)
        revision, errors = save_findings_revision(
            case=case,
            user=request.user,
            raw_findings=raw,
            template=template,
        )
        if errors:
            return render(
                request,
                "findings/edit.html",
                _page_context(
                    case=case,
                    template=template,
                    can_edit=can_edit,
                    revision=current,
                    findings_data=raw,
                    errors=errors,
                ),
                status=400,
            )
        messages.success(request, f"Saved findings revision {revision.revision_no}.")
        return redirect("findings_edit", case_id=case.id)

    findings = current.findings if current is not None else None
    return render(
        request,
        "findings/edit.html",
        _page_context(
            case=case,
            template=template,
            can_edit=can_edit,
            revision=current,
            findings_data=findings if isinstance(findings, dict) else None,
        ),
    )
