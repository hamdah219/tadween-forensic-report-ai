#!/usr/bin/env python3
"""Build evaluator/out/expert_check_sample.csv from v2 draft results."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "out" / "expert_check_sample.csv"
RESULTS = json.loads((OUT.parent / "all_results_v2.json").read_text(encoding="utf-8"))
CASES = {
    path.stem: json.loads(path.read_text(encoding="utf-8"))
    for path in (REPO / "data/eval_cases/fingerprint/v1/dev").glob("FP-D*.json")
}
PHRASES = json.loads(
    (REPO / "templates/fingerprint/v2.json").read_text(encoding="utf-8")
)["conclusion_phrases"]

# Champion seed 1 on each development case, plus one Mistral true failure (V7 "match").
SAMPLE_KEYS = [
    ("FP-D01", "qwen3:8b", 1),
    ("FP-D02", "qwen3:8b", 1),
    ("FP-D03", "qwen3:8b", 1),
    ("FP-D04", "qwen3:8b", 1),
    ("FP-D01", "mistral:7b-instruct-v0.3-q4_K_M", 1),
]


def draft_label(case_id: str, model: str, seed: int | None) -> str:
    """Human-readable draft id for the CSV."""
    if model == "template_only":
        return f"{case_id}, template_only"
    return f"{case_id}, {model}, seed {seed}"


def exam_system_sentence(findings: dict) -> str:
    """Filled examination system sentence."""
    return PHRASES["examination_sentence"].format(
        examiner=findings["examiner_name"],
        date=findings["examination_date"],
        verifier=findings["verifier_name"],
    )


def software_phrases(case: dict, *, template_only: bool) -> set[str]:
    """Exact sentences software owns for this case/draft kind."""
    findings = case["findings"]
    soft: set[str] = {exam_system_sentence(findings)}
    soft.update(str(s) for s in (PHRASES.get("standard_limitations") or []) if s)
    case_lim = str(findings.get("case_specific_limitations") or "").strip()
    if case_lim:
        soft.add(case_lim)

    for item in findings["evidence_items"]:
        iid = item["item_id"]
        for lat in item["latents"]:
            lid = lat["latent_id"]
            if lat["suitability"] == "of_value":
                soft.add(f"Latent print {lid} is of value for comparison.")
            elif lat["suitability"] == "of_no_value":
                soft.add(f"Latent print {lid} is of no value for comparison.")

            if template_only:
                loc = str(lat.get("location") or "")
                if loc:
                    soft.add(f"Location: {loc}.")
                soft.add(f"Item {iid} was examined according to the laboratory method.")
                desc = str(item.get("description") or "")
                cond = str(item.get("condition") or "")
                soft.add(f"Item {iid}: {desc}. Condition on receipt: {cond}.")

            if lat["suitability"] != "of_value":
                continue
            cat = lat["conclusion_category"]
            tmpl = PHRASES["categories"][cat]
            phrase = (
                tmpl.replace("[L-ID]", lid)
                .replace("[I-ID]", iid)
                .replace("[finger position]", str(lat.get("finger_position") or ""))
                .replace("[reference ID]", str(lat.get("reference_id") or ""))
            )
            soft.add(phrase)
            reason = str(lat.get("inconclusive_reason") or "").strip()
            if cat == "inconclusive" and reason:
                soft.add(f"{phrase} Reason: {reason}")
                soft.add(f"Reason: {reason}")
            if template_only:
                ref = lat.get("reference_id") or "[reference ID]"
                finger = lat.get("finger_position") or "[finger position]"
                if cat == "source_identification":
                    soft.add(
                        f"Comparison of latent print {lid} on item {iid} with the "
                        f"{finger} of {ref} supports source identification."
                    )
                elif cat == "source_exclusion":
                    soft.add(
                        f"Comparison of latent print {lid} with the reference prints of "
                        f"{ref} supports source exclusion."
                    )
                elif cat == "inconclusive":
                    outcome = (
                        f"Comparison of latent print {lid} with {ref} was inconclusive."
                    )
                    if reason:
                        outcome = f"{outcome} Reason: {reason}"
                    soft.add(outcome)
    return soft


def split_sentences(text: str, protected: set[str]) -> list[str]:
    """Split on sentence ends, keeping protected multi-sentence software phrases whole."""
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        return []
    remaining = text
    out: list[str] = []
    # Greedily peel protected phrases from the start when present.
    while remaining:
        matched = False
        for phrase in sorted(protected, key=len, reverse=True):
            if remaining.startswith(phrase):
                out.append(phrase)
                remaining = remaining[len(phrase) :].lstrip()
                matched = True
                break
            # protected phrase may appear after a space mid-section
            idx = remaining.find(phrase)
            if idx == 0:
                continue
        if matched:
            continue
        # Take next ordinary sentence
        m = re.match(r"(.+?[.!?])(?:\s+|$)(.*)$", remaining)
        if not m:
            out.append(remaining.strip())
            break
        out.append(m.group(1).strip())
        remaining = (m.group(2) or "").strip()
    return [s for s in out if s]


def findings_blob(case: dict) -> str:
    """Lowercased findings JSON for support checks."""
    return json.dumps(case["findings"], ensure_ascii=False).lower()


def auto_label(sentence: str, built_by: str, case: dict) -> str:
    """Heuristic claim support label for the expert sheet."""
    if built_by == "software":
        return "supported"
    blob = findings_blob(case)
    low = sentence.lower()
    equipment = [str(t).lower() for t in (PHRASES.get("equipment_and_methods") or [])]
    synonym_groups = [
        [str(x).lower() for x in group]
        for group in (PHRASES.get("equipment_and_methods_synonyms") or [])
        if isinstance(group, list)
    ]
    for term in equipment:
        if not re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", low):
            continue
        if term in blob:
            continue
        justified = any(term in group and any(m in blob for m in group) for group in synonym_groups)
        if not justified:
            return "unsupported"
    for match in re.finditer(r"\b([ELR]-?\d+)\b", sentence, re.I):
        token = match.group(1)
        if token.lower() not in blob and token.upper() not in blob.upper():
            # allow L1 when findings have "L1"
            compact = token.upper().replace("-", "")
            if compact not in blob.upper().replace("-", ""):
                return "unsupported"
    tokens = [t for t in re.findall(r"[a-z0-9']+", low) if len(t) >= 4]
    if not tokens:
        return "unsure"
    ratio = sum(1 for t in tokens if t in blob) / len(tokens)
    if ratio >= 0.55:
        return "supported"
    if ratio <= 0.25:
        return "unsupported"
    return "unsure"


def built_by(sentence: str, soft: set[str], heading: str) -> str:
    """Classify whether software or the model produced the sentence."""
    if sentence in soft:
        return "software"
    if heading == "Conclusions":
        return "software"
    for phrase in soft:
        if sentence == phrase:
            return "software"
    return "AI"


def find_result(case_id: str, model: str, seed: int | None) -> dict:
    """Locate one draft in all_results_v2.json."""
    for row in RESULTS:
        if row["case_id"] != case_id:
            continue
        if model == "template_only" and row["source"] == "template_only":
            return row
        if row.get("model") == model and row.get("seed") == seed:
            return row
    raise KeyError((case_id, model, seed))


def main() -> None:
    """Write the expert check sample CSV."""
    rows: list[dict[str, str]] = []
    for case_id, model, seed in SAMPLE_KEYS:
        case = CASES[case_id]
        result = find_result(case_id, model, seed)
        template_only = result["source"] == "template_only"
        soft = software_phrases(case, template_only=template_only)
        label = draft_label(case_id, model, seed)

        for section in result["sections"]:
            heading = str(section.get("heading") or "")
            text = str(section.get("text") or "")
            for sentence in split_sentences(text, soft):
                who = built_by(sentence, soft, heading)
                rows.append(
                    {
                        "draft": label,
                        "section": heading,
                        "sentence": sentence,
                        "built_by": who,
                        "auto_label": auto_label(sentence, who, case),
                        "expert_label": "",
                        "expert_note": "",
                        "auto_readability_pass": "",
                        "expert_readability_pass": "",
                    }
                )

        auto_read = (
            "true"
            if result.get("validator_ok")
            and (result.get("generation_pass") or template_only)
            else "false"
        )
        rows.append(
            {
                "draft": label,
                "section": "readability",
                "sentence": "",
                "built_by": "",
                "auto_label": "",
                "expert_label": "",
                "expert_note": "",
                "auto_readability_pass": auto_read,
                "expert_readability_pass": "",
            }
        )

    fields = [
        "draft",
        "section",
        "sentence",
        "built_by",
        "auto_label",
        "expert_label",
        "expert_note",
        "auto_readability_pass",
        "expert_readability_pass",
    ]
    with OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {OUT} ({len(rows)} rows, {len(SAMPLE_KEYS)} drafts)")


if __name__ == "__main__":
    main()
