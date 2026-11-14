#!/usr/bin/env python3
"""Create one generation job through the proxy and poll to completion."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "03_load_test"))
from run_load_test import ProxyClient, poll_until_done  # noqa: E402


def latest_ids() -> tuple[str, str, int]:
    """Read expert1 case revision and template ids from the web container."""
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
            "from apps.cases.models import Case;"
            "from apps.findings.models import InputRevision;"
            "from apps.report_templates.models import TemplateVersion;"
            "c=Case.objects.get(case_number='FP-TEST-2026-001');"
            "r=InputRevision.objects.filter(case=c).order_by('-revision_no').first();"
            "t=TemplateVersion.objects.filter(report_type='fingerprint',status='active')"
            ".order_by('-version_no').first();"
            "print(c.id, r.id, t.id)",
        ],
        cwd=Path(__file__).resolve().parents[2],
        text=True,
    )
    line = [ln for ln in out.splitlines() if ln.count("-") >= 4][-1]
    case_id, rev_id, tmpl_id = line.split()
    return case_id, rev_id, int(tmpl_id)


def main() -> int:
    """Login as expert1, POST one job, print result JSON."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--password", required=True)
    parser.add_argument("--label", default="check")
    args = parser.parse_args()

    case_id, rev_id, tmpl_id = latest_ids()
    client = ProxyClient()
    client.login("expert1", args.password)
    t0 = time.perf_counter()
    code, body, post_s, _ = client.post_job(
        {
            "case_id": case_id,
            "report_type": "fingerprint",
            "input_revision_id": rev_id,
            "template_version_id": tmpl_id,
        }
    )
    result = {
        "label": args.label,
        "post_http": code,
        "post_s": round(post_s, 4),
        "job_id": body.get("job_id"),
        "error": body.get("error"),
    }
    if code in {200, 202} and body.get("job_id"):
        final, queue_wait = poll_until_done(client, body["job_id"])
        result["final_status"] = final.get("status")
        result["error_code"] = final.get("error_code")
        result["queue_wait_s"] = round(queue_wait, 4)
        result["total_s"] = round(time.perf_counter() - t0, 4)
    print(json.dumps(result, indent=2))
    return 0 if result.get("final_status") == "completed" or code == 202 else 1


if __name__ == "__main__":
    raise SystemExit(main())
