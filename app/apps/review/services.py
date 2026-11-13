"""Review edits, submit, and drafting-session updates."""

from __future__ import annotations

import logging
from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit.services import record_audit
from apps.cases.models import Case
from apps.generation.result_writer import content_hash_for
from apps.review.models import DraftingSession, ReportVersion

logger = logging.getLogger(__name__)


def method_for_source(source: str) -> str:
    """Map ReportVersion.source to DraftingSession.method."""
    if source == ReportVersion.Source.TEMPLATE_ONLY:
        return DraftingSession.Method.TEMPLATE_ONLY
    return DraftingSession.Method.AI


def get_or_open_session(
    *,
    case: Case,
    expert: AbstractBaseUser,
    method: str,
) -> DraftingSession:
    """
    Return the open drafting session for this case and expert, or create one.

    An open session has submitted_at and approved_at both null, or is the
    latest session still awaiting approval after submit.
    """
    session = (
        DraftingSession.objects.filter(case=case, expert=expert, approved_at__isnull=True)
        .order_by("-opened_at")
        .first()
    )
    if session is not None:
        return session
    return DraftingSession.objects.create(
        case=case,
        method=method,
        expert=expert,
        opened_at=timezone.now(),
        edit_count=0,
        change_request_count=0,
    )


def ensure_session_for_draft(
    *,
    case: Case,
    expert: AbstractBaseUser,
    source: str,
) -> DraftingSession:
    """Open or reuse a drafting session when a draft is first saved."""
    return get_or_open_session(
        case=case,
        expert=expert,
        method=method_for_source(source),
    )


def latest_report_version(case: Case) -> ReportVersion | None:
    """Return the newest report version for the case."""
    return case.report_versions.order_by("-version_no").first()


def parse_sections_from_post(post: Any) -> list[dict[str, Any]]:
    """Parse edited section fields from the review form POST."""
    try:
        total = int(post.get("section-TOTAL_FORMS", "0"))
    except (TypeError, ValueError):
        total = 0
    sections: list[dict[str, Any]] = []
    for index in range(max(total, 0)):
        heading = str(post.get(f"section-{index}-heading", "")).strip()
        text = str(post.get(f"section-{index}-text", ""))
        refs_raw = str(post.get(f"section-{index}-source_references", "")).strip()
        refs = [part.strip() for part in refs_raw.split(",") if part.strip()]
        sections.append(
            {
                "heading": heading,
                "text": text,
                "source_references": refs,
            }
        )
    return sections


@transaction.atomic
def save_edited_version(
    *,
    case: Case,
    user: AbstractBaseUser,
    base: ReportVersion,
    sections: list[dict[str, Any]],
) -> ReportVersion:
    """Create a new ReportVersion (version_no + 1) from an expert edit."""
    last_no = (
        ReportVersion.objects.select_for_update()
        .filter(case=case)
        .aggregate(Max("version_no"))
        .get("version_no__max")
    )
    version_no = 1 if last_no is None else int(last_no) + 1
    report = ReportVersion.objects.create(
        case=case,
        version_no=version_no,
        source=ReportVersion.Source.MANUAL,
        generation_job=None,
        input_revision=base.input_revision,
        template_version=base.template_version,
        sections=sections,
        state=ReportVersion.State.DRAFT,
        content_hash=content_hash_for(sections),
        created_by=user,
        created_at=timezone.now(),
    )
    session = ensure_session_for_draft(case=case, expert=user, source=base.source)
    session.edit_count = int(session.edit_count) + 1
    session.save(update_fields=["edit_count"])
    record_audit(
        case=case,
        actor=user,
        action="report_version.edited",
        object_type="report_version",
        object_id=str(report.id),
        details={"version_no": report.version_no, "edit_count": session.edit_count},
    )
    logger.info("Saved edited report version %s for case %s", report.id, case.id)
    return report


@transaction.atomic
def submit_version(
    *,
    case: Case,
    user: AbstractBaseUser,
    report: ReportVersion,
) -> ReportVersion:
    """Mark a draft version submitted and record DraftingSession.submitted_at."""
    if report.state != ReportVersion.State.DRAFT:
        raise ValueError("Only a draft version can be submitted")
    report.state = ReportVersion.State.SUBMITTED
    report.save(update_fields=["state"])
    case.status = Case.Status.REPORT_SUBMITTED
    case.save(update_fields=["status"])
    session = ensure_session_for_draft(case=case, expert=user, source=report.source)
    session.submitted_at = timezone.now()
    session.save(update_fields=["submitted_at"])
    record_audit(
        case=case,
        actor=user,
        action="report_version.submitted",
        object_type="report_version",
        object_id=str(report.id),
        details={"version_no": report.version_no},
    )
    logger.info("Submitted report version %s", report.id)
    return report
