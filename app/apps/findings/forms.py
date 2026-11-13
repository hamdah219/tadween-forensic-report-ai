"""Parse the findings HTML form into a findings dict."""

from __future__ import annotations

from typing import Any

from django.http import QueryDict


def parse_findings_post(post: QueryDict) -> dict[str, Any]:
    """Build a findings payload from the HTML form POST data."""
    try:
        item_total = int(post.get("evidence-TOTAL_FORMS", "0"))
    except ValueError:
        item_total = 0

    evidence_items: list[dict[str, Any]] = []
    for index in range(max(item_total, 0)):
        prefix = f"evidence-{index}"
        try:
            latent_total = int(post.get(f"{prefix}-latent-TOTAL_FORMS", "0"))
        except ValueError:
            latent_total = 0
        latents: list[dict[str, Any]] = []
        for latent_index in range(max(latent_total, 0)):
            lprefix = f"{prefix}-latent-{latent_index}"
            suitability = post.get(f"{lprefix}-suitability", "").strip()
            conclusion = post.get(f"{lprefix}-conclusion_category", "").strip() or None
            reason = post.get(f"{lprefix}-inconclusive_reason", "").strip() or None
            latent: dict[str, Any] = {
                "latent_id": post.get(f"{lprefix}-latent_id", "").strip(),
                "location": post.get(f"{lprefix}-location", "").strip(),
                "suitability": suitability,
                "conclusion_category": conclusion,
                "inconclusive_reason": reason,
            }
            reference_id = post.get(f"{lprefix}-reference_id", "").strip()
            finger_position = post.get(f"{lprefix}-finger_position", "").strip()
            if reference_id:
                latent["reference_id"] = reference_id
            if finger_position:
                latent["finger_position"] = finger_position
            latents.append(latent)
        evidence_items.append(
            {
                "item_id": post.get(f"{prefix}-item_id", "").strip(),
                "description": post.get(f"{prefix}-description", "").strip(),
                "condition": post.get(f"{prefix}-condition", "").strip(),
                "latents": latents,
            }
        )

    return {
        "evidence_items": evidence_items,
        "case_specific_limitations": post.get("case_specific_limitations", ""),
        "examiner_notes": post.get("examiner_notes", ""),
        "examiner_name": post.get("examiner_name", "").strip(),
        "verifier_name": post.get("verifier_name", "").strip(),
        "examination_date": post.get("examination_date", "").strip(),
    }


def findings_form_context(
    findings: dict[str, Any] | None,
    *,
    errors: dict[str, list[str]] | None = None,
    conclusion_phrases: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build template context for the findings editor."""
    data = findings or {}
    items = data.get("evidence_items") or [
        {
            "item_id": "",
            "description": "",
            "condition": "",
            "latents": [
                {
                    "latent_id": "",
                    "location": "",
                    "suitability": "",
                    "conclusion_category": "",
                    "inconclusive_reason": "",
                }
            ],
        }
    ]
    phrases = conclusion_phrases or {}
    return {
        "evidence_items": items,
        "examiner_notes": data.get("examiner_notes", ""),
        "case_specific_limitations": data.get("case_specific_limitations", ""),
        "examiner_name": data.get("examiner_name", ""),
        "verifier_name": data.get("verifier_name", ""),
        "examination_date": data.get("examination_date", ""),
        "field_errors": errors or {},
        "suitability_choices": [
            ("of_value", "of value for comparison"),
            ("of_no_value", "of no value for comparison"),
        ],
        "conclusion_choices": [
            ("source_identification", "Source identification"),
            ("source_exclusion", "Source exclusion"),
            ("inconclusive", "Inconclusive"),
        ],
        "inconclusive_reasons": phrases.get("inconclusive_reasons", []),
        "form_schema": phrases,  # template phrases used by the form
    }
