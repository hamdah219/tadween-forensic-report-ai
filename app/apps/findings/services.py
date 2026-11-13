"""Create immutable findings revisions."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.audit.services import record_audit
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.findings.validation import validate_findings_payload
from apps.report_templates.models import TemplateVersion


def active_template_for(case: Case) -> TemplateVersion | None:
    """Return the active TemplateVersion for the case report type."""
    return (
        TemplateVersion.objects.filter(
            report_type=case.report_type,
            status=TemplateVersion.Status.ACTIVE,
        )
        .order_by("-version_no")
        .first()
    )


def latest_revision(case: Case) -> InputRevision | None:
    """Return the newest InputRevision for the case, if any."""
    return case.input_revisions.order_by("-revision_no").first()


@transaction.atomic
def save_findings_revision(
    *,
    case: Case,
    user: AbstractBaseUser,
    raw_findings: dict[str, Any],
    template: TemplateVersion | None,
) -> tuple[InputRevision | None, dict[str, list[str]]]:
    """Validate findings and insert a new InputRevision (revision_no + 1)."""
    phrases = template.conclusion_phrases if template is not None else {}
    clean, errors = validate_findings_payload(raw_findings, conclusion_phrases=phrases)
    if errors or clean is None:
        return None, errors

    last = (
        InputRevision.objects.select_for_update()
        .filter(case=case)
        .aggregate(Max("revision_no"))
        .get("revision_no__max")
    )
    next_no = 1 if last is None else int(last) + 1
    revision = InputRevision(
        case=case,
        revision_no=next_no,
        findings=clean,
        created_by=user,
        created_at=timezone.now(),
    )
    revision.save()
    record_audit(
        case=case,
        actor=user,
        action="findings.saved",
        object_type="input_revision",
        object_id=str(revision.id),
        details={"revision_no": revision.revision_no},
    )
    return revision, {}
