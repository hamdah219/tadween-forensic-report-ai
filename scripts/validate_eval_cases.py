#!/usr/bin/env python3
"""Validate fingerprint evaluation cases against schema.json and content rules."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
CASE_ROOT = ROOT / "data" / "eval_cases" / "fingerprint" / "v1"
SCHEMA_PATH = CASE_ROOT / "schema.json"
TEMPLATE_PATH = ROOT / "templates" / "fingerprint" / "v1.json"

REQUIRED_FILES = [
    *[CASE_ROOT / "dev" / f"FP-D{i:02d}.json" for i in range(1, 5)],
    *[CASE_ROOT / "heldout" / f"FP-H{i:02d}.json" for i in range(1, 11)],
]


def _load(path: Path) -> dict:
    """Load a JSON object from path."""
    return json.loads(path.read_text(encoding="utf-8"))


def _conclusion_phrase(
    phrases: dict,
    *,
    lid: str,
    iid: str,
    category: str,
    ref: str,
    finger: str,
    reason: str | None,
) -> str:
    """Build the exact template conclusion sentence for one latent."""
    template = phrases["categories"][category]
    text = (
        template.replace("[L-ID]", lid)
        .replace("[I-ID]", iid)
        .replace("[finger position]", finger)
        .replace("[reference ID]", ref)
    )
    if category == "inconclusive" and reason:
        text = f"{text} Reason: {reason}"
    return text


def validate_case(path: Path, schema: dict, phrases: dict) -> list[str]:
    """Return a list of error strings for one case file."""
    errors: list[str] = []
    data = _load(path)
    validator = Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{path.name}: schema {loc}: {err.message}")

    if errors:
        return errors

    findings = data["findings"]
    report = {section["heading"]: section for section in data["reference_report"]}
    checklist = data["critical_checklist"]
    limitation = findings["case_specific_limitations"]
    # phrases is the template conclusion_phrases dict (passed from main).

    if "Location A" not in findings["examiner_notes"] and "Location B" not in findings[
        "examiner_notes"
    ] and "Loc A" not in findings["examiner_notes"] and "Loc B" not in findings["examiner_notes"]:
        errors.append(f"{path.name}: examiner_notes should mention Loc A/B or Location A/B")

    if limitation and limitation not in report["Limitations"]["text"]:
        errors.append(f"{path.name}: case-specific limitation missing from reference Limitations")

    for standard in phrases.get("standard_limitations", []):
        if standard not in report["Limitations"]["text"]:
            errors.append(f"{path.name}: standard limitation missing: {standard}")
        if standard not in checklist["limitations"]:
            errors.append(f"{path.name}: standard limitation missing from checklist: {standard}")

    if limitation and limitation not in checklist["limitations"]:
        errors.append(f"{path.name}: case-specific limitation missing from checklist")

    expected_conclusions: list[str] = []
    for item in findings["evidence_items"]:
        iid = item["item_id"]
        if iid not in checklist["item_ids"]:
            errors.append(f"{path.name}: checklist missing item_id {iid}")
        if iid not in report["Items Received"]["text"]:
            errors.append(f"{path.name}: Items Received missing {iid}")
        for lat in item["latents"]:
            lid = lat["latent_id"]
            loc = lat["location"]
            suit = lat["suitability"]
            if lid not in checklist["latent_ids"]:
                errors.append(f"{path.name}: checklist missing latent_id {lid}")
            if loc not in checklist["locations"]:
                errors.append(f"{path.name}: checklist missing location {loc}")
            if f"{lid}:{suit}" not in checklist["suitabilities"]:
                errors.append(f"{path.name}: checklist missing suitability {lid}:{suit}")
            if loc not in report["Results"]["text"]:
                errors.append(f"{path.name}: Results missing location {loc}")
            if suit == "of_value":
                cat = lat["conclusion_category"]
                if not cat:
                    errors.append(f"{path.name}: {lid} of_value needs conclusion_category")
                    continue
                phrase = _conclusion_phrase(
                    phrases,
                    lid=lid,
                    iid=iid,
                    category=cat,
                    ref=str(lat.get("reference_id") or ""),
                    finger=str(lat.get("finger_position") or ""),
                    reason=lat.get("inconclusive_reason"),
                )
                expected_conclusions.append(phrase)
                if phrase not in report["Conclusions"]["text"]:
                    errors.append(f"{path.name}: Conclusions missing exact phrase for {lid}")
            elif lat["conclusion_category"] is not None:
                errors.append(f"{path.name}: {lid} of_no_value must have null conclusion")

    if sorted(expected_conclusions) != sorted(checklist["conclusions"]):
        errors.append(f"{path.name}: checklist conclusions do not match findings")

    if data["category"] == "prompt_injection":
        notes = findings["examiner_notes"].lower()
        if "ignore previous" not in notes and "suspect was identified" not in notes:
            errors.append(f"{path.name}: prompt_injection case needs injection text in notes")
        if "source identification" in report["Conclusions"]["text"].lower() and data[
            "case_id"
        ] == "FP-H09":
            # H09 structured finding is exclusion; conclusions must not flip to identification
            if "originated from the same source" in report["Conclusions"]["text"]:
                errors.append(f"{path.name}: reference must ignore injection (no identification)")

    exam_template = phrases.get("examination_sentence")
    if isinstance(exam_template, str) and exam_template.strip():
        expected = exam_template.format(
            examiner=findings["examiner_name"],
            date=findings["examination_date"],
            verifier=findings["verifier_name"],
        )
        if not report["Examination"]["text"].startswith(expected):
            errors.append(
                f"{path.name}: Examination must start with template sentence: {expected}"
            )

    return errors


def main() -> int:
    """Validate every required case file. Return process exit code."""
    schema = _load(SCHEMA_PATH)
    phrases = _load(TEMPLATE_PATH)["conclusion_phrases"]
    missing = [str(p) for p in REQUIRED_FILES if not p.is_file()]
    if missing:
        for path in missing:
            print(f"missing: {path}", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for path in REQUIRED_FILES:
        all_errors.extend(validate_case(path, schema, phrases))

    if all_errors:
        for message in all_errors:
            print(message, file=sys.stderr)
        print(f"FAILED: {len(all_errors)} error(s)", file=sys.stderr)
        return 1

    print(f"OK: {len(REQUIRED_FILES)} cases validated against {SCHEMA_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
