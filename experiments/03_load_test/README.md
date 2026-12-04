# Experiment 03 — concurrent load and queue-full

Question: with Celery concurrency 1 and queue limit 10, do concurrent generation creates through the HTTPS proxy complete, and does the 11th waiting job return HTTP 503 `queue_full` with `Retry-After: 30`?

## Setup

```bash
# from repository root; stack up, Ollama optional (template-only jobs still complete)
python3 experiments/03_load_test/setup_users.py
# writes experiments/03_load_test/results/users.json
```

## Commands

```bash
PASS=$(grep '^SEED_PASSWORD=' .env | cut -d= -f2-)
python3 experiments/03_load_test/run_load_test.py \
  --users-json experiments/03_load_test/results/users.json \
  --password "$PASS"

# queue-full only (worker stopped; 10 accepted + 11th rejected)
python3 experiments/03_load_test/run_queue_full_only.py \
  --users-json experiments/03_load_test/results/users.json \
  --password "$PASS"
```

## Results (measured)

### Run 1 — 5 concurrent users (`results/run1_5_users.csv`)

| User | POST HTTP | POST s | Queue wait s | Total s | Final |
|---|---:|---:|---:|---:|---|
| expert_lt_01 | 202 | 0.040 | 0.069 | 4.237 | completed |
| expert_lt_05 | 202 | 0.055 | 4.194 | 7.346 | completed |
| expert_lt_04 | 202 | 0.073 | 7.287 | 10.459 | completed |
| expert_lt_02 | 202 | 0.089 | 10.384 | 13.544 | completed |
| expert_lt_03 | 202 | 0.101 | 13.457 | 17.678 | completed |

Summary: mean POST 0.071 s; mean total 10.653 s; max total 17.678 s; failures 0.

### Run 2 — 10 concurrent users (`results/run2_10_users.csv`)

| User | POST HTTP | POST s | Queue wait s | Total s | Final |
|---|---:|---:|---:|---:|---|
| expert_lt_01 | 202 | 0.040 | 0.134 | 4.275 | completed |
| expert_lt_02 | 202 | 0.057 | 4.232 | 7.395 | completed |
| expert_lt_06 | 202 | 0.071 | 7.311 | 10.481 | completed |
| expert_lt_05 | 202 | 0.086 | 10.411 | 13.591 | completed |
| expert_lt_10 | 202 | 0.098 | 13.507 | 16.694 | completed |
| expert_lt_07 | 202 | 0.112 | 16.597 | 20.844 | completed |
| expert_lt_03 | 202 | 0.125 | 20.731 | 23.957 | completed |
| expert_lt_09 | 202 | 0.136 | 23.832 | 27.056 | completed |
| expert_lt_08 | 202 | 0.149 | 26.922 | 30.177 | completed |
| expert_lt_04 | 202 | 0.164 | 30.028 | 34.323 | completed |

Summary: mean POST 0.104 s; mean total 18.879 s; max total 34.323 s; failures 0. All ten POSTs returned 202 and completed.

### Run 3 — queue full (`results/run3_accepted.csv`, `results/run3_eleventh.json`)

Worker stopped. Ten jobs accepted with HTTP 202. Eleventh POST:

| Metric | Value |
|---|---|
| HTTP | 503 |
| error.code | `queue_full` |
| Retry-After | 30 |
| POST s | 0.014 |

Pass: 10 waiting + 1 more → 503 `queue_full` with `Retry-After: 30`.

### Application latency (computed from existing CSVs, no rerun)

Target (NFR2): application P95 under 3 s with 5 users, excluding model generation.

Source column: `post_s` in `results/run1_5_users.csv` and `results/run2_10_users.csv`. It is the client-side time of one POST through the HTTPS proxy, so it includes proxy and TLS overhead. Model generation is not included: the POST returns 202 before the worker runs.

| Run | Request | n | P50 s | P95 s | Max s | Target | Status |
|---|---|---:|---:|---:|---:|---|---|
| 5 users | POST /api/v1/generation-jobs | 5 | 0.073 | 0.101 | 0.101 | P95 < 3 s | Pass |
| 10 users | POST /api/v1/generation-jobs | 10 | 0.098 | 0.164 | 0.164 | No target at 10 users | — |
| 5 users | GET job-status polls | — | — | — | — | P95 < 3 s | Not measured |
| 10 users | GET job-status polls | — | — | — | — | No target at 10 users | Not measured |
| **5 users, per-request timing run (run4 files)** | POST /api/v1/generation-jobs | 5 | 0.126 | 0.148 | 0.148 | P95 < 3 s | Pass |
| **5 users, per-request timing run (run4 files)** | GET job-status polls | 70 | 0.027 | 0.053 | 0.082 | P95 < 3 s | Pass |

Method: nearest-rank percentiles. With n = 5 or 10, P95 equals the maximum. `results/summary.json` reports `post_s_p95` 0.089 / 0.149 with a different index method. The values above are the conservative ones.

Run 1 (first four rows): GET polls were not timed per request. `run_load_test.py` records only `queue_wait_s` (time until the job started) and `total_s` (POST plus the whole poll loop). Both include queue wait and model generation, so they are not request response times.

Run 2 (last two rows): additional 5-user run with `run_per_request_timing.py`. Same settings as run 1 (5 users, one login per user with the session reused, 1 s poll interval, 300 s poll timeout). Every POST and every GET poll is timed on the client through the HTTPS proxy. All 5 POSTs returned 202, all 70 GETs returned 200, and all 5 jobs completed (8 to 20 polls each; load phase 19.8 s). Raw rows: `results/run4_5_users_per_request.csv`; summary: `results/run4_5_users_per_request_summary.json`; log: `results/run4_5_users_per_request_log.txt`. With run 2, NFR2 passes for both POST and GET at 5 users.

```bash
PASS=$(grep '^SEED_PASSWORD=' .env | cut -d= -f2-)
cd experiments/03_load_test
python3 run_per_request_timing.py --users-json results/users.json --password "$PASS"
```

Aggregate: `results/summary.json`.
