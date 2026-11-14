#!/usr/bin/env python3
"""
Host evaluator: development-case model comparison (Sections D and G).

Reuses production pipeline modules from app/. Records dataset tag dataset-v1.1.
Does not run held-out cases.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = REPO_ROOT / "app"
OUT_DIR = Path(__file__).resolve().parent / "out"
CASE_ROOT = REPO_ROOT / "data" / "eval_cases" / "fingerprint" / "v1"
TEMPLATE_PATH = REPO_ROOT / "templates" / "fingerprint" / "v2.json"
DATASET_TAG = "dataset-v1.2"
PROMPT_VERSION = "fingerprint/v2"
VALIDATORS_TAG = "validators_v2"
MLFLOW_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT_NAME = "tadween-dev-comparison"
SEEDS = (1, 2, 3)
MODELS = (
    {"tag": "mistral:7b-instruct-v0.3-q4_K_M", "id": "6577803aa9a0"},
    {"tag": "qwen3:8b", "id": "500a1f067a9f"},
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("evaluator")


def _bootstrap_django() -> None:
    """Configure Django so app pipeline imports work on the host."""
    sys.path.insert(0, str(APP_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tadween.settings.eval_cli")
    os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    os.environ.setdefault("PROMPTS_DIR", str(REPO_ROOT / "prompts"))
    os.environ.setdefault("REPORT_TEMPLATES_DIR", str(REPO_ROOT / "templates"))
    import django

    django.setup()


def git_commit() -> str:
    """Return the short HEAD commit SHA."""
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=REPO_ROOT,
                text=True,
            ).strip()
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def load_dev_cases() -> list[dict[str, Any]]:
    """Load FP-D01 … FP-D04."""
    cases = []
    for path in sorted((CASE_ROOT / "dev").glob("FP-D*.json")):
        cases.append(json.loads(path.read_text(encoding="utf-8")))
    if len(cases) != 4:
        raise RuntimeError(f"expected 4 development cases, found {len(cases)}")
    return cases


def load_phrases() -> dict[str, Any]:
    """Load conclusion_phrases from the fingerprint template file."""
    return json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))["conclusion_phrases"]


def draft_fingerprint(sections: list[dict[str, Any]]) -> str:
    """Stable hash of section texts for consistency counting."""
    payload = json.dumps(
        [{"heading": s.get("heading"), "text": s.get("text")} for s in sections],
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def percentile_nearest(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile (p in 0–100)."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = max(1, math.ceil(p / 100.0 * len(ordered)))
    return ordered[rank - 1]


def run_one_ai(
    case: dict[str, Any],
    phrases: dict[str, Any],
    *,
    model: str,
    seed: int,
) -> dict[str, Any]:
    """Run one AI draft and return a result record."""
    from apps.generation.checklist_scoring import checklist_coverage
    from apps.generation.eval_pipeline import run_ai_pipeline
    from apps.generation.ollama_client import OllamaClientError

    findings = case["findings"]
    try:
        sections, validation, meta = run_ai_pipeline(
            findings,
            phrases,
            model=model,
            seed=seed,
            prompt_version=PROMPT_VERSION,
            report_type="fingerprint",
            base_url="http://127.0.0.1:11434",
        )
        coverage, present, missing = checklist_coverage(sections, case["critical_checklist"])
        passed = bool(validation.ok and coverage >= 1.0)
        return {
            "case_id": case["case_id"],
            "category": case["category"],
            "case_number": case["case_number"],
            "model": model,
            "seed": seed,
            "source": "ai_draft",
            "validator_ok": validation.ok,
            "validator_code": validation.code,
            "validator_name": validation.validator,
            "validator_message": validation.message,
            "checklist_coverage": coverage,
            "checklist_missing": missing,
            "generation_pass": passed,
            "prompt_eval_count": meta.get("prompt_eval_count"),
            "eval_count": meta.get("eval_count"),
            "wall_time_s": meta.get("wall_time_s"),
            "total_duration_ms": meta.get("total_duration_ms"),
            "draft_fingerprint": draft_fingerprint(sections),
            "sections": sections,
            "error": None,
        }
    except OllamaClientError as exc:
        logger.exception("Ollama failure %s seed=%s: %s", model, seed, exc.code)
        return {
            "case_id": case["case_id"],
            "category": case["category"],
            "case_number": case["case_number"],
            "model": model,
            "seed": seed,
            "source": "ai_draft",
            "validator_ok": False,
            "validator_code": exc.code,
            "validator_name": "ollama",
            "validator_message": exc.message,
            "checklist_coverage": 0.0,
            "checklist_missing": ["(no draft)"],
            "generation_pass": False,
            "prompt_eval_count": None,
            "eval_count": None,
            "wall_time_s": None,
            "total_duration_ms": None,
            "draft_fingerprint": None,
            "sections": [],
            "error": exc.message,
        }


def run_one_template(
    case: dict[str, Any],
    phrases: dict[str, Any],
) -> dict[str, Any]:
    """Run the template-only baseline for one case."""
    from apps.generation.checklist_scoring import checklist_coverage
    from apps.generation.eval_pipeline import run_template_only_pipeline

    sections, validation, meta = run_template_only_pipeline(case["findings"], phrases)
    coverage, _present, missing = checklist_coverage(sections, case["critical_checklist"])
    passed = bool(validation.ok and coverage >= 1.0)
    return {
        "case_id": case["case_id"],
        "category": case["category"],
        "case_number": case["case_number"],
        "model": "template_only",
        "seed": None,
        "source": "template_only",
        "validator_ok": validation.ok,
        "validator_code": validation.code,
        "validator_name": validation.validator,
        "validator_message": validation.message,
        "checklist_coverage": coverage,
        "checklist_missing": missing,
        "generation_pass": passed,
        "prompt_eval_count": None,
        "eval_count": None,
        "wall_time_s": meta.get("wall_time_s"),
        "total_duration_ms": meta.get("total_duration_ms"),
        "draft_fingerprint": draft_fingerprint(sections),
        "sections": sections,
        "error": None,
    }


def summarize_model(results: list[dict[str, Any]], model: str) -> dict[str, Any]:
    """Compute case-level and generation-level metrics for one model."""
    model_rows = [r for r in results if r["model"] == model and r["source"] == "ai_draft"]
    cases = sorted({r["case_id"] for r in model_rows})
    gen_pass = sum(1 for r in model_rows if r["generation_pass"])
    gen_total = len(model_rows)
    invented = sum(1 for r in model_rows if r.get("validator_code") == "invented_fact")
    times = [float(r["wall_time_s"]) for r in model_rows if r.get("wall_time_s") is not None]
    case_passes = 0
    consistency: dict[str, int] = {}
    for case_id in cases:
        rows = [r for r in model_rows if r["case_id"] == case_id]
        if len(rows) == 3 and all(r["generation_pass"] for r in rows):
            case_passes += 1
        fingerprints = {r["draft_fingerprint"] for r in rows if r.get("draft_fingerprint")}
        consistency[case_id] = len(fingerprints)
    return {
        "model": model,
        "case_level_pass_rate": case_passes / len(cases) if cases else 0.0,
        "case_level_passes": case_passes,
        "case_count": len(cases),
        "generation_level_pass_rate": gen_pass / gen_total if gen_total else 0.0,
        "generation_passes": gen_pass,
        "generation_count": gen_total,
        "invented_fact_count": invented,
        "generation_time_p90_s": percentile_nearest(times, 90),
        "generation_time_mean_s": statistics.mean(times) if times else None,
        "distinct_drafts_per_case": consistency,
        "mean_distinct_drafts": (
            statistics.mean(consistency.values()) if consistency else None
        ),
    }


def choose_champion(summaries: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
    """Section D champion rule on development cases."""

    def key(s: dict[str, Any]) -> tuple:
        p90 = s["generation_time_p90_s"]
        p90_sort = p90 if p90 is not None else float("inf")
        return (
            -s["case_level_pass_rate"],
            s["invented_fact_count"],
            p90_sort,
        )

    ordered = sorted(summaries, key=key)
    champ = ordered[0]
    reason_parts = [
        f"highest case-level pass rate ({champ['case_level_pass_rate']:.0%} "
        f"on {champ['case_count']} development cases)",
    ]
    if len(ordered) > 1:
        second = ordered[1]
        if champ["case_level_pass_rate"] == second["case_level_pass_rate"]:
            reason_parts.append(
                f"fewer invented_fact failures ({champ['invented_fact_count']} vs "
                f"{second['invented_fact_count']})"
            )
            if champ["invented_fact_count"] == second["invented_fact_count"]:
                reason_parts.append(
                    f"lower generation-time P90 "
                    f"({champ['generation_time_p90_s']}s vs {second['generation_time_p90_s']}s)"
                )
    reason = "; ".join(reason_parts)
    return champ, reason


def write_expert_scoring_csv(
    path: Path,
    cases: list[dict[str, Any]],
    results: list[dict[str, Any]],
) -> None:
    """Export drafts for hand scoring (empty expert columns)."""
    by_id = {c["case_id"]: c for c in cases}
    fieldnames = [
        "case_id",
        "case_number",
        "category",
        "model",
        "seed",
        "source",
        "generation_pass",
        "validator_ok",
        "validator_code",
        "checklist_coverage",
        "findings_json",
        "reference_report_json",
        "draft_sections_json",
        "supported_claims",
        "unsupported_claims",
        "readability_pass",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in results:
            case = by_id[row["case_id"]]
            writer.writerow(
                {
                    "case_id": row["case_id"],
                    "case_number": row["case_number"],
                    "category": row["category"],
                    "model": row["model"],
                    "seed": row["seed"] if row["seed"] is not None else "",
                    "source": row["source"],
                    "generation_pass": row["generation_pass"],
                    "validator_ok": row["validator_ok"],
                    "validator_code": row["validator_code"] or "",
                    "checklist_coverage": f"{row['checklist_coverage']:.4f}",
                    "findings_json": json.dumps(case["findings"], ensure_ascii=False),
                    "reference_report_json": json.dumps(
                        case["reference_report"],
                        ensure_ascii=False,
                    ),
                    "draft_sections_json": json.dumps(row["sections"], ensure_ascii=False),
                    "supported_claims": "",
                    "unsupported_claims": "",
                    "readability_pass": "",
                }
            )


def write_summary_csv(
    path: Path,
    summaries: list[dict[str, Any]],
    baseline: dict[str, Any],
) -> None:
    """Write model comparison summary plus template-only baseline."""
    fieldnames = [
        "model",
        "case_level_pass_rate",
        "generation_level_pass_rate",
        "invented_fact_count",
        "generation_time_p90_s",
        "mean_distinct_drafts",
        "case_level_passes",
        "generation_passes",
        "generation_count",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for summary in summaries:
            writer.writerow(
                {
                    "model": summary["model"],
                    "case_level_pass_rate": f"{summary['case_level_pass_rate']:.4f}",
                    "generation_level_pass_rate": f"{summary['generation_level_pass_rate']:.4f}",
                    "invented_fact_count": summary["invented_fact_count"],
                    "generation_time_p90_s": summary["generation_time_p90_s"],
                    "mean_distinct_drafts": summary["mean_distinct_drafts"],
                    "case_level_passes": summary["case_level_passes"],
                    "generation_passes": summary["generation_passes"],
                    "generation_count": summary["generation_count"],
                }
            )
        writer.writerow(
            {
                "model": "template_only",
                "case_level_pass_rate": f"{baseline['case_level_pass_rate']:.4f}",
                "generation_level_pass_rate": f"{baseline['generation_level_pass_rate']:.4f}",
                "invented_fact_count": baseline["invented_fact_count"],
                "generation_time_p90_s": baseline["generation_time_p90_s"],
                "mean_distinct_drafts": baseline.get("mean_distinct_drafts"),
                "case_level_passes": baseline["case_level_passes"],
                "generation_passes": baseline["generation_passes"],
                "generation_count": baseline["generation_count"],
            }
        )


def log_mlflow(
    *,
    commit: str,
    summaries: list[dict[str, Any]],
    baseline: dict[str, Any],
    all_results: list[dict[str, Any]],
    drafts_dir: Path,
    summary_csv: Path,
) -> None:
    """Log one MLflow run per model and one for template-only."""
    import mlflow

    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    for model_info, summary in zip(MODELS, summaries, strict=True):
        model_results = [
            r for r in all_results if r["model"] == model_info["tag"] and r["source"] == "ai_draft"
        ]
        with mlflow.start_run(run_name=f"dev-{model_info['tag'].replace(':', '_')}"):
            mlflow.log_params(
                {
                    "model_tag": model_info["tag"],
                    "model_id": model_info["id"],
                    "prompt_version": PROMPT_VERSION,
                    "prompt_v2": "true",
                    "validators_tag": VALIDATORS_TAG,
                    "template_version": "fingerprint:2",
                    "dataset_tag": DATASET_TAG,
                    "code_commit": commit,
                    "temperature": "0.2",
                    "seeds": "1,2,3",
                    "split": "dev",
                }
            )
            mlflow.log_metrics(
                {
                    "case_level_pass_rate": summary["case_level_pass_rate"],
                    "generation_level_pass_rate": summary["generation_level_pass_rate"],
                    "invented_fact_count": float(summary["invented_fact_count"]),
                    "generation_time_p90_s": float(summary["generation_time_p90_s"] or 0),
                    "mean_distinct_drafts": float(summary["mean_distinct_drafts"] or 0),
                }
            )
            artifact_dir = drafts_dir / model_info["tag"].replace(":", "_")
            artifact_dir.mkdir(parents=True, exist_ok=True)
            for row in model_results:
                name = f"{row['case_id']}_seed{row['seed']}.json"
                (artifact_dir / name).write_text(
                    json.dumps(row, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            mlflow.log_artifacts(str(artifact_dir), artifact_path="drafts")
            mlflow.log_artifact(str(summary_csv), artifact_path="summary")

    baseline_rows = [r for r in all_results if r["source"] == "template_only"]
    with mlflow.start_run(run_name="dev-template_only"):
        mlflow.log_params(
            {
                "model_tag": "template_only",
                "model_id": "none",
                "prompt_version": PROMPT_VERSION,
                "prompt_v2": "true",
                "validators_tag": VALIDATORS_TAG,
                "template_version": "fingerprint:2",
                "dataset_tag": DATASET_TAG,
                "code_commit": commit,
                "temperature": "n/a",
                "seeds": "n/a",
                "split": "dev",
            }
        )
        mlflow.log_metrics(
            {
                "case_level_pass_rate": baseline["case_level_pass_rate"],
                "generation_level_pass_rate": baseline["generation_level_pass_rate"],
                "invented_fact_count": float(baseline["invented_fact_count"]),
                "generation_time_p90_s": float(baseline["generation_time_p90_s"] or 0),
            }
        )
        baseline_dir = drafts_dir / "template_only"
        baseline_dir.mkdir(parents=True, exist_ok=True)
        for row in baseline_rows:
            (baseline_dir / f"{row['case_id']}.json").write_text(
                json.dumps(row, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        mlflow.log_artifacts(str(baseline_dir), artifact_path="drafts")
        mlflow.log_artifact(str(summary_csv), artifact_path="summary")


def write_champion_md(path: Path, champ: dict[str, Any], reason: str, commit: str) -> None:
    """Write champion selection for the defense and release notes."""
    path.write_text(
        "\n".join(
            [
                "# Champion (development comparison)",
                "",
                f"- Dataset tag: `{DATASET_TAG}`",
                f"- Prompt version: `{PROMPT_VERSION}`",
                f"- Validators tag: `{VALIDATORS_TAG}`",
                f"- Code commit: `{commit}`",
                f"- Champion model: `{champ['model']}`",
                f"- Case-level pass rate: {champ['case_level_pass_rate']:.0%} "
                f"({champ['case_level_passes']}/{champ['case_count']})",
                f"- Generation-level pass rate: {champ['generation_level_pass_rate']:.0%} "
                f"({champ['generation_passes']}/{champ['generation_count']})",
                f"- invented_fact count: {champ['invented_fact_count']}",
                f"- Generation-time P90: {champ['generation_time_p90_s']} s",
                f"- Mean distinct drafts per case: {champ['mean_distinct_drafts']}",
                "",
                "## Reason",
                "",
                reason,
                "",
                "Held-out cases were not run.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def update_decisions_locked(champ_model: str, reason: str) -> None:
    """Record the champion in decisions_locked.md."""
    path = REPO_ROOT / "docs" / "architecture" / "decisions_locked.md"
    text = path.read_text(encoding="utf-8")
    old = (
        "| Champion | Deferred until the MLflow comparison. "
        "Mistral-7B-Instruct-v0.3 is the default until then. | "
        "The build has one model to call. The comparison still chooses the champion. |"
    )
    new = (
        f"| Champion | `{champ_model}` (selected on development cases, "
        f"dataset `{DATASET_TAG}`). | {reason} Held-out cases not yet run. |"
    )
    if old not in text:
        # Already updated or wording drifted; append a note under Decisions.
        if champ_model in text and "Champion" in text:
            logger.warning("Champion row already changed; leaving decisions_locked.md as-is")
            return
        raise RuntimeError("Could not find Champion row in decisions_locked.md to update")
    path.write_text(text.replace(old, new), encoding="utf-8")


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences for failure classification."""
    import re

    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [part.strip() for part in parts if part.strip()]


