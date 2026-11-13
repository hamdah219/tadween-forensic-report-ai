"""System fields kept out of the model and inserted by software."""

from __future__ import annotations

import copy
from typing import Any

SYSTEM_FIELD_KEYS = (
    "examiner_name",
    "verifier_name",
    "examination_date",
)


def findings_for_model(findings: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of findings without examiner, verifier, or examination date."""
    data = copy.deepcopy(findings)
    for key in SYSTEM_FIELD_KEYS:
        data.pop(key, None)
    return data


def examination_system_sentence(findings: dict[str, Any]) -> str:
    """
    Fixed Examination sentence for system fields.

    Format: Examined by <examiner> on <date>; verified by <verifier>.
    """
    examiner = str(findings.get("examiner_name") or "").strip()
    verifier = str(findings.get("verifier_name") or "").strip()
    date = str(findings.get("examination_date") or "").strip()
    if not examiner or not date or not verifier:
        return ""
    return f"Examined by {examiner} on {date}; verified by {verifier}."


def insert_examination_system_sentence(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
) -> list[dict[str, Any]]:
    """Prepend the fixed system sentence to the Examination section."""
    sentence = examination_system_sentence(findings)
    if not sentence:
        return sections
    updated: list[dict[str, Any]] = []
    for section in sections:
        if section.get("heading") != "Examination":
            updated.append(section)
            continue
        item = dict(section)
        text = str(item.get("text") or "").strip()
        if sentence in text:
            item["text"] = text
        elif text:
            item["text"] = f"{sentence} {text}"
        else:
            item["text"] = sentence
        updated.append(item)
    return updated
