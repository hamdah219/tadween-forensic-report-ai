"""Append-only audit event helpers."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.cases.models import Case


def record_audit(
    *,
    case: Case,
    actor: AbstractBaseUser,
    action: str,
    object_type: str,
    object_id: str,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    """Insert one audit_event row. Call inside the caller's transaction."""
    return AuditEvent.objects.create(
        case=case,
        actor=actor,
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        details=details or {},
        created_at=timezone.now(),
    )
