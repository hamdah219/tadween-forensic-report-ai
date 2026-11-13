"""Tests for ensure_limitations_section."""

from __future__ import annotations

from apps.generation.limitations import ensure_limitations_section
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_ensure_appends_case_specific_when_model_rephrases() -> None:
    """Exact case-specific text is appended when the draft only paraphrased it."""
    findings = sample_findings()
    sections = [
        {
            "heading": "Limitations",
            "text": (
                "Results relate only to the items examined. "
                "The smearing on latent print L1 may have resulted from handling."
            ),
            "source_references": [],
        }
    ]
    out = ensure_limitations_section(sections, findings, SAMPLE_PHRASES)
    text = out[0]["text"]
    assert findings["case_specific_limitations"] in text
    assert "Laboratory standard limitations per SOP." in text
