"""Tests for Section E tables, constraints, and integrity rules."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.accounts.models import Section, UserRole
from apps.approval.models import Approval
from apps.audit.models import AuditEvent
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.report_templates.models import TemplateVersion
from apps.review.models import DraftingSession, ReportVersion

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_user_role_unique_user_section(section: Section, expert: object) -> None:
    """One user may have only one role in a section."""
    UserRole.objects.create(user=expert, section=section, role=UserRole.Role.EXPERT)
    with pytest.raises(IntegrityError), transaction.atomic():
        UserRole.objects.create(
            user=expert,
            section=section,
            role=UserRole.Role.SUPERVISOR,
        )


def test_user_role_check_rejects_bad_role(section: Section, expert: object) -> None:
    """Role CHECK rejects values outside expert/supervisor/admin."""
    with pytest.raises(IntegrityError), transaction.atomic():
        UserRole.objects.create(user=expert, section=section, role="viewer")


def test_case_number_unique(section: Section, expert: object, expert_role: object) -> None:
    """case_number is unique."""
    Case.objects.create(
        case_number="FP-1",
        section=section,
        report_type="fingerprint",
        assigned_expert=expert,
        status=Case.Status.OPEN,
        created_at=timezone.now(),
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Case.objects.create(
            case_number="FP-1",
            section=section,
            report_type="fingerprint",
            assigned_expert=expert,
            status=Case.Status.OPEN,
            created_at=timezone.now(),
        )


def test_case_status_check(section: Section, expert: object, expert_role: object) -> None:
    """Case status CHECK rejects unknown values."""
    with pytest.raises(IntegrityError), transaction.atomic():
        Case.objects.create(
            case_number="FP-BAD",
            section=section,
            report_type="fingerprint",
            assigned_expert=expert,
            status="pending",
            created_at=timezone.now(),
        )


def test_template_version_unique_and_status_check(db) -> None:
    """Template unique (report_type, version_no) and status CHECK."""
    TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={},
        section_list=[],
        conclusion_phrases={},
        prompt_version="v1",
        status=TemplateVersion.Status.ACTIVE,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        TemplateVersion.objects.create(
            report_type="fingerprint",
            version_no=1,
            form_schema={},
            section_list=[],
            conclusion_phrases={},
            prompt_version="v1",
            status=TemplateVersion.Status.ACTIVE,
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        TemplateVersion.objects.create(
            report_type="fingerprint",
            version_no=2,
            form_schema={},
            section_list=[],
            conclusion_phrases={},
            prompt_version="v1",
            status="draft",
        )


def test_input_revision_unique_and_immutable(
    case: Case,
    expert: object,
    revision: InputRevision,
) -> None:
    """Unique (case, revision_no); updates are rejected; next edit is +1."""
    with pytest.raises(IntegrityError), transaction.atomic():
        InputRevision.objects.bulk_create(
            [
                InputRevision(
                    case=case,
                    revision_no=1,
                    findings={"examiner_notes": "dup"},
                    created_by=expert,
                    created_at=timezone.now(),
                )
            ]
        )

    revision.findings = {"examiner_notes": "changed"}
    with pytest.raises(ValueError, match="cannot be updated"):
        revision.save()

    second = InputRevision.objects.create(
        case=case,
        revision_no=2,
        findings={"examiner_notes": "new edit"},
        created_by=expert,
        created_at=timezone.now(),
    )
    assert second.revision_no == revision.revision_no + 1


def test_generation_job_unique_and_status_check(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    job: GenerationJob,
) -> None:
    """Unique (requested_by, idempotency_key) and status CHECK."""
    with pytest.raises(IntegrityError), transaction.atomic():
        GenerationJob.objects.create(
            case=case,
            input_revision=revision,
            template_version=template,
            requested_by=expert,
            idempotency_key=job.idempotency_key,
            request_hash="x",
            idempotency_expires_at=timezone.now() + timedelta(hours=24),
            status=GenerationJob.Status.QUEUED,
            created_at=timezone.now(),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        GenerationJob.objects.create(
            case=case,
            input_revision=revision,
            template_version=template,
            requested_by=expert,
            idempotency_key=uuid4(),
            request_hash="x",
            idempotency_expires_at=timezone.now() + timedelta(hours=24),
            status="waiting",
            created_at=timezone.now(),
        )


def test_report_version_unique_source_state_checks(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
    report_version: ReportVersion,
) -> None:
    """Unique (case, version_no) and source/state CHECKs."""
    with pytest.raises(IntegrityError), transaction.atomic():
        ReportVersion.objects.create(
            case=case,
            version_no=1,
            source=ReportVersion.Source.MANUAL,
            generation_job=None,
            input_revision=revision,
            template_version=template,
            sections=[],
            state=ReportVersion.State.DRAFT,
            content_hash="h2",
            created_by=expert,
            created_at=timezone.now(),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        ReportVersion.objects.create(
            case=case,
            version_no=2,
            source="llm",
            generation_job=None,
            input_revision=revision,
            template_version=template,
            sections=[],
            state=ReportVersion.State.DRAFT,
            content_hash="h3",
            created_by=expert,
            created_at=timezone.now(),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        ReportVersion.objects.create(
            case=case,
            version_no=3,
            source=ReportVersion.Source.MANUAL,
            generation_job=None,
            input_revision=revision,
            template_version=template,
            sections=[],
            state="review",
            content_hash="h4",
            created_by=expert,
            created_at=timezone.now(),
        )


def test_approved_report_version_cannot_be_updated(
    approved_version: ReportVersion,
) -> None:
    """An approved report version cannot be updated."""
    approved_version.sections = [{"heading": "x", "text": "y", "source_references": []}]
    with pytest.raises(ValueError, match="cannot be updated"):
        approved_version.save()


def test_approval_decision_check_and_clean_self_approval(
    report_version: ReportVersion,
    expert: object,
    supervisor: object,
) -> None:
    """Decision CHECK and clean() reject self-approval."""
    with pytest.raises(ValidationError) as exc:
        Approval(
            report_version=report_version,
            approver=expert,
            decision=Approval.Decision.APPROVED,
            decided_at=timezone.now(),
        ).full_clean()
    assert "self_approval_forbidden" in str(exc.value)

    with pytest.raises(IntegrityError), transaction.atomic():
        Approval.objects.bulk_create(
            [
                Approval(
                    report_version=report_version,
                    approver=supervisor,
                    decision="maybe",
                    decided_at=timezone.now(),
                )
            ]
        )


def test_self_approval_trigger_rejects_author(
    report_version: ReportVersion,
    expert: object,
) -> None:
    """Database trigger rejects approval by report_version.created_by."""
    with pytest.raises(Exception, match="self_approval_forbidden"), transaction.atomic():
        Approval.objects.bulk_create(
            [
                Approval(
                    report_version=report_version,
                    approver=expert,
                    decision=Approval.Decision.APPROVED,
                    decided_at=timezone.now(),
                )
            ]
        )


def test_drafting_session_method_check(case: Case, expert: object) -> None:
    """DraftingSession method CHECK rejects bad values."""
    with pytest.raises(IntegrityError), transaction.atomic():
        DraftingSession.objects.create(
            case=case,
            method="hybrid",
            expert=expert,
            opened_at=timezone.now(),
        )


def test_audit_event_append_only(case: Case, expert: object) -> None:
    """AuditEvent cannot be updated or deleted."""
    event = AuditEvent.objects.create(
        case=case,
        actor=expert,
        action="case.created",
        object_type="case",
        object_id=str(case.id),
        details={},
        created_at=timezone.now(),
    )
    event.action = "case.updated"
    with pytest.raises(ValueError, match="cannot be updated"):
        event.save()
    with pytest.raises(ValueError, match="cannot be deleted"):
        event.delete()


def test_audit_event_db_trigger_blocks_queryset_and_sql(
    case: Case,
    expert: object,
) -> None:
    """Database triggers reject queryset.update/delete and raw SQL on audit_event."""
    event = AuditEvent.objects.create(
        case=case,
        actor=expert,
        action="case.created",
        object_type="case",
        object_id=str(case.id),
        details={},
        created_at=timezone.now(),
    )
    with pytest.raises(Exception, match="audit_event_append_only"), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).update(action="case.updated")
    with pytest.raises(Exception, match="audit_event_append_only"), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).delete()
    with pytest.raises(Exception, match="audit_event_append_only"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE audit_event SET action = %s WHERE id = %s",
                ["case.updated", event.pk],
            )
    with pytest.raises(Exception, match="audit_event_append_only"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM audit_event WHERE id = %s", [event.pk])


def test_input_revision_db_trigger_blocks_queryset_and_sql(
    revision: InputRevision,
) -> None:
    """Database trigger rejects queryset.update and raw SQL UPDATE on input_revision."""
    with pytest.raises(Exception, match="input_revision_immutable"), transaction.atomic():
        InputRevision.objects.filter(pk=revision.pk).update(revision_no=99)
    with pytest.raises(Exception, match="input_revision_immutable"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE input_revision SET revision_no = %s WHERE id = %s",
                [99, revision.pk],
            )


def test_examiner_notes_limit(case: Case, expert: object) -> None:
    """examiner_notes over 14413 is rejected; exactly 14413 is accepted."""
    with pytest.raises(ValidationError):
        InputRevision.objects.create(
            case=case,
            revision_no=10,
            findings={"examiner_notes": "x" * 14414},
            created_by=expert,
            created_at=timezone.now(),
        )

    accepted = InputRevision.objects.create(
        case=case,
        revision_no=11,
        findings={"examiner_notes": "y" * 14413},
        created_by=expert,
        created_at=timezone.now(),
    )
    assert len(accepted.findings["examiner_notes"]) == 14413


def test_generation_job_queued_partial_index_exists(db) -> None:
    """Partial index on generation_job.created_at WHERE status=queued exists."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE tablename = 'generation_job'
              AND indexname = 'generation_job_queued_created'
            """
        )
        row = cursor.fetchone()
    assert row is not None
