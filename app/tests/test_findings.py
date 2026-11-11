"""Tests for findings entry and InputRevision creation."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts.models import UserRole
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.report_templates.models import TemplateVersion

User = get_user_model()
pytestmark = pytest.mark.django_db


def _findings_post(**overrides: object) -> dict[str, str]:
    """Minimal valid findings form POST body."""
    data = {
        "evidence-TOTAL_FORMS": "1",
        "evidence-0-item_id": "E01",
        "evidence-0-description": "Glass tumbler",
        "evidence-0-condition": "Sealed",
        "evidence-0-latent-TOTAL_FORMS": "1",
        "evidence-0-latent-0-latent_id": "L1",
        "evidence-0-latent-0-location": "Rim",
        "evidence-0-latent-0-suitability": "of_no_value",
        "evidence-0-latent-0-conclusion_category": "",
        "evidence-0-latent-0-inconclusive_reason": "",
        "case_specific_limitations": "Training exhibit only.",
        "examiner_notes": "Notes",
    }
    data.update({k: str(v) for k, v in overrides.items()})
    return data


@pytest.fixture
def findings_template(db) -> TemplateVersion:
    """Active template with inconclusive reasons for the form."""
    return TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Results"],
        conclusion_phrases={
            "suitability": ["of value", "of no value"],
            "categories": {
                "source_identification": "id",
                "source_exclusion": "ex",
                "inconclusive": "inc",
            },
            "inconclusive_reasons": [
                "Insufficient quality or clarity.",
                "Distortion.",
                "Other (free text).",
            ],
            "standard_limitations": ["Results relate only to the items examined."],
            "prohibited_phrases": ["match"],
        },
        prompt_version="v1",
        status=TemplateVersion.Status.ACTIVE,
    )


def test_only_assigned_expert_can_save_findings(
    case: Case,
    expert: object,
    supervisor: object,
    findings_template: TemplateVersion,
) -> None:
    """A non-assigned user cannot POST findings; the expert can."""
    UserRole.objects.create(
        user=supervisor,
        section=case.section,
        role=UserRole.Role.SUPERVISOR,
    )
    client = Client()
    url = reverse("findings_edit", args=[case.id])
    assert client.login(username="supervisor1", password="x")
    denied = client.post(url, _findings_post())
    assert denied.status_code == 403
    assert InputRevision.objects.filter(case=case).count() == 0

    client.logout()
    assert client.login(username="expert1", password="x")
    ok = client.post(url, _findings_post())
    assert ok.status_code == 302
    assert InputRevision.objects.filter(case=case).count() == 1


def test_new_edit_creates_new_revision(
    case: Case,
    expert: object,
    findings_template: TemplateVersion,
) -> None:
    """Saving findings twice creates revision 1 then revision 2."""
    client = Client()
    assert client.login(username="expert1", password="x")
    url = reverse("findings_edit", args=[case.id])
    assert client.post(url, _findings_post(examiner_notes="first")).status_code == 302
    assert client.post(url, _findings_post(examiner_notes="second")).status_code == 302
    revisions = list(
        InputRevision.objects.filter(case=case)
        .order_by("revision_no")
        .values_list(
            "revision_no",
            "findings",
        )
    )
    assert [row[0] for row in revisions] == [1, 2]
    assert revisions[0][1]["examiner_notes"] == "first"
    assert revisions[1][1]["examiner_notes"] == "second"


def test_findings_field_errors_shown(
    case: Case,
    expert: object,
    findings_template: TemplateVersion,
) -> None:
    """Invalid suitability returns 400 with field errors on the form."""
    client = Client()
    assert client.login(username="expert1", password="x")
    url = reverse("findings_edit", args=[case.id])
    response = client.post(
        url,
        _findings_post(**{"evidence-0-latent-0-suitability": "maybe"}),
    )
    assert response.status_code == 400
    assert b"suitability" in response.content
    assert InputRevision.objects.filter(case=case).count() == 0
