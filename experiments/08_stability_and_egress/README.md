# Experiment 08 — 30-minute stability and outbound-connection check

Question: during a 30-minute run with AI drafting on, do at least 35 of 36 generation jobs end without a system failure (no crash, no lost work, no OOM), and which non-loopback network connections do the Ollama and Docker Desktop processes open?

Targets:
- NFR-3: at least 35 of 36 jobs end as `completed` or `failed` with a validator code (`invented_fact`, `critical_content_missing`, `invalid_output`); no container crash/restart/OOM; no lost jobs.
- NFR-1: list every remote address seen from Ollama and Docker Desktop during the run; also test whether `web` and `worker` can reach a public HTTPS site. This checks connections, not packet contents.

## Setup

```bash
# from repository root; stack up and healthy; native Ollama running
docker compose ps
curl -sk -o /dev/null -w "%{http_code}\n" https://localhost/health
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:11434/api/tags

python3 experiments/08_stability_and_egress/setup_cases.py
# writes experiments/08_stability_and_egress/results/cases.json
# (FP-STAB-D01..D04 from data/eval_cases/fingerprint/v1/dev FP-D01..D04)
```

`run_exp08.sh` sets `AI_DRAFTING_ENABLED=true` for the run, recreates `web` and `worker`, then restores the previous `.env` value on exit. This run's previous value was `true` (`results/ai_flag_restore.txt`).

## Commands

```bash
# background run under caffeinate (Mac does not sleep)
nohup bash experiments/08_stability_and_egress/run_exp08.sh \
  > experiments/08_stability_and_egress/results/nohup.out 2>&1 &

# progress
cat experiments/08_stability_and_egress/results/status.json
tail -f experiments/08_stability_and_egress/results/run.log
# finished when results/DONE exists
```

Job loop: log in once as seeded `expert1` through the HTTPS proxy (session reused), submit one generation job every 50 s for 36 jobs (~30 minutes), poll each to its end. Monitor every 60 s: `docker stats`, restart/OOM state, `/health`, Ollama RSS. Egress every 10 s: `lsof -nP -i` for Ollama and Docker Desktop processes.

## Results (measured)

Window: **2026-12-04T08:28:19Z** to **08:57:37Z** (elapsed **1757.7 s**). Model `qwen3:8b`, prompt `fingerprint/v2`, report source `ai_draft` for all 36 jobs in postgres.

### Part 1 — stability (NFR-3)

| Metric | Measured |
|---|---|
| Jobs submitted | 36 |
| POST HTTP | 202 × 36 |
| Final status | completed × 36 |
| System failures (timeout, unavailable, crash, 5xx, lost) | **0** |
| Ended without system failure | **36 / 36** |
| Validator failures | 0 |
| Validator pass rate (completed / 36) | **100%** |
| Job total time (submit→terminal) | min 5.186 s; median 6.749 s; max 7.301 s |
| `/health` samples | 31; all HTTP 200; max 0.03864 s |
| Restart count change | 0 on every `forensic-report-ai-*` container |
| OOMKilled | false on every sampled container |
| Native Ollama RSS max | **6504.8 MiB** (100 samples) |

Max memory during the run (`docker stats`, Compose project containers):

| Container | Max memory | Limit | Max % |
|---|---:|---|---:|
| mlflow | 1527.8 MiB | 1.5 GiB | 99.47% |
| grafana | 252.1 MiB | 256 MiB | 98.47% |
| worker | 184.0 MiB | 512 MiB | 35.93% |
| prometheus | 164.2 MiB | 512 MiB | 32.07% |
| web | 117.4 MiB | 1 GiB | 11.46% |
| postgres | 30.8 MiB | 1 GiB | 3.01% |
| proxy | 28.4 MiB | 128 MiB | 22.20% |
| redis | 18.4 MiB | 256 MiB | 7.18% |

`docker stats` also showed leftover `02_end_to_end_job-*` containers (not part of this Compose project). They were not restarted and were not OOM-killed. Raw rows: `results/docker_stats.csv`.

**Target:** ≥ 35 of 36 jobs end without a system failure, no crash, no lost work. **Pass** (36/36 completed; 0 restarts; 0 OOMKilled).

### Part 2 — outbound connections (NFR-1)

`lsof` samples: **176** (every 10 s). Every remote address seen (non-loopback):

| Process | Remote | Reverse DNS | Proto | Samples seen |
|---|---|---|---|---:|
| `com.docker.backend` | 184.196.61.15:443 | ec2-184-196-61-15.compute-1.amazonaws.com | TCP | 6 |
| `com.docker.backend` | 34.120.177.193:443 | 193.177.120.34.bc.googleusercontent.com | TCP | 27 |
| `Ollama` | 34.36.133.15:443 | 15.133.36.34.bc.googleusercontent.com | TCP | 9 |
| `Ollama` | 20.233.83.145:443 | no reverse DNS | TCP | 4 |
| `Ollama` | 185.199.111.133:443 | cdn-185-199-111-133.github.com | TCP | 9 |

Non-loopback listeners: `com.docker.backend` on `*:80` and `*:443` (published proxy ports). Raw: `results/egress_connections.csv`, `results/egress_lsof_raw.txt`.

HTTPS reachability after the run (`curl -m 10 https://www.example.com`):

| From | Result |
|---|---|
| `web` container | **Failed**: exit 6, `Could not resolve host: www.example.com` |
| `worker` container | **Succeeded**: HTTP 200, remote IP 172.66.147.243 |
| Host (control) | **Succeeded**: HTTP 200, remote IP 104.20.23.154 |

Evidence: `results/internet_check.txt`.

## Observations

- All 36 drafts used the AI path (`report_source=ai_draft`, model `qwen3:8b`). The jobs reused development findings (FP-D01..D04), so the 100% validator pass shows stability, not AI quality (held-out remains 20%).
- `mlflow` and `grafana` peaked at 99.5% and 98.5% of their memory limits (measured 99.47% and 98.47%) without being killed.
- The worker container can open outbound HTTPS to the public internet. The web container could not resolve the test hostname in this check. Packet contents were not inspected.
- `results/worker_log.txt` is empty: `docker compose logs --since <iso>` returned no lines for this window. Crash markers were therefore counted as 0 from an empty log; job outcomes still come from the client CSV and postgres export.

## Limitations

- The egress check records process network connections (`lsof`), not packet contents. It cannot prove that no case data left the host; it only lists remote endpoints that were open.
- Container internet reachability uses one short HTTPS request to `https://www.example.com` from inside `web` and `worker` (plus a host control). Failure to connect is evidence of isolation for that path; success means outbound HTTPS is possible from that container.
- Application response times here are end-to-end job totals (submit through poll), not the NFR-2 application P95 metric from Experiment 03.
- Validator failures would count as “ended without system failure” for the reliability target; the validator pass rate is reported separately.
- `docker stats` includes any container on the Docker engine, including leftover experiment containers outside this Compose project.
