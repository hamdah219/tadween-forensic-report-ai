"""Shared fictional findings and template phrases for pipeline module tests."""

from __future__ import annotations

from typing import Any

SAMPLE_PHRASES: dict[str, Any] = {
    "suitability": [
        "Latent print [L-ID] is of value for comparison.",
        "Latent print [L-ID] is of no value for comparison.",
    ],
    "categories": {
        "source_identification": (
            "Latent print [L-ID] on item [I-ID] and the [finger position] "
            "of [reference ID] originated from the same source."
        ),
        "source_exclusion": (
            "Latent print [L-ID] and the reference prints of [reference ID] "
            "originated from different sources."
        ),
        "inconclusive": (
            "The examiner was unable to identify or exclude [reference ID] "
            "as the source of latent print [L-ID]."
        ),
    },
    "inconclusive_reasons": [
        "Insufficient quality or clarity.",
        "Distortion.",
        "Other (free text).",
    ],
    "standard_limitations": [
        "Results relate only to the items examined.",
        "Laboratory standard limitations per SOP.",
    ],
    "prohibited_phrases": [
        "individualize",
        "match",
        "100% certain",
        "positive identification",
    ],
    "examination_sentence": "Examined by {examiner} on {date}. Verified by {verifier}.",
    "equipment_and_methods": [
        "microscope",
        "digital microscope",
        "cyanoacrylate",
        "CA",
        "BY40",
        "basic yellow 40",
        "ninhydrin",
        "DFO",
        "1,8-diazafluoren-9-one",
        "AFIS",
        "laser",
        "ALS",
        "alternate light source",
        "powder",
        "adhesive-side powder",
    ],
    "equipment_and_methods_synonyms": [
        ["ALS", "alternate light source"],
        ["CA", "cyanoacrylate"],
        ["BY40", "basic yellow 40"],
        ["DFO", "1,8-diazafluoren-9-one"],
    ],
}


def sample_findings(**overrides: Any) -> dict[str, Any]:
    """Return one fictional fingerprint findings payload."""
    data: dict[str, Any] = {
        "evidence_items": [
            {
                "item_id": "E01",
                "description": "Glass tumbler from kitchen counter Loc A",
                "condition": "Sealed bag",
                "latents": [
                    {
                        "latent_id": "L1",
                        "location": "rim",
                        "suitability": "of_no_value",
                        "conclusion_category": None,
                        "inconclusive_reason": None,
                    },
                    {
                        "latent_id": "L2",
                        "location": "lower body",
                        "suitability": "of_value",
                        "conclusion_category": "source_identification",
                        "inconclusive_reason": None,
                        "reference_id": "R-01",
                        "finger_position": "right thumb",
                    },
                ],
            }
        ],
        "case_specific_limitations": (
            "Smearing on latent L1 may have resulted from handling before recovery."
        ),
        "examiner_name": "Ali Hassan",
        "verifier_name": "Sara Ahmed",
        "examination_date": "2026-03-15",
        "examiner_notes": (
            "Case FP-TEST-2026-001. "
            "E01 glass tumbler, Loc A. cyanoacrylate fuming + BY40. "
            "2 latents developed. L1 rim NV. "
            "L2 lower body compared with R-01 right thumb, blind verified."
        ),
    }
    data.update(overrides)
    return data
