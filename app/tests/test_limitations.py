"""Tests for assemble_limitations_section."""

from __future__ import annotations

from apps.generation.limitations import assemble_limitations_section
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_smearing_limitation_appears_exactly_once() -> None:
    """Case-specific smearing text appears once even when the model paraphrased it."""
    findings = sample_findings()
    case_specific = findings["case_specific_limitations"]
    sections = [
        {
            "heading": "Limitations",
            "text": (
                "The smearing on latent L1 may have resulted from handling before "
                "recovery, which could potentially limit its comparability. "
                f"{case_specific}"
            ),
            "source_references": [],
        }
    ]
    out = assemble_limitations_section(sections, findings, SAMPLE_PHRASES)
    text = out[0]["text"]
    assert text.count(case_specific) == 1
    assert "potentially limit its comparability" not in text
    assert text.startswith("Results relate only to the items examined.")
    assert "Laboratory standard limitations per SOP." in text
