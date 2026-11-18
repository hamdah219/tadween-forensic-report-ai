#!/usr/bin/env python3
"""Export DraftingSession rows for Experiment 07. Does not invent measurements."""

from __future__ import annotations

import argparse
import csv
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path(__file__).resolve().parent / "results"


def main() -> int:
    """Dump drafting sessions from the web container to a CSV."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=RESULTS / "sessions.csv",
        help="Output CSV path",
    )
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    script = r"""
import csv, sys
from apps.review.models import DraftingSession
w = csv.writer(sys.stdout)
w.writerow([
    "session_id", "case_number", "method", "expert",
    "opened_at", "submitted_at", "approved_at",
    "edit_count", "change_request_count",
    "draft_to_submit_s", "submit_to_approve_s", "open_to_approve_s",
])
for s in DraftingSession.objects.select_related("case", "expert").order_by("id"):
    draft_s = submit_s = total_s = ""
    if s.submitted_at and s.opened_at:
        draft_s = round((s.submitted_at - s.opened_at).total_seconds(), 3)
    if s.approved_at and s.submitted_at:
        submit_s = round((s.approved_at - s.submitted_at).total_seconds(), 3)
    if s.approved_at and s.opened_at:
        total_s = round((s.approved_at - s.opened_at).total_seconds(), 3)
    w.writerow([
        s.id, s.case.case_number, s.method, s.expert.username,
        s.opened_at.isoformat() if s.opened_at else "",
        s.submitted_at.isoformat() if s.submitted_at else "",
        s.approved_at.isoformat() if s.approved_at else "",
        s.edit_count, s.change_request_count,
        draft_s, submit_s, total_s,
    ])
"""
    out = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "web",
            "python",
            "manage.py",
            "shell",
            "-c",
            script,
        ],
        cwd=ROOT,
        text=True,
    )
    # Drop Django shell banners; keep CSV lines.
    lines = [ln for ln in out.splitlines() if ln and ("," in ln or ln.startswith("session_id"))]
    # Prefer header from our writer
    csv_lines = [ln for ln in lines if ln.startswith("session_id") or ln[0].isdigit()]
    args.out.write_text("\n".join(csv_lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({max(0, len(csv_lines) - 1)} sessions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
