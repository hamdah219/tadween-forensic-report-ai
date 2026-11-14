"""Software-built suitability sentences for Results (template responsibility map)."""

from __future__ import annotations

from typing import Any

from apps.findings.validation import (
    CONCLUSION_INCONCLUSIVE,
    CONCLUSION_SOURCE_EXCLUSION,
    CONCLUSION_SOURCE_ID,
    SUITABILITY_OF_VALUE,
)
from apps.generation.conclusions import suitability_sentence


def comparison_outcome_sentence(
    item_id: str,
    latent: dict[str, Any],
) -> str | None:
    """
    Detailed Results comparison wording that matches the examiner's category.

    Used by template-only drafts and evaluation reference reports. Software does
    not invent a different outcome than the structured fields.
    """
    if latent.get("suitability") != SUITABILITY_OF_VALUE:
        return None
    latent_id = str(latent.get("latent_id", ""))
    category = latent.get("conclusion_category")
    reference_id = str(latent.get("reference_id") or "[reference ID]")
    finger = str(latent.get("finger_position") or "[finger position]")
    if category == CONCLUSION_SOURCE_ID:
        return (
            f"Comparison of latent print {latent_id} on item {item_id} with the "
            f"{finger} of {reference_id} supports source identification."
        )
    if category == CONCLUSION_SOURCE_EXCLUSION:
        return (
            f"Comparison of latent print {latent_id} with the reference prints of "
            f"{reference_id} supports source exclusion."
        )
    if category == CONCLUSION_INCONCLUSIVE:
        reason = str(latent.get("inconclusive_reason") or "").strip()
        sentence = (
            f"Comparison of latent print {latent_id} with {reference_id} "
            f"was inconclusive."
        )
        if reason:
            sentence = f"{sentence} Reason: {reason}"
        return sentence
    return None


def ensure_suitability_in_results(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Insert software suitability sentences into Results when missing.

    Suitability is examiner-selected and AI may not draft it (template map).
    Location, description, and comparison outcome wording stay from the model.
    """
    phrases = conclusion_phrases or {}
    required: list[str] = []
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            sentence = suitability_sentence(latent, phrases)
            if sentence:
                required.append(sentence)

    out: list[dict[str, Any]] = []
    for section in sections:
        if section.get("heading") != "Results":
            out.append(section)
            continue
        item = dict(section)
        text = str(item.get("text") or "")
        missing = [sentence for sentence in required if sentence not in text]
        if missing:
            prefix = " ".join(missing).strip()
            item["text"] = f"{prefix} {text}".strip() if text else prefix
        out.append(item)
    return out
