"""Tests for apps.generation.placeholders."""

from __future__ import annotations

from apps.generation.placeholders import pseudonymize, restore
from tests.pipeline_fixtures import sample_findings


def test_round_trip_restores_exact_original() -> None:
    """Pseudonymize then restore returns the original examiner_notes text."""
    findings = sample_findings()
    original_notes = findings["examiner_notes"]
    pseudo, mapping = pseudonymize(findings)
    assert "[CASE_NO]" in pseudo["examiner_notes"]
    assert "[PERSON_1]" in pseudo["examiner_notes"]
    assert "[DATE_1]" in pseudo["examiner_notes"]
    assert "FP-TEST-2026-001" not in pseudo["examiner_notes"]
    assert "Ali Hassan" not in pseudo["examiner_notes"]
    restored = restore(pseudo["examiner_notes"], mapping)
    assert restored == original_notes


def test_evidence_and_latent_ids_untouched() -> None:
    """Evidence and latent IDs are not replaced by placeholders."""
    findings = sample_findings()
    pseudo, _mapping = pseudonymize(findings)
    notes = pseudo["examiner_notes"]
    assert "E01" in notes
    assert "L1" in notes
    assert "L2" in notes
    assert "R-01" in notes
    item = pseudo["evidence_items"][0]
    assert item["item_id"] == "E01"
    assert item["latents"][0]["latent_id"] == "L1"
    assert item["latents"][1]["latent_id"] == "L2"
