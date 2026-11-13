"""Tests for apps.generation.placeholders."""

from __future__ import annotations

from apps.generation.placeholders import pseudonymize, restore
from apps.generation.system_fields import findings_for_model
from tests.pipeline_fixtures import sample_findings


def test_round_trip_restores_exact_original() -> None:
    """Pseudonymize then restore returns the original examiner_notes text."""
    findings = sample_findings()
    original_notes = findings["examiner_notes"]
    # Model payload omits system fields; case number in notes is still masked.
    for_model = findings_for_model(findings)
    pseudo, mapping = pseudonymize(for_model)
    assert "[CASE_NO]" in pseudo["examiner_notes"]
    assert "FP-TEST-2026-001" not in pseudo["examiner_notes"]
    assert "examiner_name" not in pseudo
    restored = restore(pseudo["examiner_notes"], mapping)
    assert restored == original_notes


def test_system_field_names_masked_when_present() -> None:
    """Examiner and verifier names become placeholders if left in the payload."""
    findings = sample_findings()
    pseudo, mapping = pseudonymize(findings)
    assert pseudo["examiner_name"].startswith("[PERSON_")
    assert "Ali Hassan" not in pseudo["examiner_name"]
    assert restore(pseudo["examiner_name"], mapping) == "Ali Hassan"


def test_evidence_and_latent_ids_untouched() -> None:
    """Evidence and latent IDs are not replaced by placeholders."""
    findings = sample_findings()
    for_model = findings_for_model(findings)
    pseudo, _mapping = pseudonymize(for_model)
    notes = pseudo["examiner_notes"]
    assert "E01" in notes
    assert "L1" in notes
    assert "L2" in notes
    assert "R-01" in notes
    item = pseudo["evidence_items"][0]
    assert item["item_id"] == "E01"
    assert item["latents"][0]["latent_id"] == "L1"
    assert item["latents"][1]["latent_id"] == "L2"
