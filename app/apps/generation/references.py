"""Sanitize model source_references to IDs present in the findings."""

from __future__ import annotations

from typing import Any


def known_finding_ids(findings: dict[str, Any]) -> set[str]:
    """Return evidence, latent, and reference IDs from the findings."""
    ids: set[str] = set()
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        if item.get("item_id"):
            ids.add(str(item["item_id"]))
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            if latent.get("latent_id"):
                ids.add(str(latent["latent_id"]))
            if latent.get("reference_id"):
                ids.add(str(latent["reference_id"]))
    return ids


def sanitize_source_references(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Keep only source_references that exist in the findings.

    Models often cite examiner_notes; those are not evidence IDs (V3).
    """
    known = known_finding_ids(findings)
    updated: list[dict[str, Any]] = []
    for section in sections:
        item = dict(section)
        refs = item.get("source_references")
        if isinstance(refs, list):
            item["source_references"] = [str(ref) for ref in refs if str(ref) in known]
        updated.append(item)
    return updated
