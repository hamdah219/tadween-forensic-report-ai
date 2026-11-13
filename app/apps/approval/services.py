"""I3 approve / request-changes for one report version."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.accounts.permissions import can_approve
from apps.approval.models import Approval
from apps.audit.services import record_audit
from apps.cases.models import Case
from apps.review.models import DraftingSession, ReportVersion
from apps.review.services import ensure_session_for_draft

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ApproveResult:
    """HTTP outcome for I3."""

    status_code: int
    body: dict[str, Any]


def approve_report_version(
    *,
    user: AbstractBaseUser,
    version_id: int,
    version_number: int | None,
    decision: str,
    comment: str | None = None,
) -> ApproveResult:
    """
    Approve or request changes on one report version (Section C I3).

    One transaction writes Approval (when applicable), state, DraftingSession,
    case status, and AuditEvent.
    """
    if decision not in {
        Approval.Decision.APPROVED,
        Approval.Decision.CHANGES_REQUESTED,
    }:
        return ApproveResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "decision must be approved or changes_requested",
                    "fields": {"decision": ["Invalid"]},
                }
            },
        )
    if version_number is None:
        return ApproveResult(
            status_code=400,
            body={
                "error": {
                    "code": "validation_error",
                    "message": "version_number is required",
                    "fields": {"version_number": ["Required"]},
                }
            },
        )

    with transaction.atomic():
        report = (
            ReportVersion.objects.select_for_update()
            .select_related("case", "created_by")
            .filter(pk=version_id)
            .first()
        )
        if report is None:
            return ApproveResult(
                status_code=404,
                body={
                    "error": {
                        "code": "not_found",
                        "message": "Report version not found",
                        "fields": {},
                    }
                },
            )

        if report.created_by_id == user.pk:
            return ApproveResult(
                status_code=403,
                body={
                    "error": {
                        "code": "self_approval_forbidden",
                        "message": "The author cannot approve their own report",
                        "fields": {},
                    }
                },
            )

        if not can_approve(user, report):
            return ApproveResult(
                status_code=403,
                body={
                    "error": {
                        "code": "forbidden",
                        "message": "Only a supervisor in the same section may approve",
                        "fields": {},
                    }
                },
            )

        if report.state in {
            ReportVersion.State.APPROVED,
            ReportVersion.State.EXPORTED,
        } or Approval.objects.filter(
            report_version=report,
            decision=Approval.Decision.APPROVED,
        ).exists():
            return ApproveResult(
                status_code=409,
                body={
                    "error": {
                        "code": "already_approved",
                        "message": "This version is already approved",
                        "fields": {},
                    }
                },
            )

        if int(version_number) != int(report.version_no):
            return ApproveResult(
                status_code=409,
                body={
                    "error": {
                        "code": "version_changed",
                        "message": "version_number does not match this report version",
                        "fields": {"version_number": ["Mismatch"]},
                    }
                },
            )

        latest_no = (
            ReportVersion.objects.filter(case_id=report.case_id)
            .order_by("-version_no")
            .values_list("version_no", flat=True)
            .first()
        )
        if latest_no is not None and int(latest_no) != int(report.version_no):
            return ApproveResult(
                status_code=409,
                body={
                    "error": {
                        "code": "version_changed",
                        "message": "A newer report version exists",
                        "fields": {"version_number": ["Stale"]},
                    }
                },
            )

        if Approval.objects.filter(report_version=report).exists():
            return ApproveResult(
                status_code=409,
                body={
                    "error": {
                        "code": "already_approved",
                        "message": "An approval decision already exists for this version",
                        "fields": {},
                    }
                },
            )

        now = timezone.now()
        Approval.objects.create(
            report_version=report,
            approver=user,
            decision=decision,
            comment=comment or None,
            decided_at=now,
        )

        session = (
            DraftingSession.objects.filter(
                case=report.case,
                expert_id=report.created_by_id,
                approved_at__isnull=True,
            )
            .order_by("-opened_at")
            .first()
        )
        if session is None:
            session = ensure_session_for_draft(
                case=report.case,
                expert=report.created_by,
                source=report.source,
            )

        if decision == Approval.Decision.APPROVED:
            report.state = ReportVersion.State.APPROVED
            report.save(update_fields=["state"])
            report.case.status = Case.Status.APPROVED
            report.case.save(update_fields=["status"])
            session.approved_at = now
            session.save(update_fields=["approved_at"])
            record_audit(
                case=report.case,
                actor=user,
                action="report_version.approved",
                object_type="report_version",
                object_id=str(report.id),
                details={"version_no": report.version_no, "decision": decision},
            )
            logger.info("Approved report version %s", report.id)
            return ApproveResult(
                status_code=200,
                body={
                    "report_version_id": report.id,
                    "version_number": report.version_no,
                    "decision": decision,
                    "approved_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            )

        report.state = ReportVersion.State.DRAFT
        report.save(update_fields=["state"])
        report.case.status = Case.Status.OPEN
        report.case.save(update_fields=["status"])
        session.change_request_count = int(session.change_request_count) + 1
        session.submitted_at = None
        session.save(update_fields=["change_request_count", "submitted_at"])
        record_audit(
            case=report.case,
            actor=user,
            action="report_version.changes_requested",
            object_type="report_version",
            object_id=str(report.id),
            details={
                "version_no": report.version_no,
                "decision": decision,
                "comment": comment or "",
            },
        )
        logger.info("Changes requested on report version %s", report.id)
        return ApproveResult(
            status_code=200,
            body={
                "report_version_id": report.id,
                "version_number": report.version_no,
                "decision": decision,
                "approved_at": None,
            },
        )
