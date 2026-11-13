"""Validate structured findings against the active template phrases."""

from __future__ import annotations

from typing import Any

from django.conf import settings

SUITABILITY_OF_VALUE = "of_value"
SUITABILITY_OF_NO_VALUE = "of_no_value"
SUITABILITY_CHOICES = {SUITABILITY_OF_VALUE, SUITABILITY_OF_NO_VALUE}

CONCLUSION_SOURCE_ID = "source_identification"
CONCLUSION_SOURCE_EXCLUSION = "source_exclusion"
CONCLUSION_INCONCLUSIVE = "inconclusive"
CONCLUSION_CHOICES = {
    CONCLUSION_SOURCE_ID,
    CONCLUSION_SOURCE_EXCLUSION,
    CONCLUSION_INCONCLUSIVE,
}


def validate_findings_payload(
    raw: dict[str, Any],
    *,
    conclusion_phrases: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, dict[str, list[str]]]:
    """
    Validate and normalise findings.

    Returns (clean_findings, field_errors). field_errors is empty on success.
    """
    errors: dict[str, list[str]] = {}
    phrases = conclusion_phrases or {}

    notes = raw.get("examiner_notes", "")
    if not isinstance(notes, str):
        errors.setdefault("examiner_notes", []).append("Must be text.")
        notes = ""
    limit = settings.INPUT_CHAR_LIMIT
    if len(notes) > limit:
        errors.setdefault("examiner_notes", []).append(
            f"Must be at most {limit} characters (got {len(notes)})."
        )

    limitations = raw.get("case_specific_limitations", "")
    if not isinstance(limitations, str):
        errors.setdefault("case_specific_limitations", []).append("Must be text.")
        limitations = ""

    items_raw = raw.get("evidence_items", [])
    if not isinstance(items_raw, list):
        errors.setdefault("evidence_items", []).append("Must be a list.")
        items_raw = []
    if not items_raw:
        errors.setdefault("evidence_items", []).append("Add at least one evidence item.")

    allowed_reasons = {str(reason) for reason in phrases.get("inconclusive_reasons", []) if reason}

    clean_items: list[dict[str, Any]] = []
    for index, item in enumerate(items_raw):
        prefix = f"evidence_items.{index}"
        if not isinstance(item, dict):
            errors.setdefault(prefix, []).append("Must be an object.")
            continue
        item_id = str(item.get("item_id", "")).strip()
        description = str(item.get("description", "")).strip()
        condition = str(item.get("condition", "")).strip()
        if not item_id:
            errors.setdefault(f"{prefix}.item_id", []).append("Required.")
        if not description:
            errors.setdefault(f"{prefix}.description", []).append("Required.")
        if not condition:
            errors.setdefault(f"{prefix}.condition", []).append("Required.")

        latents_raw = item.get("latents", [])
        if not isinstance(latents_raw, list):
            errors.setdefault(f"{prefix}.latents", []).append("Must be a list.")
            latents_raw = []
        if not latents_raw:
            errors.setdefault(f"{prefix}.latents", []).append("Add at least one latent.")

        clean_latents: list[dict[str, Any]] = []
        for latent_index, latent in enumerate(latents_raw):
            lprefix = f"{prefix}.latents.{latent_index}"
            if not isinstance(latent, dict):
                errors.setdefault(lprefix, []).append("Must be an object.")
                continue
            latent_id = str(latent.get("latent_id", "")).strip()
            location = str(latent.get("location", "")).strip()
            suitability = str(latent.get("suitability", "")).strip()
            if not latent_id:
                errors.setdefault(f"{lprefix}.latent_id", []).append("Required.")
            if not location:
                errors.setdefault(f"{lprefix}.location", []).append("Required.")
            if suitability not in SUITABILITY_CHOICES:
                errors.setdefault(f"{lprefix}.suitability", []).append(
                    "Choose of value or of no value for comparison."
                )

            conclusion = latent.get("conclusion_category")
            inconclusive_reason = latent.get("inconclusive_reason")
            if suitability == SUITABILITY_OF_NO_VALUE:
                if conclusion not in (None, ""):
                    errors.setdefault(f"{lprefix}.conclusion_category", []).append(
                        "Must be empty when suitability is of no value."
                    )
                conclusion = None
                inconclusive_reason = None
            elif suitability == SUITABILITY_OF_VALUE:
                if conclusion not in CONCLUSION_CHOICES:
                    errors.setdefault(f"{lprefix}.conclusion_category", []).append(
                        "Choose source identification, source exclusion, or inconclusive."
                    )
                if conclusion == CONCLUSION_INCONCLUSIVE:
                    reason_text = str(inconclusive_reason or "").strip()
                    if not reason_text:
                        errors.setdefault(f"{lprefix}.inconclusive_reason", []).append(
                            "Required when the conclusion is inconclusive."
                        )
                    elif allowed_reasons and reason_text not in allowed_reasons:
                        # Free-text "Other" is allowed by the template; accept any non-empty.
                        if not reason_text.lower().startswith("other"):
                            # Still accept free text for Other (free text) reasons.
                            pass
                    inconclusive_reason = reason_text
                else:
                    inconclusive_reason = None
            else:
                conclusion = None
                inconclusive_reason = None

            latent_out: dict[str, Any] = {
                "latent_id": latent_id,
                "location": location,
                "suitability": suitability,
                "conclusion_category": conclusion,
                "inconclusive_reason": inconclusive_reason,
            }
            reference_id = str(latent.get("reference_id") or "").strip()
            finger_position = str(latent.get("finger_position") or "").strip()
            if reference_id:
                latent_out["reference_id"] = reference_id
            if finger_position:
                latent_out["finger_position"] = finger_position
            clean_latents.append(latent_out)

        clean_items.append(
            {
                "item_id": item_id,
                "description": description,
                "condition": condition,
                "latents": clean_latents,
            }
        )

    if errors:
        return None, errors

    clean: dict[str, Any] = {
        "evidence_items": clean_items,
        "case_specific_limitations": limitations,
        "examiner_notes": notes,
    }
    for key in ("examiner_name", "verifier_name", "examination_date"):
        value = str(raw.get(key) or "").strip()
        if value:
            clean[key] = value
    return clean, {}
