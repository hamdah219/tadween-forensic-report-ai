"""Pseudonymize names, case numbers, and dates before the model sees findings."""

from __future__ import annotations

import copy
import re
from typing import Any

# Evidence and latent IDs stay unchanged (E01, L1, R-01, FP-T-01, FP-SMK-01, …).
# Do not match FP-TEST-… case numbers here; those become [CASE_NO].
_ID_TOKEN_RE = re.compile(
    r"\b(?:[ELR]\d{1,4}|[ELR]-\d{1,4}|FP-T-\d{1,4}|FP-SMK-\d{1,4})\b",
    re.IGNORECASE,
)
_CASE_NO_RE = re.compile(r"\bFP-TEST-\d{4}-\d+\b")
_DATE_RE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|\d{1,2}\s+"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})\b",
    re.IGNORECASE,
)
_PERSON_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
_PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z0-9_]*\]")


def _mask_ids(text: str) -> tuple[str, list[str]]:
    """Temporarily replace evidence/latent IDs so name detection skips them."""
    saved: list[str] = []

    def _keep(match: re.Match[str]) -> str:
        saved.append(match.group(0))
        return f"__ID_{len(saved) - 1}__"

    return _ID_TOKEN_RE.sub(_keep, text), saved


def _unmask_ids(text: str, saved: list[str]) -> str:
    """Put evidence and latent IDs back after other replacements."""
    for index, token in enumerate(saved):
        text = text.replace(f"__ID_{index}__", token)
    return text


def _replace_with_placeholder(
    text: str,
    pattern: re.Pattern[str],
    prefix: str,
    mapping: dict[str, str],
    reverse: dict[str, str],
) -> str:
    """Replace each new match with a stable placeholder."""

    def _sub(match: re.Match[str]) -> str:
        original = match.group(0)
        if original in reverse:
            return reverse[original]
        # Reuse the same placeholder for the same original string.
        for placeholder, value in mapping.items():
            if value == original and placeholder.startswith(f"[{prefix}"):
                reverse[original] = placeholder
                return placeholder
        if prefix == "CASE_NO":
            placeholder = "[CASE_NO]"
        elif prefix == "PERSON":
            n = sum(1 for key in mapping if key.startswith("[PERSON_")) + 1
            placeholder = f"[PERSON_{n}]"
        else:
            n = sum(1 for key in mapping if key.startswith("[DATE_")) + 1
            placeholder = f"[DATE_{n}]"
        mapping[placeholder] = original
        reverse[original] = placeholder
        return placeholder

    return pattern.sub(_sub, text)


def _pseudonymize_string(
    text: str,
    mapping: dict[str, str],
    reverse: dict[str, str],
) -> str:
    """Replace case numbers, dates, and person names in one string."""
    # Case numbers first so they are never mistaken for evidence IDs.
    text = _replace_with_placeholder(text, _CASE_NO_RE, "CASE_NO", mapping, reverse)
    masked, saved_ids = _mask_ids(text)
    masked = _replace_with_placeholder(masked, _DATE_RE, "DATE", mapping, reverse)
    masked = _replace_with_placeholder(masked, _PERSON_RE, "PERSON", mapping, reverse)
    return _unmask_ids(masked, saved_ids)


def _walk(
    value: Any,
    mapping: dict[str, str],
    reverse: dict[str, str],
) -> Any:
    """Pseudonymize every string in a nested findings structure."""
    if isinstance(value, str):
        return _pseudonymize_string(value, mapping, reverse)
    if isinstance(value, list):
        return [_walk(item, mapping, reverse) for item in value]
    if isinstance(value, dict):
        return {key: _walk(item, mapping, reverse) for key, item in value.items()}
    return value


def pseudonymize(findings: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """
    Replace names, case numbers, and dates with placeholders.

    Evidence and latent IDs stay unchanged. The mapping is placeholder → original
    and must stay only in memory (never stored with the draft).
    """
    mapping: dict[str, str] = {}
    reverse: dict[str, str] = {}
    cleaned = _walk(copy.deepcopy(findings), mapping, reverse)
    return cleaned, mapping


def restore(text: str, mapping: dict[str, str]) -> str:
    """Put the real values back into a draft or notes string."""
    restored = text
    # Longer placeholders first so [PERSON_10] is not broken by [PERSON_1].
    for placeholder in sorted(mapping.keys(), key=len, reverse=True):
        restored = restored.replace(placeholder, mapping[placeholder])
    return restored


def find_placeholders(text: str) -> set[str]:
    """Return placeholder tokens like [PERSON_1] found in text."""
    return set(_PLACEHOLDER_RE.findall(text))
