"""Ensure stated limitations appear in the Limitations section (software)."""

from __future__ import annotations

from typing import Any


def ensure_limitations_section(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Append any missing standard or case-specific limitation text.

    The model may rephrase; software keeps every stated limitation present for V8.
    """
    updated: list[dict[str, Any]] = []
    for section in sections:
        if section.get("heading") != "Limitations":
            updated.append(section)
            continue
        text = str(section.get("text") or "")
        additions: list[str] = []
        for standard in conclusion_phrases.get("standard_limitations") or []:
            standard_text = str(standard).strip()
            if not standard_text:
                continue
            if standard_text in text:
                continue
            # Prefer the full standard sentence when the draft omitted it.
            fragment = standard_text.split(".")[0]
            if fragment and fragment in text:
                continue
            additions.append(standard_text)
        case_specific = str(findings.get("case_specific_limitations") or "").strip()
        if case_specific and case_specific not in text:
            additions.append(case_specific)
        if additions:
            text = (text + " " + " ".join(additions)).strip()
        item = dict(section)
        item["text"] = text
        updated.append(item)
    return updated
