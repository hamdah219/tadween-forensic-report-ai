#!/usr/bin/env python3
"""
Experiment 03 — concurrent generation-job load test through the HTTPS proxy.

Uses threads (not Locust). Does not change application code.
"""

from __future__ import annotations

import argparse
import csv
import http.cookiejar
import json
import math
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
BASE = "https://localhost"
PASSWORD_ENV_HINT = "SEED_PASSWORD from .env"


def percentile_nearest(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile (p in 0–100)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100.0 * len(ordered)))
    return ordered[rank - 1]


class ProxyClient:
    """Session client for login + generation API over the proxy."""

    def __init__(self, base: str = BASE) -> None:
        """Create an HTTPS client that ignores the self-signed cert."""
        self.base = base.rstrip("/")
        ctx = ssl._create_unverified_context()
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx),
            urllib.request.HTTPCookieProcessor(self.jar),
        )

    def _csrf(self) -> str:
        for cookie in self.jar:
            if cookie.name == "csrftoken":
                return cookie.value
        raise RuntimeError("csrftoken cookie missing")

    def login(self, username: str, password: str, *, retries: int = 8) -> None:
        """Log in through /login/ with CSRF. Retries on nginx 429 rate limit."""
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                html = self.opener.open(f"{self.base}/login/").read().decode()
                match = re.search(
                    r'name="csrfmiddlewaretoken" value="([^"]+)"', html
                )
                if not match:
                    raise RuntimeError("login CSRF token not found")
                body = urllib.parse.urlencode(
                    {
                        "username": username,
                        "password": password,
                        "csrfmiddlewaretoken": match.group(1),
                    }
                ).encode()
                req = urllib.request.Request(
                    f"{self.base}/login/", data=body, method="POST"
                )
                req.add_header(
                    "Content-Type", "application/x-www-form-urlencoded"
                )
                req.add_header("Referer", f"{self.base}/login/")
                self.opener.open(req)
                return
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code != 429:
                    raise
                # nginx login limit_req is 5r/m; wait for the window.
                time.sleep(15)
        raise RuntimeError(f"login failed after retries: {last_exc}")

    def post_job(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any], float, str | None]:
        """POST /api/v1/generation-jobs. Returns status, body, seconds, Retry-After."""
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self.base}/api/v1/generation-jobs",
            data=data,
            method="POST",
        )
        req.add_header("Content-Type", "application/json")
        req.add_header("Idempotency-Key", str(uuid.uuid4()))
        req.add_header("X-CSRFToken", self._csrf())
        req.add_header("Referer", f"{self.base}/")
        t0 = time.perf_counter()
        try:
            resp = self.opener.open(req, timeout=60)
            raw = resp.read().decode()
            dt = time.perf_counter() - t0
            return resp.status, json.loads(raw), dt, None
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode()
            dt = time.perf_counter() - t0
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                body = {"raw": raw}
            return exc.code, body, dt, exc.headers.get("Retry-After")

    def get_job(self, job_id: str) -> tuple[int, dict[str, Any]]:
        """GET job status."""
        req = urllib.request.Request(f"{self.base}/api/v1/generation-jobs/{job_id}")
        req.add_header("X-CSRFToken", self._csrf())
        req.add_header("Referer", f"{self.base}/")
        try:
            resp = self.opener.open(req, timeout=30)
            return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode() or "{}")


