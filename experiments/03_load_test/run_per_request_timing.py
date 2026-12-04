#!/usr/bin/env python3
"""
Experiment 03, run 2 — 5-user load test with per-request timing.

Same settings as run_load_test.py (5 users, sequential logins, 1 s poll interval,
300 s poll timeout), but every POST and every GET poll is timed and written as one
row. Writes new files only; the run 1 results stay unchanged. Does not change
application code.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from run_load_test import RESULTS, ProxyClient, percentile_nearest

LOG = logging.getLogger("exp03_per_request")

N_USERS = 5
POLL_INTERVAL_S = 1.0
POLL_TIMEOUT_S = 300.0
TERMINAL = {"completed", "failed", "superseded"}
FIELDS = [
    "username",
    "job_id",
    "method",
    "endpoint",
    "seq",
    "http_status",
    "job_status",
    "request_s",
    "start_offset_s",
]


def timed_get_job(client: ProxyClient, job_id: str) -> tuple[int, dict[str, Any], float]:
    """GET job status and return status code, body, and request seconds."""
    req = urllib.request.Request(f"{client.base}/api/v1/generation-jobs/{job_id}")
    req.add_header("X-CSRFToken", client._csrf())
    req.add_header("Referer", f"{client.base}/")
    t0 = time.perf_counter()
    try:
        resp = client.opener.open(req, timeout=30)
        raw = resp.read().decode()
        return resp.status, json.loads(raw), time.perf_counter() - t0
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        return exc.code, json.loads(raw or "{}"), time.perf_counter() - t0


def one_user(user: dict[str, Any], client: ProxyClient, wall0: float) -> list[dict[str, Any]]:
    """POST one job, poll it to a terminal status, and return one row per request."""
    payload = {
        "case_id": user["case_id"],
        "report_type": "fingerprint",
        "input_revision_id": user["input_revision_id"],
        "template_version_id": user["template_version_id"],
    }
    start = time.perf_counter() - wall0
    code, body, post_s, _ = client.post_job(payload)
    job_id = body.get("job_id")
    rows = [
        {
            "username": user["username"],
            "job_id": job_id,
            "method": "POST",
            "endpoint": "/api/v1/generation-jobs",
            "seq": 0,
            "http_status": code,
            "job_status": body.get("status"),
            "request_s": round(post_s, 4),
            "start_offset_s": round(start, 4),
        }
    ]
    if code not in {200, 202} or not job_id:
        LOG.warning("%s POST returned %s", user["username"], code)
        return rows
    poll0 = time.perf_counter()
    seq = 0
    while time.perf_counter() - poll0 < POLL_TIMEOUT_S:
        seq += 1
        start = time.perf_counter() - wall0
        code, body, get_s = timed_get_job(client, job_id)
        status = str(body.get("status") or "")
        rows.append(
            {
                "username": user["username"],
                "job_id": job_id,
                "method": "GET",
                "endpoint": "/api/v1/generation-jobs/{id}",
                "seq": seq,
                "http_status": code,
                "job_status": status,
                "request_s": round(get_s, 4),
                "start_offset_s": round(start, 4),
            }
        )
        if status in TERMINAL:
            LOG.info("%s job %s -> %s after %d polls", user["username"], job_id, status, seq)
            return rows
        time.sleep(POLL_INTERVAL_S)
    LOG.warning("%s job %s did not finish within %.0f s", user["username"], job_id, POLL_TIMEOUT_S)
    return rows


def summarize(rows: list[dict[str, Any]], method: str) -> dict[str, Any]:
    """Return n, P50, P95 (nearest rank) and max of request_s for one method."""
    values = [float(r["request_s"]) for r in rows if r["method"] == method]
    return {
        "n": len(values),
        "p50_s": percentile_nearest(values, 50),
        "p95_s": percentile_nearest(values, 95),
        "max_s": max(values) if values else None,
        "http_status": sorted({int(r["http_status"]) for r in rows if r["method"] == method}),
    }


def main() -> int:
    """Run the 5-user per-request timing test and write CSV and summary."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--users-json", type=Path, required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--out-prefix", default="run4_5_users_per_request")
    args = parser.parse_args()

    csv_path = RESULTS / f"{args.out_prefix}.csv"
    summary_path = RESULTS / f"{args.out_prefix}_summary.json"
    for path in (csv_path, summary_path):
        if path.exists():
            raise SystemExit(f"refusing to overwrite {path}")

    users = json.loads(args.users_json.read_text(encoding="utf-8"))[:N_USERS]
    sessions: list[tuple[dict[str, Any], ProxyClient]] = []
    for user in users:
        client = ProxyClient()
        client.login(user["username"], args.password)
        sessions.append((user, client))
        time.sleep(1.0)
    LOG.info("logged in %d users (one session each)", len(sessions))

    wall0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=N_USERS) as pool:
        futures = [pool.submit(one_user, user, client, wall0) for user, client in sessions]
        rows = [row for fut in futures for row in fut.result()]
    wall = time.perf_counter() - wall0

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    final = {r["username"]: r["job_status"] for r in rows if r["method"] == "GET"}
    summary = {
        "n_users": N_USERS,
        "poll_interval_s": POLL_INTERVAL_S,
        "wall_s": round(wall, 4),
        "final_job_status": final,
        "post": summarize(rows, "POST"),
        "get": summarize(rows, "GET"),
    }
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    LOG.info("summary %s", json.dumps(summary))
    LOG.info("wrote %s and %s", csv_path, summary_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
