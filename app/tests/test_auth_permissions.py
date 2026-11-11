"""Tests for login redirects, case visibility, and approval permissions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Section, UserRole
from apps.accounts.permissions import can_approve, can_view_case
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture
def seeded(db, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Seed fictional users and cases with a known password."""
    monkeypatch.setenv("SEED_PASSWORD", "seed-pass")
    call_command("seed_fictional")
    return {
        "expert1": User.objects.get(username="expert1"),
        "expert2": User.objects.get(username="expert2"),
        "supervisor1": User.objects.get(username="supervisor1"),
        "case1": Case.objects.get(case_number="FP-TEST-2026-001"),
        "case2": Case.objects.get(case_number="FP-TEST-2026-002"),
        "password": "seed-pass",
    }


def test_pages_redirect_to_login_when_anonymous(seeded: dict) -> None:
    """Case pages redirect anonymous users to login."""
    client = Client()
    list_response = client.get(reverse("case_list"))
    assert list_response.status_code == 302
    assert "/login/" in list_response["Location"]

    detail_response = client.get(reverse("case_detail", args=[seeded["case1"].id]))
    assert detail_response.status_code == 302
    assert "/login/" in detail_response["Location"]


def test_expert_sees_own_case_only(seeded: dict) -> None:
    """expert1 sees case 001 and gets 403 on case 002."""
    client = Client()
    assert client.login(username="expert1", password=seeded["password"])
    list_response = client.get(reverse("case_list"))
    assert list_response.status_code == 200
    body = list_response.content.decode()
    assert "FP-TEST-2026-001" in body
    assert "FP-TEST-2026-002" not in body

    ok = client.get(reverse("case_detail", args=[seeded["case1"].id]))
    assert ok.status_code == 200

    denied = client.get(reverse("case_detail", args=[seeded["case2"].id]))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"


def test_supervisor_sees_section_cases(seeded: dict) -> None:
    """A supervisor sees both cases in their section."""
    client = Client()
    assert client.login(username="supervisor1", password=seeded["password"])
    response = client.get(reverse("case_list"))
    body = response.content.decode()
    assert "FP-TEST-2026-001" in body
    assert "FP-TEST-2026-002" in body
    assert can_view_case(seeded["supervisor1"], seeded["case1"])
    assert can_view_case(seeded["supervisor1"], seeded["case2"])


def test_can_approve_false_for_author_and_other_section(
    seeded: dict,
    template: TemplateVersion,
) -> None:
    """can_approve is false for the author and for a supervisor in another section."""
    other_section = Section.objects.create(name="Documents")
    other_supervisor = User.objects.create_user(username="other_sup", password="x")
    UserRole.objects.create(
        user=other_supervisor,
        section=other_section,
        role=UserRole.Role.SUPERVISOR,
    )
    revision = InputRevision.objects.create(
        case=seeded["case1"],
        revision_no=1,
        findings={"examiner_notes": "notes"},
        created_by=seeded["expert1"],
        created_at=timezone.now(),
    )
    version = ReportVersion.objects.create(
        case=seeded["case1"],
        version_no=1,
        source=ReportVersion.Source.MANUAL,
        generation_job=None,
        input_revision=revision,
        template_version=template,
        sections=[],
        state=ReportVersion.State.DRAFT,
        content_hash="h",
        created_by=seeded["expert1"],
        created_at=timezone.now(),
    )
    assert can_approve(seeded["expert1"], version) is False
    assert can_approve(other_supervisor, version) is False
    assert can_approve(seeded["supervisor1"], version) is True


def test_load_templates_rejects_invalid_and_is_idempotent(
    settings,
    tmp_path: Path,
) -> None:
    """load_templates rejects bad files and does not duplicate on a second run."""
    schema_src = Path(settings.REPORT_TEMPLATES_DIR) / "schema.json"
    good_src = Path(settings.REPORT_TEMPLATES_DIR) / "fingerprint" / "v1.json"
    if not schema_src.is_file():
        pytest.skip("report templates not available in this environment")

    work = tmp_path / "templates"
    (work / "fingerprint").mkdir(parents=True)
    (work / "schema.json").write_text(schema_src.read_text(encoding="utf-8"), encoding="utf-8")
    good = json.loads(good_src.read_text(encoding="utf-8"))
    (work / "fingerprint" / "v1.json").write_text(
        json.dumps(good),
        encoding="utf-8",
    )
    settings.REPORT_TEMPLATES_DIR = str(work)

    call_command("load_templates")
    call_command("load_templates")
    assert TemplateVersion.objects.filter(report_type="fingerprint", version_no=1).count() == 1

    bad = dict(good)
    del bad["section_list"]
    (work / "fingerprint" / "v1.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(CommandError, match="Invalid template"):
        call_command("load_templates")


def test_seed_fictional_requires_password(db, monkeypatch: pytest.MonkeyPatch) -> None:
    """seed_fictional fails clearly when SEED_PASSWORD is missing."""
    monkeypatch.delenv("SEED_PASSWORD", raising=False)
    with pytest.raises(CommandError, match="SEED_PASSWORD"):
        call_command("seed_fictional")
