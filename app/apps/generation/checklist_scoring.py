"""Critical-checklist coverage for evaluation (Section D / G)."""

from __future__ import annotations

import re
from typing import Any


def draft_text(sections: list[dict[str, Any]]) -> str:
    """Concatenate section texts for checklist matching."""
    return "\n".join(str(section.get("text") or "") for section in sections)


def _normalize_location(value: str) -> str:
    """Lowercase and strip light punctuation for location near-matches."""
    cleaned = re.sub(r"[^\w\s]", " ", (value or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def location_present(text: str, location: str) -> bool:
    """
    Exact location match, or a small variant (case/punctuation/spacing).

    IDs, suitability, conclusions, and limitations stay exact elsewhere.
    """
    if location in text:
        return True
    needle = _normalize_location(location)
    haystack = _normalize_location(text)
    return bool(needle) and needle in haystack


def checklist_coverage(
    sections: list[dict[str, Any]],
    checklist: dict[str, Any],
) -> tuple[float, list[str], list[str]]:
    """
    Return (coverage share, present items, missing items).

    Suitability entries use L-ID:of_value / L-ID:of_no_value and match
    the corresponding suitability sentence for that latent.
    """
    text = draft_text(sections)
    text_lower = text.lower()
    present: list[str] = []
    missing: list[str] = []

    def _check(label: str, ok: bool) -> None:
        if ok:
            present.append(label)
        else:
            missing.append(label)

    for item_id in checklist.get("item_ids") or []:
        _check(f"item:{item_id}", str(item_id) in text)
    for latent_id in checklist.get("latent_ids") or []:
        _check(f"latent:{latent_id}", str(latent_id) in text)
    for location in checklist.get("locations") or []:
        _check(f"location:{location}", location_present(text, str(location)))
    for suit in checklist.get("suitabilities") or []:
        if ":" not in str(suit):
            _check(f"suitability:{suit}", str(suit).lower() in text_lower)
            continue
        lid, kind = str(suit).split(":", 1)
        if kind == "of_value":
            needle = f"latent print {lid.lower()} is of value for comparison"
        else:
            needle = f"latent print {lid.lower()} is of no value for comparison"
        _check(f"suitability:{suit}", needle in text_lower)
    for conclusion in checklist.get("conclusions") or []:
        _check(f"conclusion:{conclusion[:48]}", str(conclusion) in text)
    for limitation in checklist.get("limitations") or []:
        _check(f"limitation:{limitation[:48]}", str(limitation) in text)

    total = len(present) + len(missing)
    share = (len(present) / total) if total else 1.0
    return share, present, missing
