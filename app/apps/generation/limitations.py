"""Assemble the Limitations section in software (template + case-specific once)."""

from __future__ import annotations

from typing import Any


def assemble_limitations_section(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Replace Limitations with template standards plus the case-specific text once.

    The model may rephrase case-specific limitations; software discards that text
    and uses the examiner's exact statement once, without interpretation.
    """
    parts: list[str] = []
    for standard in conclusion_phrases.get("standard_limitations") or []:
        standard_text = str(standard).strip()
        if standard_text:
            parts.append(standard_text)
    case_specific = str(findings.get("case_specific_limitations") or "").strip()
    if case_specific:
        parts.append(case_specific)
    assembled = " ".join(parts).strip()

    updated: list[dict[str, Any]] = []
    found = False
    for section in sections:
        if section.get("heading") != "Limitations":
            updated.append(section)
            continue
        found = True
        item = dict(section)
        item["text"] = assembled
        item["source_references"] = []
        updated.append(item)
    if not found:
        updated.append(
            {
                "heading": "Limitations",
                "text": assembled,
                "source_references": [],
            }
        )
    return updated


# Backwards-compatible name used by earlier pipeline code and tests.
ensure_limitations_section = assemble_limitations_section
