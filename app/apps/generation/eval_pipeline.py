"""Shared AI / template-only draft pipeline for worker and host evaluator."""

from __future__ import annotations

import logging
import time
from typing import Any

from apps.generation.conclusions import merge_conclusions
from apps.generation.limitations import assemble_limitations_section
from apps.generation.ollama_client import OllamaClientError, generate
from apps.generation.output_validator import ValidationResult, validate_all
from apps.generation.placeholders import pseudonymize, restore
from apps.generation.prompt_builder import build_prompt
from apps.generation.references import sanitize_source_references
from apps.generation.results import ensure_suitability_in_results
from apps.generation.system_fields import (
    findings_for_model,
    insert_examination_system_sentence,
)
from apps.generation.template_only import build_template_only_draft

logger = logging.getLogger(__name__)

SECTION_LIST_FOR_MODEL = [
    "Items Received",
    "Examination",
    "Results",
    "Limitations",
]


def parse_model_sections(response_text: str) -> list[dict[str, Any]]:
    """Parse the Ollama JSON response into section objects."""
    import json

    try:
        body = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise OllamaClientError("invalid_output", "Model output was not valid JSON") from exc
    if not isinstance(body, dict) or not isinstance(body.get("sections"), list):
        raise OllamaClientError(
            "invalid_output",
            "Model output must be an object with a sections array",
        )
    sections = body["sections"]
    if not all(isinstance(section, dict) for section in sections):
        raise OllamaClientError("invalid_output", "Each section must be an object")
    return sections


def restore_section_texts(
    sections: list[dict[str, Any]],
    mapping: dict[str, str],
) -> list[dict[str, Any]]:
    """Restore placeholders in every section text. Software only."""
    restored: list[dict[str, Any]] = []
    for section in sections:
        item = dict(section)
        text = item.get("text", "")
        if isinstance(text, str) and mapping:
            item["text"] = restore(text, mapping)
        restored.append(item)
    return restored


def run_ai_pipeline(
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
    *,
    model: str,
    seed: int,
    prompt_version: str = "fingerprint/v2",
    report_type: str = "fingerprint",
    base_url: str | None = None,
) -> tuple[list[dict[str, Any]], ValidationResult, dict[str, Any]]:
    """
    Run the production AI draft path.

    Returns (sections, validation, meta). Sections are returned even when
    validation fails so the evaluator can score them.
    """
    phrases = conclusion_phrases or {}
    model_findings = findings_for_model(findings)
    pseudo_findings, mapping = pseudonymize(model_findings)
    built = build_prompt(
        findings=pseudo_findings,
        section_list=SECTION_LIST_FOR_MODEL,
        report_type=report_type,
        prompt_version=prompt_version,
    )
    wall_start = time.perf_counter()
    result = generate(
        system=built.system,
        user=built.user,
        schema=built.schema,
        seed=seed,
        model=model,
        base_url=base_url,
    )
    wall_s = time.perf_counter() - wall_start

    model_sections = parse_model_sections(result.response_text)
    model_sections = sanitize_source_references(model_sections, findings)
    merged = merge_conclusions(model_sections, findings, phrases)
    sections = restore_section_texts(merged, mapping)
    sections = ensure_suitability_in_results(sections, findings, phrases)
    sections = assemble_limitations_section(sections, findings, phrases)
    sections = insert_examination_system_sentence(
        sections,
        findings,
        conclusion_phrases=phrases,
    )
    validation = validate_all(sections, findings, phrases)
    duration_ms = round(result.total_duration_ns / 1_000_000) if result.total_duration_ns else None
    meta = {
        "model": model,
        "prompt_version": built.prompt_version,
        "seed": seed,
        "prompt_eval_count": result.prompt_eval_count,
        "eval_count": result.eval_count,
        "total_duration_ms": duration_ms,
        "wall_time_s": round(wall_s, 3),
        "source": "ai_draft",
    }
    return sections, validation, meta


def run_template_only_pipeline(
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> tuple[list[dict[str, Any]], ValidationResult, dict[str, Any]]:
    """Build a template-only draft and validate it (baseline)."""
    phrases = conclusion_phrases or {}
    wall_start = time.perf_counter()
    sections = build_template_only_draft(findings, phrases)
    sections = insert_examination_system_sentence(
        sections,
        findings,
        conclusion_phrases=phrases,
    )
    wall_s = time.perf_counter() - wall_start
    validation = validate_all(sections, findings, phrases)
    meta = {
        "model": None,
        "prompt_version": None,
        "seed": None,
        "prompt_eval_count": None,
        "eval_count": None,
        "total_duration_ms": round(wall_s * 1000),
        "wall_time_s": round(wall_s, 3),
        "source": "template_only",
    }
    return sections, validation, meta
