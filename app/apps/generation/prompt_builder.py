"""Build system and user prompts from Git prompt files and findings."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

DATA_BLOCK_START = "--- BEGIN DATA BLOCK ---"
DATA_BLOCK_END = "--- END DATA BLOCK ---"


@dataclass(frozen=True)
class BuiltPrompt:
    """System prompt, user prompt, schema, and version for one job."""

    system: str
    user: str
    schema: dict[str, Any]
    prompt_version: str


def prompts_root() -> Path:
    """Return the directory that holds prompts/<report_type>/vN/."""
    configured = getattr(settings, "PROMPTS_DIR", None)
    if configured:
        return Path(configured)
    return Path(settings.BASE_DIR).parent / "prompts"


def load_prompt_files(report_type: str, version: str = "v1") -> tuple[str, str, dict[str, Any]]:
    """Load system.txt, user_template.txt, and schema.json for one prompt version."""
    folder = prompts_root() / report_type / version
    system = (folder / "system.txt").read_text(encoding="utf-8")
    user_template = (folder / "user_template.txt").read_text(encoding="utf-8")
    schema = json.loads((folder / "schema.json").read_text(encoding="utf-8"))
    return system, user_template, schema


def format_findings_data(findings: dict[str, Any]) -> str:
    """Serialize findings for the data block (JSON, readable)."""
    return json.dumps(findings, ensure_ascii=False, indent=2, sort_keys=True)


def build_prompt(
    *,
    findings: dict[str, Any],
    section_list: list[str],
    report_type: str = "fingerprint",
    prompt_version: str = "fingerprint/v1",
) -> BuiltPrompt:
    """
    Build system and user prompts.

    Findings and examiner_notes appear only inside the marked data block.
    """
    version_dir = prompt_version.split("/")[-1] if "/" in prompt_version else "v1"
    type_name = prompt_version.split("/")[0] if "/" in prompt_version else report_type
    system, user_template, schema = load_prompt_files(type_name, version_dir)

    findings_data = format_findings_data(findings)
    section_text = "\n".join(f"- {heading}" for heading in section_list)
    user = (
        user_template.replace("{{section_list}}", section_text)
        .replace("{{schema_json}}", json.dumps(schema, ensure_ascii=False, indent=2))
        .replace("{{findings_data}}", findings_data)
    )
    if DATA_BLOCK_START not in user or DATA_BLOCK_END not in user:
        raise ValueError("user prompt must contain a marked data block")

    start = user.index(DATA_BLOCK_START)
    end = user.index(DATA_BLOCK_END) + len(DATA_BLOCK_END)
    data_region = user[start:end]
    # Safety: structured findings text must not appear outside the data block.
    outside = user[:start] + user[end:]
    notes = findings.get("examiner_notes", "")
    if isinstance(notes, str) and notes and notes in outside:
        raise ValueError("examiner_notes leaked outside the data block")
    if findings_data not in data_region:
        raise ValueError("findings data missing from the data block")

    logger.info("Built prompt version %s", prompt_version)
    return BuiltPrompt(
        system=system.strip(),
        user=user.strip(),
        schema=schema,
        prompt_version=prompt_version,
    )
