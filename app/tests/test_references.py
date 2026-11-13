"""Tests for sanitize_source_references."""

from __future__ import annotations

from apps.generation.references import sanitize_source_references
from tests.pipeline_fixtures import sample_findings


def test_sanitize_drops_examiner_notes_ref() -> None:
    """Non-ID references such as examiner_notes are removed."""
    sections = [
        {
            "heading": "Examination",
            "text": "Processed with CA and BY40.",
            "source_references": ["E01", "examiner_notes", "L2"],
        }
    ]
    out = sanitize_source_references(sections, sample_findings())
    assert out[0]["source_references"] == ["E01", "L2"]
