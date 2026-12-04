#!/usr/bin/env python3
"""
Experiment 08 post-run checks and summary.

- Exports the run's jobs from postgres (status, error code, model, prompt, timings).
- Saves the worker log for the run window and counts crash markers, so an
  invalid_output caused by an unexpected exception is counted as a system failure.
- Tests from inside web and worker whether a public HTTPS site is reachable
  (plus a host control request).
- Writes results/summary.json with job outcomes, max memory per container,
  restarts/OOM, /health results, and every remote address seen per process.
Does not change application code.
"""

from __future__ import annotations

import csv
import json
import logging
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
PUBLIC_URL = "https://www.example.com"
CRASH_PATTERNS = ["unexpected error for job", "WorkerLostError", "Traceback"]
UNITS = {"B": 1, "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "kB": 1000, "MB": 1000**2}

LOG = logging.getLogger("exp08_post")


def run_cmd(args: list[str], timeout: float = 60.0) -> tuple[int, str]:
    """Run a command and return exit code and combined output."""
    try:
        proc = subprocess.run(
            args, cwd=ROOT, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"


def read_csv(name: str) -> list[dict[str, str]]:
    """Read a results CSV into dict rows."""
    path = RESULTS / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def export_jobs_db(job_ids: list[str]) -> list[dict[str, Any]]:
    """Export the run's generation jobs from postgres to results/jobs_db.csv."""
    code = f"""
import json
from apps.generation.models import GenerationJob
ids = {json.dumps([j for j in job_ids if j])}
for j in GenerationJob.objects.filter(pk__in=ids).select_related('report_version'):
    rv = getattr(j, 'report_version', None)
    print('JOB', json.dumps({{
        'job_id': str(j.id), 'status': j.status, 'error_code': j.error_code,
        'model': j.model, 'prompt_version': j.prompt_version,
        'template_version_id': j.template_version_id,
        'prompt_eval_count': j.prompt_eval_count, 'eval_count': j.eval_count,
        'total_duration_ms': j.total_duration_ms,
        'created_at': j.created_at.isoformat() if j.created_at else None,
        'started_at': j.started_at.isoformat() if j.started_at else None,
        'finished_at': j.finished_at.isoformat() if j.finished_at else None,
        'report_source': getattr(rv, 'source', None),
    }}))
"""
    _, out = run_cmd(
        ["docker", "compose", "exec", "-T", "web", "python", "manage.py", "shell", "-c", code]
    )
    rows = [json.loads(line[4:]) for line in out.splitlines() if line.startswith("JOB ")]
    if rows:
        with (RESULTS / "jobs_db.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    return rows


def worker_log_check(since: str, job_ids: list[str]) -> dict[str, Any]:
    """Save the worker log for the run window and count crash markers."""
    _, out = run_cmd(["docker", "compose", "logs", "worker", "--no-color", "--since", since], 120)
    (RESULTS / "worker_log.txt").write_text(out, encoding="utf-8")
    crashed = sorted({j for j in job_ids if j and re.search(rf"unexpected error for job {j}", out)})
    return {
        "markers": {p: out.count(p) for p in CRASH_PATTERNS},
        "crashed_job_ids": crashed,
    }


def internet_check() -> dict[str, Any]:
    """Try a short HTTPS request to a public site from web, worker, and the host."""
    curl = ["curl", "-sS", "-m", "10", "-o", "/dev/null", "-w", "%{http_code} %{remote_ip}"]
    checks = {
        "web": ["docker", "compose", "exec", "-T", "web", *curl, PUBLIC_URL],
        "worker": ["docker", "compose", "exec", "-T", "worker", *curl, PUBLIC_URL],
        "host_control": [*curl, PUBLIC_URL],
    }
    results = {}
    lines = []
    for name, cmd in checks.items():
        code, out = run_cmd(cmd, 30)
        results[name] = {"exit_code": code, "output": out.strip()}
        lines.append(f"{name}: exit={code} output={out.strip()!r}")
    (RESULTS / "internet_check.txt").write_text(
        f"URL {PUBLIC_URL}\n" + "\n".join(lines) + "\n", encoding="utf-8"
    )
    return results


def to_bytes(text: str) -> float:
    """Convert a docker stats size such as '123.4MiB' to bytes."""
    match = re.match(r"([\d.]+)\s*([A-Za-z]+)", text.strip())
    if not match:
        return 0.0
    return float(match.group(1)) * UNITS.get(match.group(2), 1)


def memory_summary() -> dict[str, dict[str, Any]]:
    """Return max memory and limit per container from docker_stats.csv."""
    best: dict[str, dict[str, Any]] = {}
    for row in read_csv("docker_stats.csv"):
        used, _, limit = row["mem_usage"].partition("/")
        value = to_bytes(used)
        name = row["container"]
        if name not in best or value > best[name]["max_bytes"]:
            best[name] = {
                "max_bytes": value,
                "max_mib": round(value / 1024**2, 1),
                "limit": limit.strip(),
                "max_perc": row["mem_perc"],
                "at": row["ts"],
            }
    return best


def state_summary() -> dict[str, Any]:
    """Return restart-count changes, OOM flags, and non-running samples per container."""
    rows = read_csv("container_state.csv")
    per: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        per[row["container"]].append(row)
    out = {}
    for name, samples in per.items():
        counts = [int(s["restart_count"] or 0) for s in samples]
        out[name] = {
            "samples": len(samples),
            "restart_count_first": counts[0],
            "restart_count_last": counts[-1],
            "started_at_values": sorted({s["started_at"] for s in samples}),
            "oom_killed_any": any(s["oom_killed"] == "true" for s in samples),
            "statuses": sorted({s["status"] for s in samples}),
            "health_values": sorted({s["health"] for s in samples if s["health"]}),
        }
    return out


def egress_summary() -> dict[str, Any]:
    """Return every remote address seen per process, and non-loopback listeners."""
    remotes: dict[str, dict[str, Any]] = {}
    listeners: set[str] = set()
    samples = set()
    for row in read_csv("egress_connections.csv"):
        samples.add(row["ts"])
        if row["remote"]:
            key = f"{row['command']}|{row['remote']}"
            item = remotes.setdefault(
                key,
                {
                    "command": row["command"],
                    "remote": row["remote"],
                    "proto": row["proto"],
                    "first_seen": row["ts"],
                    "samples": 0,
                },
            )
            item["samples"] += 1
        else:
            listeners.add(f"{row['command']} {row['proto']} {row['name']} {row['state']}")
    raw = (RESULTS / "egress_lsof_raw.txt").read_text(encoding="utf-8")
    return {
        "lsof_samples": raw.count("### "),
        "samples_with_non_loopback_rows": len(samples),
        "remote_addresses": sorted(remotes.values(), key=lambda r: r["first_seen"]),
        "non_loopback_listeners": sorted(listeners),
    }


def main() -> int:
    """Run all post checks and write results/summary.json."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    jobs_summary = json.loads((RESULTS / "jobs_summary.json").read_text(encoding="utf-8"))
    job_ids = jobs_summary["job_ids"]
    jobs = read_csv("jobs.csv")
    db_rows = export_jobs_db(job_ids)
    worker = worker_log_check(jobs_summary["started_at"], job_ids)
    outcomes = defaultdict(int)
    for row in jobs:
        outcome = row["outcome"]
        if row["job_id"] in worker["crashed_job_ids"]:
            outcome = "system_failure"
        outcomes[outcome] += 1
    health = read_csv("health.csv")
    summary = {
        "window": {k: jobs_summary[k] for k in ("started_at", "ended_at", "elapsed_s")},
        "jobs_total": len(jobs),
        "outcomes_after_log_check": dict(outcomes),
        "ended_without_system_failure": outcomes["completed"] + outcomes["validator_failed"],
        "validator_pass_rate": round(outcomes["completed"] / len(jobs), 4) if jobs else None,
        "error_codes": jobs_summary["error_codes"],
        "models_in_db": sorted({str(r["model"]) for r in db_rows}),
        "prompt_versions_in_db": sorted({str(r["prompt_version"]) for r in db_rows}),
        "report_sources_in_db": sorted({str(r["report_source"]) for r in db_rows}),
        "db_rows": len(db_rows),
        "db_status_counts": {
            s: sum(1 for r in db_rows if r["status"] == s) for s in {r["status"] for r in db_rows}
        },
        "worker_log": worker,
        "health": {
            "samples": len(health),
            "non_200": [h for h in health if h["http_code"] != "200"],
            "max_time_s": max((float(h["time_s"] or 0) for h in health), default=None),
        },
        "memory_max": memory_summary(),
        "containers": state_summary(),
        "egress": egress_summary(),
        "internet_check": internet_check(),
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    LOG.info("wrote %s", RESULTS / "summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
