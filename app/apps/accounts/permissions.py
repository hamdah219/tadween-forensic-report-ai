"""Object-level permission checks for casework. Views and the API use these only."""

from django.contrib.auth.models import AbstractBaseUser

from apps.accounts.models import UserRole
from apps.cases.models import Case
from apps.review.models import ReportVersion


def _roles_for(user: AbstractBaseUser, section_id: int) -> set[str]:
    """Return role names for the user in one section."""
    if not user.is_authenticated:
        return set()
    return set(
        UserRole.objects.filter(user_id=user.pk, section_id=section_id).values_list(
            "role",
            flat=True,
        )
    )


def can_view_case(user: AbstractBaseUser, case: Case) -> bool:
    """Return True when the user may see the case."""
    if not user.is_authenticated:
        return False
    if case.assigned_expert_id == user.pk:
        return True
    roles = _roles_for(user, case.section_id)
    return bool(roles & {UserRole.Role.SUPERVISOR, UserRole.Role.ADMIN})


def can_edit_findings(user: AbstractBaseUser, case: Case) -> bool:
    """Return True when the assigned expert may edit findings."""
    if not user.is_authenticated:
        return False
    return case.assigned_expert_id == user.pk


def can_approve(user: AbstractBaseUser, report_version: ReportVersion) -> bool:
    """Return True for a supervisor in the same section who is not the author."""
    if not user.is_authenticated:
        return False
    if report_version.created_by_id == user.pk:
        return False
    roles = _roles_for(user, report_version.case.section_id)
    return UserRole.Role.SUPERVISOR in roles
