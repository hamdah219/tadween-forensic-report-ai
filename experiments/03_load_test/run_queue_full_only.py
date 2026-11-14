#!/usr/bin/env python3
"""Run only Experiment 03 queue-full scenario. Does not change application code."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

from run_load_test import ProxyClient, write_csv

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path(__file__).resolve().parent / "results"


def main() -> int:
    """Stop worker, enqueue 10, send 11th, expect 503 queue_full."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--users-json", type=Path, required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    users = json.loads(args.users_json.read_text(encoding="utf-8"))
    if len(users) < 10:
        raise SystemExit("need at least 10 users in users.json")

    print("stop worker")
    subprocess.check_call(["docker", "compose", "stop", "worker"], cwd=ROOT)
    try:
        print("clear queued")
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
                "n=GenerationJob.objects.filter(status='queued').update("
                "status='failed', error_code='exp03_clear'); print('cleared', n)",
            ],
            cwd=ROOT,
        )

        # Login slowly: nginx login limit is 5r/m.
        print("login 11 users (spaced for rate limit)")
        clients: list[tuple[ProxyClient, dict]] = []
        for i, user in enumerate(users[:10] + [users[0]]):
            # 11th reuses first user/case with a new idempotency key on POST
            client = ProxyClient()
            client.login(user["username"], args.password)
            clients.append((client, user))
            print(f"  logged in {user['username']} ({i+1}/11)")
            if (i + 1) % 4 == 0 and i + 1 < 11:
                print("  waiting 65s for login rate-limit window")
                time.sleep(65)
            else:
                time.sleep(2)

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
            print(f"  accepted {user['username']} http={code}")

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
            "message": (body.get("error") or {}).get("message"),
            "body": body,
        }
        print("eleventh", json.dumps({k: v for k, v in eleventh.items() if k != "body"}))

        RESULTS.mkdir(parents=True, exist_ok=True)
        write_csv(RESULTS / "run3_accepted.csv", accepted)
        (RESULTS / "run3_eleventh.json").write_text(
            json.dumps(eleventh, indent=2) + "\n", encoding="utf-8"
        )
        summary = {
            "accepted_http_codes": sorted({r["post_http"] for r in accepted}),
            "accepted_count": sum(1 for r in accepted if r["post_http"] in {200, 202}),
            "eleventh_http": eleventh["post_http"],
            "eleventh_error_code": eleventh["error_code"],
            "eleventh_retry_after": eleventh["retry_after"],
            "eleventh_post_s": eleventh["post_s"],
        }
        # merge into summary.json with run1/run2 if present
        path = RESULTS / "summary.json"
        existing = {}
        if path.is_file():
            existing = json.loads(path.read_text(encoding="utf-8"))
        existing["run3_queue_full"] = summary
        path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return 0 if code == 503 and eleventh["error_code"] == "queue_full" else 1
    finally:
        print("start worker")
        subprocess.check_call(["docker", "compose", "start", "worker"], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
