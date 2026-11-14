"""Unit tests for eval pipeline checklist coverage (no Ollama)."""

from __future__ import annotations

from apps.generation.checklist_scoring import checklist_coverage
from apps.generation.eval_pipeline import run_template_only_pipeline
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_template_only_pipeline_passes_validators() -> None:
    """Template-only draft from sample findings passes V1–V9."""
    sections, validation, meta = run_template_only_pipeline(sample_findings(), SAMPLE_PHRASES)
    assert validation.ok, validation.message
    assert meta["source"] == "template_only"
    assert any(s["heading"] == "Conclusions" for s in sections)


def test_checklist_coverage_full_for_template_only() -> None:
    """A complete draft covering IDs and phrases scores 100% on a small checklist."""
    findings = sample_findings()
    sections, validation, _meta = run_template_only_pipeline(findings, SAMPLE_PHRASES)
    assert validation.ok
    checklist = {
        "item_ids": ["E01"],
        "latent_ids": ["L1", "L2"],
        "locations": ["rim", "lower body"],
        "suitabilities": ["L1:of_no_value", "L2:of_value"],
        "conclusions": [
            (
                "Latent print L2 on item E01 and the right thumb of R-01 "
                "originated from the same source."
            )
        ],
        "limitations": [
            "Results relate only to the items examined.",
            "Laboratory standard limitations per SOP.",
            "Smearing on latent L1 may have resulted from handling before recovery.",
        ],
    }
    share, _present, missing = checklist_coverage(sections, checklist)
    assert share == 1.0, missing