def poll_until_done(
    client: ProxyClient,
    job_id: str,
    *,
    interval_s: float = 1.0,
    timeout_s: float = 300.0,
) -> tuple[dict[str, Any], float]:
    """Poll until completed/failed/superseded. Returns final body and queue wait estimate."""
    t0 = time.perf_counter()
    started_seen: float | None = None
    body: dict[str, Any] = {}
    while time.perf_counter() - t0 < timeout_s:
        code, body = client.get_job(job_id)
        status = str(body.get("status") or "")
        if status == "processing" and started_seen is None:
            started_seen = time.perf_counter()
        if status in {"completed", "failed", "superseded"}:
            queue_wait = (started_seen - t0) if started_seen is not None else (time.perf_counter() - t0)
            # Prefer server timestamps when present.
            created = body.get("created_at")
            started = body.get("started_at")
            if created and started:
                try:
                    from datetime import datetime

                    c = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
                    s = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
                    queue_wait = max(0.0, (s - c).total_seconds())
                except ValueError:
                    pass
            return body, queue_wait
        time.sleep(interval_s)
    return body, time.perf_counter() - t0


def one_user_job(
    user: dict[str, Any],
    client: ProxyClient,
) -> dict[str, Any]:
    """One concurrent user: POST job (already logged in), poll to completion."""
    payload = {
        "case_id": user["case_id"],
        "report_type": "fingerprint",
        "input_revision_id": user["input_revision_id"],
        "template_version_id": user["template_version_id"],
    }
    code, body, post_s, retry_after = client.post_job(payload)
    row: dict[str, Any] = {
        "username": user["username"],
        "post_http": code,
        "post_s": round(post_s, 4),
        "retry_after": retry_after,
        "error_code": (body.get("error") or {}).get("code") if isinstance(body, dict) else None,
        "job_id": body.get("job_id"),
        "final_status": None,
        "queue_wait_s": None,
        "total_s": None,
        "failure": None,
    }
    if code not in {200, 202} or not body.get("job_id"):
        row["failure"] = f"post_{code}"
        return row
    t0 = time.perf_counter()
    final, queue_wait = poll_until_done(client, body["job_id"])
    row["final_status"] = final.get("status")
    row["queue_wait_s"] = round(queue_wait, 4)
    row["total_s"] = round(time.perf_counter() - t0 + post_s, 4)
    if final.get("status") != "completed":
        row["failure"] = final.get("error_code") or final.get("status") or "not_completed"
    return row


def run_concurrent(users: list[dict[str, Any]], password: str, n: int) -> dict[str, Any]:
    """Run n simultaneous POSTs (logins are sequential to respect rate limits)."""
    selected = users[:n]
    if len(selected) < n:
        raise RuntimeError(f"Need {n} users, have {len(users)}")
    # Login one-by-one first (nginx login rate limit is 5r/m).
    sessions: list[tuple[dict[str, Any], ProxyClient]] = []
    for user in selected:
        client = ProxyClient()
        client.login(user["username"], password)
        sessions.append((user, client))
        time.sleep(1.0)
    wall0 = time.perf_counter()
    rows: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = [
            pool.submit(one_user_job, user, client) for user, client in sessions
        ]
        for fut in as_completed(futures):
            rows.append(fut.result())
    wall = time.perf_counter() - wall0
    posts = [float(r["post_s"]) for r in rows if r.get("post_s") is not None]
    waits = [float(r["queue_wait_s"]) for r in rows if r.get("queue_wait_s") is not None]
    http_codes = sorted({int(r["post_http"]) for r in rows})
    failures = [r for r in rows if r.get("failure")]
    return {
        "n_users": n,
        "wall_s": round(wall, 4),
        "http_codes": http_codes,
        "post_p50_s": percentile_nearest(posts, 50),
        "post_p95_s": percentile_nearest(posts, 95),
        "queue_wait_p50_s": percentile_nearest(waits, 50),
        "queue_wait_p95_s": percentile_nearest(waits, 95),
        "failures": len(failures),
        "rows": rows,
    }


