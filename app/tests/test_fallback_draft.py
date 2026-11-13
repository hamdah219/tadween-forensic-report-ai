"""Tests for the template-only fallback button on the findings page."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.findings.models import InputRevision
from apps.report_templates.models import TemplateVersion
from apps.review.models import ReportVersion
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings

pytestmark = pytest.mark.django_db


def test_fallback_button_creates_template_only_version(
    case,
    expert,
) -> None:
    """POST action=template_only_draft creates a template_only ReportVersion."""
    TemplateVersion.objects.create(
        report_type="fingerprint",
        version_no=1,
        form_schema={"fields": []},
        section_list=["Results"],
        conclusion_phrases=SAMPLE_PHRASES,
        prompt_version="fingerprint/v1",
        status=TemplateVersion.Status.ACTIVE,
    )
    InputRevision.objects.create(
        case=case,
        revision_no=1,
        findings=sample_findings(),
        created_by=expert,
        created_at=timezone.now(),
    )
    client = Client()
    assert client.login(username="expert1", password="x")
    with patch("apps.findings.views.read_ollama_status", return_value="down"):
        response = client.post(
            reverse("findings_edit", args=[case.id]),
            {"action": "template_only_draft"},
        )
    assert response.status_code == 302
    report = ReportVersion.objects.get(case=case)
    assert report.source == ReportVersion.Source.TEMPLATE_ONLY
    assert report.generation_job_id is None
    assert any(section["heading"] == "Conclusions" for section in report.sections)
