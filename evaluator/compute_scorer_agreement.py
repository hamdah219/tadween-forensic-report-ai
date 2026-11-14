#!/usr/bin/env python3
"""
Compare automatic scorer labels to human review on expert_check_sample.csv.

Does not write expert_ columns. Logs agreement_ metrics to MLflow.
The reviewer is a forensic expert (not a fingerprint specialist).
"""

from __future__ import annotations

import csv
import logging
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path(__file__).resolve().parent / "out"
SAMPLE_CSV = OUT_DIR / "expert_check_sample.csv"
REPORT_MD = OUT_DIR / "scorer_agreement.md"
MLFLOW_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
EXPERIMENT_NAME = "tadween-dev-comparison"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("scorer_agreement")


def _norm_label(value: str | None) -> str:
    """Lowercase strip for label comparison."""
    return (value or "").strip().lower()


def _norm_yes_no(value: str | None) -> str:
    """Map spreadsheet TRUE/FALSE/Yes/No to yes/no."""
    v = _norm_label(value)
    if v in {"true", "1", "yes"}:
        return "yes"
    if v in {"false", "0", "no"}:
        return "no"
    return v


def _git_commit() -> str:
    """Return short HEAD commit, or unknown."""
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def load_sample(path: Path) -> list[dict[str, str]]:
    """Load the expert check sample CSV."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def compute_agreement(rows: list[dict[str, str]]) -> dict[str, Any]:
    """
    Compute sentence and readability agreement.

    Raises SystemExit if any AI-written sentence row lacks expert_label.
    """
    ai_rows: list[tuple[int, dict[str, str]]] = []
    for index, row in enumerate(rows, start=2):
        if (row.get("built_by") or "").strip() != "AI":
            continue
        ai_rows.append((index, row))

    empty = [
        line
        for line, row in ai_rows
        if not _norm_label(row.get("expert_label"))
    ]
    if empty:
        logger.error(
            "AI-written rows with empty expert_label: %s",
            ", ".join(str(n) for n in empty),
        )
        sys.exit(
            "Stop: empty expert_label on AI rows: "
            + ", ".join(str(n) for n in empty)
        )

    agree: list[tuple[int, dict[str, str], str, str]] = []
    disagree: list[tuple[int, dict[str, str], str, str]] = []
    unsure: list[tuple[int, dict[str, str], str, str]] = []
    confusion: Counter[tuple[str, str]] = Counter()

    for line, row in ai_rows:
        auto = _norm_label(row.get("auto_label"))
        expert = _norm_label(row.get("expert_label"))
        if auto == "unsure":
            unsure.append((line, row, auto, expert))
            continue
        if auto in {"supported", "unsupported"} and expert in {
            "supported",
            "unsupported",
        }:
            confusion[(auto, expert)] += 1
        if auto == expert:
            agree.append((line, row, auto, expert))
        else:
            disagree.append((line, row, auto, expert))

    readability: list[tuple[int, str, str, str, bool]] = []
    for index, row in enumerate(rows, start=2):
        if (row.get("section") or "").strip() != "readability":
            continue
        auto_r = _norm_yes_no(row.get("auto_readability_pass"))
        expert_r = _norm_yes_no(row.get("expert_readability_pass"))
        readability.append(
            (
                index,
                (row.get("draft") or "").strip(),
                auto_r,
                expert_r,
                auto_r == expert_r and auto_r in {"yes", "no"},
            )
        )

    n_ai = len(ai_rows)
    n_agree = len(agree)
    n_disagree = len(disagree)
    n_unsure = len(unsure)
    n_decisive = n_agree + n_disagree
    n_read = len(readability)
    n_read_agree = sum(1 for item in readability if item[4])

    return {
        "n_ai": n_ai,
        "n_agree": n_agree,
        "n_disagree": n_disagree,
        "n_unsure": n_unsure,
        "n_decisive": n_decisive,
        "sentence_exact_rate": (n_agree / n_ai) if n_ai else 0.0,
        "sentence_decisive_rate": (n_agree / n_decisive) if n_decisive else 0.0,
        "confusion": confusion,
        "disagree": disagree,
        "unsure": unsure,
        "readability": readability,
        "n_read": n_read,
        "n_read_agree": n_read_agree,
        "readability_rate": (n_read_agree / n_read) if n_read else 0.0,
    }


def write_report(path: Path, stats: dict[str, Any], commit: str) -> None:
    """Write scorer_agreement.md for the defense."""
    cm = stats["confusion"]
    lines: list[str] = [
        "# Automatic scorer vs expert agreement",
        "",
        "Source: `evaluator/out/expert_check_sample.csv`.",
        "Reviewer: forensic expert (not a fingerprint specialist).",
        f"Code commit at analysis: `{commit}`.",
        "",
        "## Limitations",
        "",
        "- 5 drafts only.",
        "- Development cases only (not held-out).",
        "- One reviewer.",
        "- Reviewer is a forensic expert (not a fingerprint specialist).",
        "- The scorer does not apply the template's prohibited-phrase list (V7); "
        "a sentence containing 'match' was accepted by the scorer. "
        "Listed as future work.",
        "",
        "## Sentence-level agreement (AI-written rows only)",
        "",
        f"- AI-written sentences: **{stats['n_ai']}**",
        f"- Exact match (`auto_label` == `expert_label`): "
        f"**{stats['n_agree']} / {stats['n_ai']}** "
        f"({stats['sentence_exact_rate']:.1%})",
        f"- Auto `unsure` (counted separately): **{stats['n_unsure']}**",
        f"- Among decisive auto labels (supported/unsupported): "
        f"**{stats['n_agree']} / {stats['n_decisive']}** "
        f"({stats['sentence_decisive_rate']:.1%})",
        f"- Decisive disagreements: **{stats['n_disagree']}**",
        "",
        "## Confusion table",
        "",
        "AI-written rows where auto label is supported or unsupported "
        "(auto `unsure` excluded).",
        "",
        "| | expert supported | expert unsupported |",
        "|---|---:|---:|",
        f"| auto supported | {cm[('supported', 'supported')]} | "
        f"{cm[('supported', 'unsupported')]} |",
        f"| auto unsupported | {cm[('unsupported', 'supported')]} | "
        f"{cm[('unsupported', 'unsupported')]} |",
        "",
        f"Auto `unsure` rows excluded from this table: {stats['n_unsure']}.",
        "",
        "## Readability agreement (5 drafts)",
        "",
        f"- Agreement: **{stats['n_read_agree']} / {stats['n_read']}** "
        f"({stats['readability_rate']:.1%})",
        "",
        "| Draft | auto | expert | match |",
        "|---|---|---|---|",
    ]
    for line_no, draft, auto_r, expert_r, match in stats["readability"]:
        lines.append(
            f"| {draft} (row {line_no}) | {auto_r} | {expert_r} | "
            f"{'yes' if match else 'no'} |"
        )

    lines.extend(
        [
            "",
            "## Disagreements",
            "",
            "Decisive mismatches (auto supported/unsupported ≠ expert). "
            "Reviewer: forensic expert (not a fingerprint specialist).",
            "",
        ]
    )
    if not stats["disagree"]:
        lines.append("None.")
    else:
        lines.append("| Row | Draft | Section | Auto | Expert | Sentence |")
        lines.append("|---:|---|---|---|---|---|")
        for line_no, row, auto, expert in stats["disagree"]:
            sentence = (row.get("sentence") or "").replace("|", "\\|")
            lines.append(
                f"| {line_no} | {row.get('draft', '')} | "
                f"{row.get('section', '')} | {auto} | {expert} | {sentence} |"
            )

    lines.extend(
        [
            "",
            "## Auto unsure (counted separately)",
            "",
        ]
    )
    if not stats["unsure"]:
        lines.append("None.")
    else:
        lines.append("| Row | Draft | Section | Auto | Expert | Sentence |")
        lines.append("|---:|---|---|---|---|---|")
        for line_no, row, auto, expert in stats["unsure"]:
            sentence = (row.get("sentence") or "").replace("|", "\\|")
            lines.append(
                f"| {line_no} | {row.get('draft', '')} | "
                f"{row.get('section', '')} | {auto} | {expert} | {sentence} |"
            )

    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Wrote %s", path)


def log_mlflow(
    stats: dict[str, Any],
    commit: str,
    report_path: Path,
    *,
    run_name: str = "dev-scorer-agreement",
) -> None:
    """Log agreement_ metrics and the report artifact to MLflow."""
    import mlflow

    cm = stats["confusion"]
    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name=run_name):
        mlflow.log_params(
            {
                "split": "dev",
                "sample_file": "evaluator/out/expert_check_sample.csv",
                "reviewer": "forensic_expert_not_fingerprint_specialist",
                "n_drafts": "5",
                "code_commit": commit,
                "agreement_run": run_name,
            }
        )
        mlflow.log_metrics(
            {
                "agreement_sentence_n": float(stats["n_ai"]),
                "agreement_sentence_exact": float(stats["sentence_exact_rate"]),
                "agreement_sentence_decisive": float(
                    stats["sentence_decisive_rate"]
                ),
                "agreement_unsure_count": float(stats["n_unsure"]),
                "agreement_disagree_count": float(stats["n_disagree"]),
                "agreement_agree_count": float(stats["n_agree"]),
                "agreement_readability": float(stats["readability_rate"]),
                "agreement_readability_n": float(stats["n_read"]),
                "agreement_cm_auto_sup_exp_sup": float(
                    cm[("supported", "supported")]
                ),
                "agreement_cm_auto_sup_exp_unsup": float(
                    cm[("supported", "unsupported")]
                ),
                "agreement_cm_auto_unsup_exp_sup": float(
                    cm[("unsupported", "supported")]
                ),
                "agreement_cm_auto_unsup_exp_unsup": float(
                    cm[("unsupported", "unsupported")]
                ),
            }
        )
        mlflow.log_artifact(str(report_path), artifact_path="agreement")
    logger.info("Logged agreement_ metrics to MLflow experiment %s", EXPERIMENT_NAME)


def main(argv: list[str] | None = None) -> None:
    """Compute agreement, write report, log to MLflow."""
    args = list(sys.argv[1:] if argv is None else argv)
    run_name = "dev-scorer-agreement"
    if args:
        run_name = args[0]
    if not SAMPLE_CSV.is_file():
        sys.exit(f"Missing sample CSV: {SAMPLE_CSV}")
    commit = _git_commit()
    rows = load_sample(SAMPLE_CSV)
    stats = compute_agreement(rows)
    write_report(REPORT_MD, stats, commit)
    log_mlflow(stats, commit, REPORT_MD, run_name=run_name)
    print(
        f"run={run_name} "
        f"exact={stats['sentence_exact_rate']:.3f} "
        f"decisive={stats['sentence_decisive_rate']:.3f} "
        f"unsure={stats['n_unsure']} "
        f"disagree={stats['n_disagree']} "
        f"readability={stats['readability_rate']:.3f}"
    )


if __name__ == "__main__":
    main()
