"""Tests for software-built suitability in Results."""

from __future__ import annotations

from apps.generation.results import (
    comparison_outcome_sentence,
    ensure_suitability_in_results,
)
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_ensure_suitability_inserts_missing_sentences() -> None:
    """Software inserts exact suitability sentences when the model omitted them."""
    findings = sample_findings()
    sections = [
        {
            "heading": "Results",
            "text": "Location: rim. Location: lower body. Ridge detail on L2 was clear.",
            "source_references": ["L1", "L2"],
        }
    ]
    out = ensure_suitability_in_results(sections, findings, SAMPLE_PHRASES)
    text = out[0]["text"]
    assert "Latent print L1 is of no value for comparison." in text
    assert "Latent print L2 is of value for comparison." in text
    assert "Ridge detail on L2 was clear." in text


def test_comparison_outcome_matches_category() -> None:
    """Detailed outcome wording follows the examiner category."""
    latent = sample_findings()["evidence_items"][0]["latents"][1]
    sentence = comparison_outcome_sentence("E01", latent)
    assert sentence is not None
    assert "source identification" in sentence
    assert "L2" in sentence
