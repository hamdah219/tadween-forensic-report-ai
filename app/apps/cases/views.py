"""Case list and case detail pages."""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AbstractBaseUser
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.accounts.permissions import can_edit_findings, can_view_case
from apps.api.errors import forbidden, not_found
from apps.cases.models import Case


def visible_cases_for(user: AbstractBaseUser) -> list[Case]:
    """Return cases the user may view, newest first."""
    cases = Case.objects.select_related("section", "assigned_expert").order_by("-created_at")
    return [case for case in cases if can_view_case(user, case)]


@login_required
def case_list(request: HttpRequest) -> HttpResponse:
    """Show cases the signed-in user may view."""
    return render(
        request,
        "cases/case_list.html",
        {"cases": visible_cases_for(request.user)},
    )


@login_required
def case_detail(request: HttpRequest, case_id: str) -> HttpResponse:
    """Show one case when the user may view it."""
    case = Case.objects.select_related("section", "assigned_expert").filter(pk=case_id).first()
    if case is None:
        return not_found("Case not found")
    if not can_view_case(request.user, case):
        return forbidden("You cannot view this case")
    return render(
        request,
        "cases/case_detail.html",
        {
            "case": case,
            "can_edit_findings": can_edit_findings(request.user, case),
            "ai_drafting_enabled": settings.AI_DRAFTING_ENABLED,
        },
    )
