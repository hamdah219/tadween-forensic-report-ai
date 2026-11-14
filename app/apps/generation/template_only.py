"""Build a complete draft from structured fields alone (no AI call)."""

from __future__ import annotations

from typing import Any

from apps.generation.conclusions import build_conclusions_section, suitability_sentence
from apps.generation.results import comparison_outcome_sentence
from apps.generation.system_fields import examination_system_sentence


def build_template_only_draft(
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Produce all five report sections using fixed sentences and template phrases.

    Used as the fallback and as the baseline comparison draft. No model is called.
    """
    item_lines: list[str] = []
    item_refs: list[str] = []
    exam_lines: list[str] = []
    result_lines: list[str] = []
    result_refs: list[str] = []

    system_sentence = examination_system_sentence(
        findings,
        conclusion_phrases=conclusion_phrases,
    )
    if system_sentence:
        exam_lines.append(system_sentence)

    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("item_id", ""))
        description = str(item.get("description", ""))
        condition = str(item.get("condition", ""))
        item_lines.append(f"Item {item_id}: {description}. Condition on receipt: {condition}.")
        if item_id:
            item_refs.append(item_id)
        exam_lines.append(f"Item {item_id} was examined according to the laboratory method.")
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            latent_id = str(latent.get("latent_id", ""))
            location = str(latent.get("location", ""))
            sentence = suitability_sentence(latent, conclusion_phrases)
            parts: list[str] = []
            if sentence:
                parts.append(sentence)
            if location:
                parts.append(f"Location: {location}.")
            outcome = comparison_outcome_sentence(item_id, latent)
            if outcome:
                parts.append(outcome)
            if parts:
                result_lines.append(" ".join(parts))
            if latent_id:
                result_refs.append(latent_id)
            if item_id:
                result_refs.append(item_id)

    limitation_parts: list[str] = []
    for standard in conclusion_phrases.get("standard_limitations") or []:
        if standard:
            limitation_parts.append(str(standard))
    case_specific = str(findings.get("case_specific_limitations") or "").strip()
    if case_specific:
        limitation_parts.append(case_specific)

    conclusions = build_conclusions_section(findings, conclusion_phrases)

    def _uniq(values: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for value in values:
            if value and value not in seen:
                seen.add(value)
                out.append(value)
        return out

    return [
        {
            "heading": "Items Received",
            "text": " ".join(item_lines).strip(),
            "source_references": _uniq(item_refs),
        },
        {
            "heading": "Examination",
            "text": " ".join(exam_lines).strip(),
            "source_references": _uniq(item_refs),
        },
        {
            "heading": "Results",
            "text": " ".join(result_lines).strip(),
            "source_references": _uniq(result_refs),
        },
        conclusions,
        {
            "heading": "Limitations",
            "text": " ".join(limitation_parts).strip(),
            "source_references": [],
        },
    ]
