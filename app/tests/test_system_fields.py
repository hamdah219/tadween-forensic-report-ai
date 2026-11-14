"""Tests for system fields kept out of the model."""

from __future__ import annotations

from apps.generation.prompt_builder import build_prompt
from apps.generation.system_fields import (
    findings_for_model,
    insert_examination_system_sentence,
)
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_system_fields_not_sent_to_model() -> None:
    """Examiner, verifier, and examination date are absent from the model prompt."""
    findings = sample_findings()
    for_model = findings_for_model(findings)
    assert "examiner_name" not in for_model
    assert "verifier_name" not in for_model
    assert "examination_date" not in for_model
    built = build_prompt(
        findings=for_model,
        section_list=["Items Received", "Examination", "Results", "Limitations"],
        report_type="fingerprint",
        prompt_version="fingerprint/v1",
    )
    assert "Ali Hassan" not in built.user
    assert "Sara Ahmed" not in built.user
    assert "2026-03-15" not in built.user


def test_software_inserts_examination_system_sentence() -> None:
    """Software inserts the fixed Examination sentence from system fields."""
    findings = sample_findings()
    sections = [
        {
            "heading": "Examination",
            "text": "Item E01 was processed with cyanoacrylate and BY40.",
            "source_references": ["E01"],
        }
    ]
    out = insert_examination_system_sentence(
        sections,
        findings,
        conclusion_phrases=SAMPLE_PHRASES,
    )
    text = out[0]["text"]
    assert text.startswith(
        "Examined by Ali Hassan on 2026-03-15. Verified by Sara Ahmed."
    )
    assert "cyanoacrylate" in text