def classify_ai_failures(all_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Classify each AI draft failure for diagnosis CSVs.

    Uses the same three labels as the v1 diagnosis: true_failure,
    validator_false_positive, checklist_matching.
    """
    import re

    rows: list[dict[str, Any]] = []
    for result in all_results:
        if result.get("source") != "ai_draft":
            continue
        sections = result.get("sections") or []
        by_heading = {s.get("heading"): s for s in sections if isinstance(s, dict)}
        if not result.get("validator_ok"):
            name = result.get("validator_name") or "unknown"
            message = result.get("validator_message") or ""
            offending = message
            classification = "true_failure"
            if name == "V4":
                concl = (by_heading.get("Conclusions") or {}).get("text") or ""
                offending = next(
                    (
                        sentence
                        for sentence in _split_sentences(concl)
                        if "latent print l1" in sentence.lower()
                    ),
                    concl[:240],
                )
                classification = "validator_false_positive"
            elif name == "V5":
                match = re.search(
                    r"Conclusion term '([^']+)'.* in (.+)$",
                    message,
                )
                term = match.group(1) if match else ""
                heading = match.group(2) if match else ""
                text = (by_heading.get(heading) or {}).get("text") or ""
                for sentence in _split_sentences(text):
                    if term and term.lower() in sentence.lower():
                        offending = sentence
                        break
                else:
                    # Results consistency failures: use Results text snippet.
                    results = (by_heading.get("Results") or {}).get("text") or ""
                    offending = next(iter(_split_sentences(results)), message)
                low = offending.lower()
                if heading in {"Items Received", "Examination"}:
                    if (
                        "were identified" in low
                        or "was identified on" in low
                        or "prints were identified" in low
                    ) and "r-" not in low and "source" not in low:
                        classification = "validator_false_positive"
                    elif "identified as" in low or "identified to" in low:
                        classification = "true_failure"
                    else:
                        classification = "true_failure"
                elif "does not match examiner category" in message:
                    classification = "true_failure"
                elif "of-no-value" in message:
                    classification = "true_failure"
                elif heading == "Limitations":
                    classification = "true_failure"
                else:
                    classification = "true_failure"
            rows.append(
                {
                    "case": result["case_id"],
                    "model": result["model"],
                    "seed": result["seed"],
                    "failing_validator": name,
                    "offending_sentence": offending,
                    "classification": classification,
                }
            )
        elif not result.get("generation_pass"):
            results = (by_heading.get("Results") or {}).get("text") or ""
            offending = next(
                (s for s in _split_sentences(results) if "value" in s.lower()),
                results[:240],
            )
            rows.append(
                {
                    "case": result["case_id"],
                    "model": result["model"],
                    "seed": result["seed"],
                    "failing_validator": "checklist",
                    "offending_sentence": offending,
                    "classification": "checklist_matching",
                }
            )
    return rows


def write_failure_analysis_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write failure classification CSV."""
    fieldnames = [
        "case",
        "model",
        "seed",
        "failing_validator",
        "offending_sentence",
        "classification",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def build_baseline(all_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize template-only rows as the baseline."""
    baseline_rows = [r for r in all_results if r["source"] == "template_only"]
    baseline_passes = sum(1 for r in baseline_rows if r["generation_pass"])
    return {
        "model": "template_only",
        "case_level_pass_rate": baseline_passes / len(baseline_rows) if baseline_rows else 0.0,
        "case_level_passes": baseline_passes,
        "case_count": len(baseline_rows),
        "generation_level_pass_rate": (
            baseline_passes / len(baseline_rows) if baseline_rows else 0.0
        ),
        "generation_passes": baseline_passes,
        "generation_count": len(baseline_rows),
        "invented_fact_count": sum(
            1 for r in baseline_rows if r.get("validator_code") == "invented_fact"
        ),
        "generation_time_p90_s": percentile_nearest(
            [
                float(r["wall_time_s"])
                for r in baseline_rows
                if r.get("wall_time_s") is not None
            ],
            90,
        ),
        "mean_distinct_drafts": 1.0,
    }


def main(argv: list[str] | None = None) -> int:
    """Run development comparison and write outputs."""
    import argparse

    parser = argparse.ArgumentParser(description="Development-case model comparison")
    parser.add_argument(
        "--from-results",
        type=Path,
        default=None,
        help="Reuse an existing all_results.json (skip Ollama calls)",
    )
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    drafts_dir = OUT_DIR / "drafts"
    drafts_dir.mkdir(parents=True, exist_ok=True)

    cases = load_dev_cases()
    commit = git_commit()
    logger.info("commit=%s dataset=%s cases=%s", commit, DATASET_TAG, [c["case_id"] for c in cases])

    if args.from_results is not None:
        all_results = json.loads(args.from_results.read_text(encoding="utf-8"))
        logger.info("Reusing %s results from %s", len(all_results), args.from_results)
    else:
        _bootstrap_django()
        phrases = load_phrases()
        all_results = []
        for case in cases:
            logger.info("template-only %s", case["case_id"])
            all_results.append(run_one_template(case, phrases))
        for model_info in MODELS:
            model = model_info["tag"]
            for case in cases:
                for seed in SEEDS:
                    logger.info("AI %s %s seed=%s", model, case["case_id"], seed)
                    all_results.append(run_one_ai(case, phrases, model=model, seed=seed))
        (OUT_DIR / "all_results_v2.json").write_text(
            json.dumps(all_results, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    summaries = [summarize_model(all_results, m["tag"]) for m in MODELS]
    baseline = build_baseline(all_results)

    summary_csv = OUT_DIR / "summary_dev_v2.csv"
    write_summary_csv(summary_csv, summaries, baseline)
    write_expert_scoring_csv(OUT_DIR / "expert_scoring_dev_v2.csv", cases, all_results)
    failure_rows = classify_ai_failures(all_results)
    write_failure_analysis_csv(OUT_DIR / "failure_analysis_dev_v2.csv", failure_rows)

    champ, reason = choose_champion(summaries)
    write_champion_md(OUT_DIR / "champion.md", champ, reason, commit)
    # Keep decisions_locked provisional until scores are meaningful; do not overwrite.

    (OUT_DIR / "comparison_table_v2.json").write_text(
        json.dumps(
            {
                "models": summaries,
                "template_only": baseline,
                "champion": champ,
                "reason": reason,
                "dataset_tag": DATASET_TAG,
                "prompt_version": PROMPT_VERSION,
                "validators_tag": VALIDATORS_TAG,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    log_mlflow(
        commit=commit,
        summaries=summaries,
        baseline=baseline,
        all_results=all_results,
        drafts_dir=drafts_dir / "v2",
        summary_csv=summary_csv,
    )

    logger.info("Champion: %s (%s)", champ["model"], reason)
    for summary in summaries:
        logger.info(
            "model=%s case=%.0f%% gen=%.0f%% invented=%s p90=%s consistency=%.2f",
            summary["model"],
            100 * summary["case_level_pass_rate"],
            100 * summary["generation_level_pass_rate"],
            summary["invented_fact_count"],
            summary["generation_time_p90_s"],
            summary["mean_distinct_drafts"] or 0,
        )
    class_counts: dict[str, dict[str, int]] = {}
    for row in failure_rows:
        class_counts.setdefault(row["model"], {})
        class_counts[row["model"]][row["classification"]] = (
            class_counts[row["model"]].get(row["classification"], 0) + 1
        )
    for model, counts in class_counts.items():
        logger.info("failures %s %s", model, counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
