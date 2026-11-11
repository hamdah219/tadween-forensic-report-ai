"""Build the Conclusions section from template phrases only (software, not the model)."""

from __future__ import annotations

from typing import Any

from apps.findings.validation import (
    CONCLUSION_INCONCLUSIVE,
    SUITABILITY_OF_NO_VALUE,
    SUITABILITY_OF_VALUE,
)

FULL_DRAFT_HEADINGS = (
    "Items Received",
    "Examination",
    "Results",
    "Conclusions",
    "Limitations",
)


def _phrase_for_latent(
    item_id: str,
    latent: dict[str, Any],
    phrases: dict[str, Any],
) -> str | None:
    """Return the fixed template sentence for one latent of value."""
    suitability = latent.get("suitability")
    latent_id = str(latent.get("latent_id", ""))
    categories = phrases.get("categories") or {}

    if suitability == SUITABILITY_OF_NO_VALUE:
        return None
    if suitability != SUITABILITY_OF_VALUE:
        return None

    category = latent.get("conclusion_category")
    template = categories.get(category)
    if not isinstance(template, str) or not template:
        return None

    reference_id = str(latent.get("reference_id") or "[reference ID]")
    finger = str(latent.get("finger_position") or "[finger position]")
    text = (
        template.replace("[L-ID]", latent_id)
        .replace("[I-ID]", item_id)
        .replace("[finger position]", finger)
        .replace("[reference ID]", reference_id)
    )
    if category == CONCLUSION_INCONCLUSIVE:
        reason = str(latent.get("inconclusive_reason") or "").strip()
        if reason:
            text = f"{text} Reason: {reason}"
    return text


def suitability_sentence(latent: dict[str, Any], phrases: dict[str, Any]) -> str | None:
    """Return the suitability sentence for Results (of value / of no value)."""
    suitability_list = phrases.get("suitability") or []
    latent_id = str(latent.get("latent_id", ""))
    if latent.get("suitability") == SUITABILITY_OF_VALUE:
        template = next(
            (
                sentence
                for sentence in suitability_list
                if "of value for comparison" in sentence and "no value" not in sentence
            ),
            "Latent print [L-ID] is of value for comparison.",
        )
    elif latent.get("suitability") == SUITABILITY_OF_NO_VALUE:
        template = next(
            (sentence for sentence in suitability_list if "no value" in sentence),
            "Latent print [L-ID] is of no value for comparison.",
        )
    else:
        return None
    return template.replace("[L-ID]", latent_id)


def build_conclusions_section(
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> dict[str, Any]:
    """
    Build the Conclusions section from fixed template phrases.

    Only latents of value appear. Any Conclusions text from the model is discarded
    by merge_conclusions().
    """
    lines: list[str] = []
    refs: list[str] = []
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("item_id", ""))
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            sentence = _phrase_for_latent(item_id, latent, conclusion_phrases)
            if sentence:
                lines.append(sentence)
                refs.append(str(latent.get("latent_id", "")))
                if item_id:
                    refs.append(item_id)
    seen: set[str] = set()
    unique_refs: list[str] = []
    for ref in refs:
        if ref and ref not in seen:
            seen.add(ref)
            unique_refs.append(ref)
    return {
        "heading": "Conclusions",
        "text": " ".join(lines).strip(),
        "source_references": unique_refs,
    }


def merge_conclusions(
    model_sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Insert software Conclusions and drop any model Conclusions section.

    Returns sections in FULL_DRAFT_HEADINGS order when present.
    """
    by_heading = {
        section["heading"]: section
        for section in model_sections
        if isinstance(section, dict) and section.get("heading") != "Conclusions"
    }
    by_heading["Conclusions"] = build_conclusions_section(findings, conclusion_phrases)
    ordered: list[dict[str, Any]] = []
    for heading in FULL_DRAFT_HEADINGS:
        if heading in by_heading:
            ordered.append(by_heading[heading])
    for heading, section in by_heading.items():
        if heading not in FULL_DRAFT_HEADINGS:
            ordered.append(section)
    return ordered
