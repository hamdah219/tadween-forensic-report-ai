#!/usr/bin/env python3
"""
Experiment 08: 30-minute stability run (NFR-3) and outbound-connection check (NFR-1).

Three threads run at the same time:
- jobs: one login as a seeded expert through the proxy, then one generation job
  every 50 s (36 jobs), each polled to its end in its own thread;
- monitor: every 60 s, docker stats, container restart/OOM state, /health,
  and native Ollama memory;
- egress: every 10 s, lsof -nP -i for the ollama and Docker Desktop processes.

Raw outputs go to results/. Progress is in results/status.json and results/run.log.
Does not change application code.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
sys.path.insert(0, str(ROOT / "experiments" / "03_load_test"))
from run_load_test import ProxyClient  # noqa: E402

LOG = logging.getLogger("exp08")

EXPERT = "expert1"
N_JOBS = 36
JOB_INTERVAL_S = 50.0
POLL_INTERVAL_S = 1.0
POLL_TIMEOUT_S = 400.0
MONITOR_INTERVAL_S = 60.0
EGRESS_INTERVAL_S = 10.0
TERMINAL = {"completed", "failed", "superseded"}
VALIDATOR_CODES = {"invented_fact", "critical_content_missing", "invalid_output"}
PROCESS_PATTERN = re.compile(
    r"Ollama|ollama|llama-server|com\.docker\.|Docker Desktop|Virtualization\.VirtualMachine"
)
LOOPBACK = re.compile(r"^(127\.|\[::1\]|::1|localhost)")


def now_iso() -> str:
    """Return the current UTC time as ISO 8601."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def run_cmd(args: list[str], timeout: float = 30.0) -> tuple[int, str]:
    """Run a command and return exit code and combined output."""
    try:
        proc = subprocess.run(
            args, cwd=ROOT, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"


class CsvLog:
    """Thread-safe append-only CSV writer with a fixed header."""

    def __init__(self, path: Path, fields: list[str]) -> None:
        """Create the file and write the header."""
        self.path = path
        self.fields = fields
        self.lock = threading.Lock()
        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.DictWriter(handle, fieldnames=fields).writeheader()

    def write(self, row: dict[str, Any]) -> None:
        """Append one row."""
        with self.lock, self.path.open("a", encoding="utf-8", newline="") as handle:
            csv.DictWriter(handle, fieldnames=self.fields, extrasaction="ignore").writerow(row)


JOB_FIELDS = [
    "job_no",
    "case_number",
    "submitted_at",
    "post_http",
    "post_s",
    "job_id",
    "polls",
    "poll_http_codes",
    "final_status",
    "error_code",
    "model",
    "prompt",
    "total_s",
    "outcome",
]


def classify(row: dict[str, Any]) -> str:
    """Classify a job as completed, validator_failed, or system_failure."""
    if row["post_http"] != 202:
        return "system_failure"
    if any(code >= 500 for code in row["_poll_codes"]):
        return "system_failure"
    if row["final_status"] == "completed":
        return "completed"
    if row["final_status"] == "failed" and row["error_code"] in VALIDATOR_CODES:
        return "validator_failed"
    return "system_failure"


class Experiment:
    """Holds shared state for the job, monitor, and egress threads."""

    def __init__(self, cases: list[dict[str, Any]], password: str) -> None:
        """Open result files and prepare shared state."""
        self.cases = cases
        self.password = password
        self.stop = threading.Event()
        self.started = time.monotonic()
        self.started_at = now_iso()
        self.jobs: list[dict[str, Any]] = []
        self.jobs_lock = threading.Lock()
        self.http_lock = threading.Lock()
        self.job_log = CsvLog(RESULTS / "jobs.csv", JOB_FIELDS)
        self.stats_log = CsvLog(
            RESULTS / "docker_stats.csv",
            ["ts", "container", "mem_usage", "mem_perc", "cpu_perc"],
        )
        self.state_log = CsvLog(
            RESULTS / "container_state.csv",
            ["ts", "container", "restart_count", "oom_killed", "started_at", "status", "health"],
        )
        self.health_log = CsvLog(RESULTS / "health.csv", ["ts", "http_code", "time_s"])
        self.ollama_log = CsvLog(RESULTS / "ollama_rss.csv", ["ts", "pid", "command", "rss_kb"])
        self.egress_log = CsvLog(
            RESULTS / "egress_connections.csv",
            ["ts", "pid", "command", "proto", "name", "remote", "state"],
        )
        self.egress_raw = (RESULTS / "egress_lsof_raw.txt").open("w", encoding="utf-8")

    def elapsed(self) -> float:
        """Seconds since the experiment started."""
        return time.monotonic() - self.started

    def write_status(self, phase: str) -> None:
        """Write a small progress file."""
        with self.jobs_lock:
            done = [j for j in self.jobs if j.get("outcome")]
            status = {
                "phase": phase,
                "started_at": self.started_at,
                "elapsed_s": round(self.elapsed(), 1),
                "jobs_submitted": len(self.jobs),
                "jobs_finished": len(done),
                "outcomes": {
                    k: sum(1 for j in done if j["outcome"] == k)
                    for k in ("completed", "validator_failed", "system_failure")
                },
            }
        (RESULTS / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")

    # ---- jobs -------------------------------------------------------------

    def run_one_job(self, client: ProxyClient, job_no: int, case: dict[str, Any]) -> None:
        """Submit one job, poll it to the end, and log the row."""
        row: dict[str, Any] = {
            "job_no": job_no,
            "case_number": case["case_number"],
            "submitted_at": now_iso(),
            "_poll_codes": [],
        }
        with self.jobs_lock:
            self.jobs.append(row)
        t0 = time.perf_counter()
        try:
            with self.http_lock:
                code, body, post_s, _ = client.post_job(
                    {
                        "case_id": case["case_id"],
                        "report_type": "fingerprint",
                        "input_revision_id": case["input_revision_id"],
                        "template_version_id": case["template_version_id"],
                    }
                )
        except Exception as exc:  # network error counts as a system failure
            LOG.error("job %d POST error: %s", job_no, exc)
            code, body, post_s = 0, {"error": {"code": f"client_error:{exc}"}}, 0.0
        row.update(post_http=code, post_s=round(post_s, 4), job_id=body.get("job_id"))
        final: dict[str, Any] = body
        if code == 202 and row["job_id"]:
            final = self.poll(client, row)
        row["final_status"] = final.get("status") or ("lost" if code == 202 else None)
        err = final.get("error") if isinstance(final.get("error"), dict) else {}
        row["error_code"] = err.get("code") or final.get("error_code")
        versions = final.get("versions") or {}
        row["model"] = versions.get("model")
        row["prompt"] = versions.get("prompt")
        row["total_s"] = round(time.perf_counter() - t0, 3)
        row["poll_http_codes"] = ";".join(
            f"{c}x{row['_poll_codes'].count(c)}" for c in sorted(set(row["_poll_codes"]))
        )
        row["outcome"] = classify(row)
        self.job_log.write(row)
        LOG.info(
            "job %02d %s post=%s final=%s error=%s total=%.1fs outcome=%s",
            job_no,
            case["case_number"],
            code,
            row["final_status"],
            row["error_code"],
            row["total_s"],
            row["outcome"],
        )
        self.write_status("running")

    def poll(self, client: ProxyClient, row: dict[str, Any]) -> dict[str, Any]:
        """Poll a job until it reaches a terminal status or the poll timeout."""
        start = time.perf_counter()
        polls = 0
        body: dict[str, Any] = {}
        while time.perf_counter() - start < POLL_TIMEOUT_S:
            polls += 1
            try:
                with self.http_lock:
                    code, body = client.get_job(row["job_id"])
            except Exception as exc:
                LOG.warning("job %s poll error: %s", row["job_id"], exc)
                code, body = 0, {}
            row["_poll_codes"].append(code)
            if str(body.get("status") or "") in TERMINAL:
                row["polls"] = polls
                return body
            time.sleep(POLL_INTERVAL_S)
        row["polls"] = polls
        LOG.error("job %s not terminal after %.0f s (lost)", row["job_id"], POLL_TIMEOUT_S)
        return {"status": "lost"}

    def job_loop(self) -> None:
        """Log in once, then submit N_JOBS jobs at a fixed interval."""
        client = ProxyClient()
        client.login(EXPERT, self.password)
        LOG.info("logged in as %s (session reused for all jobs)", EXPERT)
        threads: list[threading.Thread] = []
        loop0 = time.monotonic()
        for i in range(N_JOBS):
            target = loop0 + i * JOB_INTERVAL_S
            time.sleep(max(0.0, target - time.monotonic()))
            case = self.cases[i % len(self.cases)]
            t = threading.Thread(target=self.run_one_job, args=(client, i + 1, case), daemon=True)
            t.start()
            threads.append(t)
        for t in threads:
            t.join()
        LOG.info("all %d jobs finished", N_JOBS)

    # ---- monitor ----------------------------------------------------------

    def monitor_once(self) -> None:
        """Record docker stats, container state, /health, and Ollama memory once."""
        ts = now_iso()
        _, out = run_cmd(["docker", "stats", "--no-stream", "--format", "{{json .}}"], 60)
        for line in out.splitlines():
            try:
                s = json.loads(line)
            except json.JSONDecodeError:
                continue
            self.stats_log.write(
                {
                    "ts": ts,
                    "container": s.get("Name"),
                    "mem_usage": s.get("MemUsage"),
                    "mem_perc": s.get("MemPerc"),
                    "cpu_perc": s.get("CPUPerc"),
                }
            )
        _, ids = run_cmd(["docker", "compose", "ps", "-a", "-q"])
        fmt = (
            "{{.Name}}|{{.RestartCount}}|{{.State.OOMKilled}}|{{.State.StartedAt}}|"
            "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}"
        )
        _, out = run_cmd(["docker", "inspect", "--format", fmt, *ids.split()])
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) == 6:
                self.state_log.write(
                    dict(
                        zip(
                            [
                                "container",
                                "restart_count",
                                "oom_killed",
                                "started_at",
                                "status",
                                "health",
                            ],
                            [parts[0].lstrip("/"), *parts[1:]],
                            strict=True,
                        ),
                        ts=ts,
                    )
                )
        _, out = run_cmd(
            [
                "curl",
                "-sk",
                "-o",
                "/dev/null",
                "-m",
                "10",
                "-w",
                "%{http_code} %{time_total}",
                "https://localhost/health",
            ]
        )
        code, _, secs = out.strip().partition(" ")
        self.health_log.write({"ts": ts, "http_code": code, "time_s": secs})
        _, out = run_cmd(["ps", "-axo", "pid=,rss=,comm="])
        for line in out.splitlines():
            parts = line.split(None, 2)
            if len(parts) == 3 and re.search(r"Ollama|ollama|llama-server", parts[2]):
                self.ollama_log.write(
                    {"ts": ts, "pid": parts[0], "command": parts[2], "rss_kb": parts[1]}
                )

    def monitor_loop(self) -> None:
        """Run monitor_once every MONITOR_INTERVAL_S until stopped."""
        while not self.stop.is_set():
            t0 = time.monotonic()
            self.monitor_once()
            self.stop.wait(max(0.0, MONITOR_INTERVAL_S - (time.monotonic() - t0)))
        self.monitor_once()

    # ---- egress -----------------------------------------------------------

    def target_pids(self) -> dict[str, str]:
        """Return pid → command for the Ollama and Docker Desktop processes."""
        _, out = run_cmd(["ps", "-axo", "pid=,comm="])
        pids = {}
        for line in out.splitlines():
            pid, _, comm = line.strip().partition(" ")
            if PROCESS_PATTERN.search(comm):
                pids[pid] = comm.strip()
        return pids

    def egress_once(self) -> None:
        """Record all non-loopback sockets of the target processes once."""
        ts = now_iso()
        pids = self.target_pids()
        if not pids:
            self.egress_raw.write(f"### {ts} pids=\n")
            self.egress_raw.flush()
            return
        _, out = run_cmd(["lsof", "-nP", "+c", "0", "-i", "-a", "-p", ",".join(pids)], 30)
        self.egress_raw.write(f"### {ts} pids={','.join(sorted(pids))}\n")
        for line in out.splitlines()[1:]:
            cols = line.split()
            if len(cols) < 9:
                continue
            name_idx = next((i for i, c in enumerate(cols) if c in {"TCP", "UDP"}), None)
            if name_idx is None:
                continue
            proto = cols[name_idx]
            name = cols[name_idx + 1]
            state = cols[name_idx + 2].strip("()") if len(cols) > name_idx + 2 else ""
            local, _, remote = name.partition("->")
            local_host = local.rsplit(":", 1)[0]
            if LOOPBACK.match(local_host) and (not remote or LOOPBACK.match(remote)):
                continue
            if remote and LOOPBACK.match(remote):
                continue
            self.egress_raw.write(line + "\n")
            pid = cols[1] if cols[1].isdigit() else ""
            self.egress_log.write(
                {
                    "ts": ts,
                    "pid": pid,
                    "command": pids.get(pid, cols[0]),
                    "proto": proto,
                    "name": name,
                    "remote": remote,
                    "state": state,
                }
            )
        self.egress_raw.flush()

    def egress_loop(self) -> None:
        """Run egress_once every EGRESS_INTERVAL_S until stopped."""
        while not self.stop.is_set():
            t0 = time.monotonic()
            self.egress_once()
            self.stop.wait(max(0.0, EGRESS_INTERVAL_S - (time.monotonic() - t0)))


def load_seed_password() -> str:
    """Read SEED_PASSWORD from .env without logging it."""
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("SEED_PASSWORD="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("SEED_PASSWORD missing from .env")


def main() -> int:
    """Run the three threads and write the summary."""
    argparse.ArgumentParser(description=__doc__).parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(RESULTS / "run.log"),
            logging.StreamHandler(),
        ],
    )
    cases = json.loads((RESULTS / "cases.json").read_text(encoding="utf-8"))
    exp = Experiment(cases, load_seed_password())
    exp.write_status("starting")
    LOG.info("Experiment 08 start %s", exp.started_at)
    monitor = threading.Thread(target=exp.monitor_loop, daemon=True)
    egress = threading.Thread(target=exp.egress_loop, daemon=True)
    monitor.start()
    egress.start()
    try:
        exp.job_loop()
    finally:
        exp.stop.set()
        monitor.join(timeout=120)
        egress.join(timeout=60)
        exp.egress_raw.close()
    ended_at = now_iso()
    with exp.jobs_lock:
        rows = list(exp.jobs)
    summary = {
        "started_at": exp.started_at,
        "ended_at": ended_at,
        "elapsed_s": round(exp.elapsed(), 1),
        "jobs": len(rows),
        "outcomes": {
            k: sum(1 for r in rows if r.get("outcome") == k)
            for k in ("completed", "validator_failed", "system_failure")
        },
        "error_codes": {
            c: sum(1 for r in rows if r.get("error_code") == c)
            for c in sorted({r.get("error_code") for r in rows if r.get("error_code")})
        },
        "job_ids": [r.get("job_id") for r in rows],
    }
    (RESULTS / "jobs_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    exp.write_status("jobs_done")
    LOG.info("summary %s", json.dumps({k: v for k, v in summary.items() if k != "job_ids"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
