"""Tests for apps.generation.conclusions."""

from __future__ import annotations

from apps.generation.conclusions import build_conclusions_section, merge_conclusions
from tests.pipeline_fixtures import SAMPLE_PHRASES, sample_findings


def test_correct_phrase_for_each_category() -> None:
    """Each conclusion category uses the template phrase word for word."""
    findings = sample_findings()
    # Identification (default L2)
    text_id = build_conclusions_section(findings, SAMPLE_PHRASES)["text"]
    assert "originated from the same source" in text_id
    assert "L2" in text_id
    assert "E01" in text_id
    assert "right thumb" in text_id
    assert "R-01" in text_id
    assert "L1" not in text_id  # of no value omitted

    # Exclusion
    findings["evidence_items"][0]["latents"][1]["conclusion_category"] = "source_exclusion"
    text_ex = build_conclusions_section(findings, SAMPLE_PHRASES)["text"]
    assert "originated from different sources" in text_ex

    # Inconclusive with reason
    findings["evidence_items"][0]["latents"][1]["conclusion_category"] = "inconclusive"
    findings["evidence_items"][0]["latents"][1]["inconclusive_reason"] = "Distortion."
    text_inc = build_conclusions_section(findings, SAMPLE_PHRASES)["text"]
    assert "unable to identify or exclude" in text_inc
    assert "Distortion." in text_inc


def test_model_conclusions_text_is_discarded() -> None:
    """Any Conclusions section from the model is replaced by software phrases."""
    findings = sample_findings()
    model_sections = [
        {
            "heading": "Items Received",
            "text": "Item E01 received.",
            "source_references": ["E01"],
        },
        {
            "heading": "Examination",
            "text": "Examined.",
            "source_references": ["E01"],
        },
        {
            "heading": "Results",
            "text": "L2 of value.",
            "source_references": ["L2"],
        },
        {
            "heading": "Conclusions",
            "text": "MODEL INVENTED: positive identification of everyone.",
            "source_references": ["L2"],
        },
        {
            "heading": "Limitations",
            "text": "Results relate only to the items examined.",
            "source_references": [],
        },
    ]
    merged = merge_conclusions(model_sections, findings, SAMPLE_PHRASES)
    conclusions = next(section for section in merged if section["heading"] == "Conclusions")
    assert "MODEL INVENTED" not in conclusions["text"]
    assert "originated from the same source" in conclusions["text"]
