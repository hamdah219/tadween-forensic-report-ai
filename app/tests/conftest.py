"""Shared fixtures for Section E model tests."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.accounts.models import Section, UserRole
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.generation.models import GenerationJob
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion

User = get_user_model()


def pytest_configure(config: pytest.Config) -> None:
    """Register the ollama marker."""
    config.addinivalue_line(
        "markers",
        "ollama: real Ollama integration (skipped unless pytest -m ollama)",
    )


def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    """Skip ollama tests unless the user selected them with -m ollama."""
    markexpr = getattr(config.option, "markexpr", "") or ""
    if "ollama" in markexpr and "not ollama" not in markexpr:
        return
    skip_ollama = pytest.mark.skip(
        reason="ollama integration; run with: pytest -m ollama",
    )
    for item in items:
        if "ollama" in item.keywords:
            item.add_marker(skip_ollama)


@pytest.fixture
def section(db) -> Section:
    """Create one section."""
    return Section.objects.create(name="Fingerprints")


@pytest.fixture
def expert(db) -> object:
    """Create an expert user."""
    return User.objects.create_user(username="expert1", password="x")


@pytest.fixture
def supervisor(db) -> object:
    """Create a supervisor user."""
    return User.objects.create_user(username="supervisor1", password="x")


@pytest.fixture
def expert_role(section: Section, expert: object) -> UserRole:
    """Assign the expert role in the section."""
    return UserRole.objects.create(
        user=expert,
        section=section,
        role=UserRole.Role.EXPERT,
    )


@pytest.fixture
def case(section: Section, expert: object, expert_role: UserRole) -> Case:
    """Create one open case."""
    return Case.objects.create(
        case_number="FP-TEST-2026-001",
        section=section,
        report_type="fingerprint",
        assigned_expert=expert,
        status=Case.Status.OPEN,
        created_at=timezone.now(),
    )


@pytest.fixture
def template(db) -> TemplateVersion:
    """Create one active template version."""
    return TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Findings"],
        conclusion_phrases={"prohibited": []},
        prompt_version="v1",
        status=TemplateVersion.Status.ACTIVE,
    )


@pytest.fixture
def revision(case: Case, expert: object) -> InputRevision:
    """Create findings revision 1."""
    return InputRevision.objects.create(
        case=case,
        revision_no=1,
        findings={"examiner_notes": "Latent L1 of value."},
        created_by=expert,
        created_at=timezone.now(),
    )


@pytest.fixture
def job(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    expert: object,
) -> GenerationJob:
    """Create one queued generation job."""
    now = timezone.now()
    return GenerationJob.objects.create(
        case=case,
        input_revision=revision,
        template_version=template,
        requested_by=expert,
        idempotency_key=uuid4(),
        request_hash="abc",
        idempotency_expires_at=now + timedelta(hours=24),
        status=GenerationJob.Status.QUEUED,
        created_at=now,
    )


@pytest.fixture
def report_version(
    case: Case,
    revision: InputRevision,
    template: TemplateVersion,
    job: GenerationJob,
    expert: object,
) -> ReportVersion:
    """Create a draft report version linked to a job."""
    return ReportVersion.objects.create(
        case=case,
        version_no=1,
        source=ReportVersion.Source.AI_DRAFT,
        generation_job=job,
        input_revision=revision,
        template_version=template,
        sections=[{"heading": "Findings", "text": "Draft", "source_references": []}],
        state=ReportVersion.State.DRAFT,
        content_hash="hash1",
        created_by=expert,
        created_at=timezone.now(),
    )


@pytest.fixture
def approved_version(report_version: ReportVersion) -> ReportVersion:
    """Mark the report version approved."""
    report_version.state = ReportVersion.State.APPROVED
    report_version.save(update_fields=["state"])
    return report_version


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(tz=UTC)
