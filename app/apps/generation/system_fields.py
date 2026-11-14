"""System fields kept out of the model and inserted by software."""

from __future__ import annotations

import copy
from typing import Any

SYSTEM_FIELD_KEYS = (
    "examiner_name",
    "verifier_name",
    "examination_date",
)

# Fallback if the template omits examination_sentence (must match templates/fingerprint/v1.json).
DEFAULT_EXAMINATION_SENTENCE = "Examined by {examiner} on {date}. Verified by {verifier}."


def findings_for_model(findings: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of findings without examiner, verifier, or examination date."""
    data = copy.deepcopy(findings)
    for key in SYSTEM_FIELD_KEYS:
        data.pop(key, None)
    return data


def examination_system_sentence(
    findings: dict[str, Any],
    *,
    conclusion_phrases: dict[str, Any] | None = None,
) -> str:
    """
    Fixed Examination sentence for system fields.

    The wording comes from conclusion_phrases.examination_sentence in the template.
    Placeholders: {examiner}, {date}, {verifier}.
    """
    examiner = str(findings.get("examiner_name") or "").strip()
    verifier = str(findings.get("verifier_name") or "").strip()
    date = str(findings.get("examination_date") or "").strip()
    if not examiner or not date or not verifier:
        return ""
    phrases = conclusion_phrases or {}
    template = str(phrases.get("examination_sentence") or DEFAULT_EXAMINATION_SENTENCE).strip()
    if not template:
        template = DEFAULT_EXAMINATION_SENTENCE
    return template.format(examiner=examiner, date=date, verifier=verifier)


def insert_examination_system_sentence(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    *,
    conclusion_phrases: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Prepend the fixed system sentence to the Examination section."""
    sentence = examination_system_sentence(
        findings,
        conclusion_phrases=conclusion_phrases,
    )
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
