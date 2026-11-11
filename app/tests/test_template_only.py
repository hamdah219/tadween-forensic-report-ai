"""Tests for apps.generation.template_only."""

from __future__ import annotations

from unittest.mock import patch

from apps.generation.conclusions import FULL_DRAFT_HEADINGS
from apps.generation.output_validator import validate_all
from apps.generation.template_only import build_template_only_draft
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_template_only_produces_all_sections_without_ai() -> None:
    """Template-only builds every section and never calls Ollama."""
    findings = sample_findings()
    with patch("apps.generation.ollama_client.generate") as generate:
        sections = build_template_only_draft(findings, SAMPLE_PHRASES)
    generate.assert_not_called()
    headings = [section["heading"] for section in sections]
    assert headings == list(FULL_DRAFT_HEADINGS)
    assert "E01" in sections[0]["text"]
    assert "of no value" in sections[2]["text"]
    assert "originated from the same source" in sections[3]["text"]
    assert findings["case_specific_limitations"] in sections[4]["text"]
    assert validate_all(sections, findings, SAMPLE_PHRASES).ok