def run_queue_full(
    users: list[dict[str, Any]],
    password: str,
) -> dict[str, Any]:
    """
    Stop worker, enqueue 10 jobs, send one more → expect 503 queue_full.

    Restarts the worker afterward.
    """
    import subprocess

    subprocess.check_call(["docker", "compose", "stop", "worker"], cwd=ROOT.parents[1])
    try:
        # Clear leftover queued jobs so the count is exact.
        subprocess.check_call(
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
                "from apps.generation.models import GenerationJob;"
                "n=GenerationJob.objects.filter(status='queued').update(status='failed', error_code='exp03_clear');"
                "print('cleared', n)",
            ],
            cwd=ROOT.parents[1],
        )
        clients: list[tuple[ProxyClient, dict[str, Any]]] = []
        for user in users[:11]:
            client = ProxyClient()
            client.login(user["username"], password)
            clients.append((client, user))
            time.sleep(1.0)

        accepted = []
        for client, user in clients[:10]:
            payload = {
                "case_id": user["case_id"],
                "report_type": "fingerprint",
                "input_revision_id": user["input_revision_id"],
                "template_version_id": user["template_version_id"],
            }
            code, body, post_s, retry_after = client.post_job(payload)
            accepted.append(
                {
                    "username": user["username"],
                    "post_http": code,
                    "post_s": round(post_s, 4),
                    "job_id": body.get("job_id"),
                    "error_code": (body.get("error") or {}).get("code"),
                    "retry_after": retry_after,
                }
            )

        client, user = clients[10]
        payload = {
            "case_id": user["case_id"],
            "report_type": "fingerprint",
            "input_revision_id": user["input_revision_id"],
            "template_version_id": user["template_version_id"],
        }
        code, body, post_s, retry_after = client.post_job(payload)
        eleventh = {
            "username": user["username"],
            "post_http": code,
            "post_s": round(post_s, 4),
            "error_code": (body.get("error") or {}).get("code"),
            "retry_after": retry_after,
            "body": body,
        }
        return {
            "accepted_http_codes": sorted({r["post_http"] for r in accepted}),
            "accepted_count": sum(1 for r in accepted if r["post_http"] in {200, 202}),
            "eleventh": eleventh,
            "accepted_rows": accepted,
        }
    finally:
        subprocess.check_call(["docker", "compose", "start", "worker"], cwd=ROOT.parents[1])


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write rows to CSV."""
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    """Run load-test scenarios and write results."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--users-json", type=Path, required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--skip-queue-full", action="store_true")
    args = parser.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    users = json.loads(args.users_json.read_text(encoding="utf-8"))

    summary: dict[str, Any] = {"password_source": PASSWORD_ENV_HINT}

    print("Run 1: 5 users")
    r1 = run_concurrent(users, args.password, 5)
    summary["run1_5_users"] = {k: v for k, v in r1.items() if k != "rows"}
    write_csv(RESULTS / "run1_5_users.csv", r1["rows"])
    print(json.dumps(summary["run1_5_users"], indent=2))

    # Let the queue drain before run 2.
    time.sleep(2)
    print("Run 2: 10 users")
    r2 = run_concurrent(users, args.password, 10)
    summary["run2_10_users"] = {k: v for k, v in r2.items() if k != "rows"}
    write_csv(RESULTS / "run2_10_users.csv", r2["rows"])
    print(json.dumps(summary["run2_10_users"], indent=2))

    if not args.skip_queue_full:
        print("Run 3: queue_full")
        # Wait for run-2 jobs to finish so worker stop is clean.
        time.sleep(5)
        r3 = run_queue_full(users, args.password)
        summary["run3_queue_full"] = {
            "accepted_http_codes": r3["accepted_http_codes"],
            "accepted_count": r3["accepted_count"],
            "eleventh_http": r3["eleventh"]["post_http"],
            "eleventh_error_code": r3["eleventh"]["error_code"],
            "eleventh_retry_after": r3["eleventh"]["retry_after"],
            "eleventh_post_s": r3["eleventh"]["post_s"],
        }
        write_csv(RESULTS / "run3_accepted.csv", r3["accepted_rows"])
        (RESULTS / "run3_eleventh.json").write_text(
            json.dumps(r3["eleventh"], indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(summary["run3_queue_full"], indent=2))

    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {RESULTS / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
