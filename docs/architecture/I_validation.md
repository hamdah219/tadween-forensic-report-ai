# I. Architecture validation

Both experiments have been run on this Mac. Details are in `experiments/README.md`. Measured numbers come from those runs. The 120 s P90 figure and the production GPU figures are targets or estimates. They are not measurements from these tests.

## Summary of both experiments

| Experiment | Question | Result | Design impact |
|---|---|---|---|
| 01 | Can both candidate models run on this Mac with the locked settings, and how much memory and time do they use? | Both ran at 100% GPU. The longest wall-clock time was 10.32 s. Mistral's warm drafts added a microscope. | The character limit is 14413. `keep_alive` is 30 minutes. Validators must flag invented terms. No champion is chosen from this run. |
| 02 | Does a generation job pass end to end, and do the failure paths behave as designed? | `worker` reached native Ollama. The completed row took 3.922239 s. The idempotent POST took 0.011580 s. Timeout and unavailable stored the right codes and kept the findings. `web` (internal network only) could not resolve the host, and its published port was not exposed. | `host_access` is required. The `OLLAMA_HOST` fallback was not needed. A retry must write a log line and increment `ollama_retry_total`. Validators and fixed conclusion phrases stay required. |

## Experiment 01 — `01_ollama_smoke_test`

### Experiment 01 — Question

Can both candidate models run on this Mac, with native Ollama on the Metal GPU, using the locked settings? How much memory and time do they use?

### Experiment 01 — Setup

- Hardware: MacBook Pro, Apple M4 Max, 32 GPU cores, Metal 3, 36 GB unified memory. `system_profiler` reports Metal 3. It does not report a separate GPU driver version.
- Ollama: 0.40.6, native on macOS. `web` and `worker` were not used.
- Models: `mistral:7b-instruct-v0.3-q4_K_M` (ID `6577803aa9a0`, file size 4.4 GB, Q4_K_M) and `qwen3:8b` (ID `500a1f067a9f`, file size 5.2 GB, Q4_K_M). Qwen requests set `think: false`.
- Settings: `num_ctx` 8192, `num_predict` 1024, `temperature` 0.2, timeout 180 s, `keep_alive` 30 minutes. Seeds 1, 2, and 3 on the warm short drafts.
- Case: one fictional smoke-test case with lifts FP-SMK-01 and FP-SMK-02. This is not one of the 12 evaluation cases.

### Experiment 01 — Commands

```
ollama pull mistral:7b-instruct-v0.3-q4_K_M
ollama pull qwen3:8b
ollama --version
ollama list
ollama show mistral:7b-instruct-v0.3-q4_K_M
ollama show qwen3:8b
system_profiler SPDisplaysDataType SPHardwareDataType
uv run --python 3.12 --with requests experiments/01_ollama_smoke_test/run.py
```

The script called `POST http://localhost:11434/api/generate` with `stream: false`. It ran `ollama stop` before each cold start and `ollama ps` after each recorded request.

### Experiment 01 — Measured results

`ollama ps` reported `100% GPU` and context 8192 on every request. Total seconds are the API `total_duration` field divided by 1e9. Load seconds are `load_duration` divided by 1e9. The raw nanoseconds are in `experiments/01_ollama_smoke_test/results/summary.csv`.

| Model | Run | Seed | Wall s | Total s | Load s | Prompt tokens | Output tokens | Tokens/s | Loaded size |
|---|---|---|---|---|---|---|---|---|---|
| mistral:7b-instruct-v0.3-q4_K_M | cold | 1 | 5.115 | 5.106 | 2.533465 | 223 | 160 | 74.0290 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 1 | 2.206 | 2.202 | 0.000622 | 223 | 160 | 73.2651 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 2 | 2.202 | 2.199 | 0.000549 | 223 | 160 | 73.3667 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 3 | 2.118 | 2.114 | 0.000593 | 223 | 152 | 72.5365 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | long | 1 | 8.054 | 8.043 | 0.000833 | 3913 | 136 | 65.4921 | 5.6 GB |
| qwen3:8b | cold | 1 | 3.553 | 3.550 | 1.276820 | 202 | 122 | 63.5054 | 5.8 GB |
| qwen3:8b | warm | 1 | 1.943 | 1.940 | 0.000515 | 202 | 122 | 63.5144 | 5.8 GB |
| qwen3:8b | warm | 2 | 1.936 | 1.933 | 0.000517 | 202 | 122 | 63.8141 | 5.8 GB |
| qwen3:8b | warm | 3 | 1.940 | 1.937 | 0.000543 | 202 | 122 | 63.6441 | 5.8 GB |
| qwen3:8b | long | 1 | 10.32 | 10.316 | 0.000449 | 3488 | 263 | 57.0617 | 5.8 GB |

The findings text alone measured 3801 tokens on Mistral and 3391 tokens on Qwen. That text is 15218 characters. The full long prompts measured 3913 tokens (Mistral) and 3488 tokens (Qwen).

### Experiment 01 — Observations

- Both models ran at 100% GPU. The loaded size was 5.6 GB for Mistral and 5.8 GB for Qwen.
- Warm wall-clock times were 2.118 s to 2.206 s for Mistral and 1.936 s to 1.943 s for Qwen. That is about 2 s. Long-input wall-clock time was 8.054 s for Mistral and 10.32 s for Qwen. The longest measured run was 10.32 s. The 120 s P90 figure is a target. The 180 s timeout is a limit. Every measured run was under both.
- Cold-start load time was 2.533 s for Mistral and 1.277 s for Qwen.
- Mistral's three warm drafts each added a microscope that was not in the input. That is an invented fact. The limitation stayed. The conclusion was not strengthened.
- Qwen's three warm drafts were the same text for seeds 1, 2, and 3 at temperature 0.2.
- The same long text counted 3801 tokens on Mistral and 3391 tokens on Qwen.

### Experiment 01 — Limitations

This run used one fictional smoke-test case. It did not apply concurrent load. It was measured on the Mac. The production GPU was not measured, so production GPU figures stay Estimated. This was not a quality evaluation. No champion is chosen from it.

### Experiment 01 — Design implications

- Feasibility is confirmed on the prototype. Both models fit in memory. Both finished inside the latency target and the timeout.
- Output validation must flag terms in the draft that are not in the source findings. The prompt must say that only listed equipment and methods may be mentioned.
- Temperature 0.2 made Qwen's repeated drafts identical and Mistral's drafts close. The evaluation should use many distinct cases. Repeating one case is a weak test.
- Token counts differ by model. The input limit is a character limit taken from the Mistral count, which was the higher count. `prompt_eval_count` is recorded for every request.

Character-limit calculation, using the Mistral findings probe:

- Measured characters in the findings text: 15218.
- Measured Mistral `prompt_eval_count` for that text: 3801.
- Characters per token: 15218 / 3801 = 4.003683.
- Safety margin: 4000 × 0.9 = 3600 Mistral tokens.
- Character limit: 3600 × 15218 / 3801 = 14413.26, rounded down to 14413.

14413 characters is 3599.93 Mistral tokens. 14414 characters would pass 3600. Findings over 14413 characters are rejected. They are not cut.

- Set Ollama `keep_alive` to 30 minutes. Warm-run load time stayed under 0.001 s. Cold-start load was 2.533 s and 1.277 s.
- The champion is still chosen by the MLflow comparison. This smoke test does not choose it.

## Experiment 02 — `02_end_to_end_job`

### Experiment 02 — Question

Does a generation job pass end to end (`web` → `postgres` → `redis` → `worker` → native `ollama` via `host.docker.internal` on `host_access` → `postgres`), and do the failure paths behave as designed?

### Experiment 02 — Setup

The skeleton is `experiments/02_end_to_end_job/`. It is not the full application.

- Services: `postgres`, `redis`, `web`, `worker`, and the one-off `migrate`. `ollama` stayed native on the Mac. `proxy`, `mlflow`, `prometheus`, and `grafana` were not in this run.
- Networks: `backend` is internal and holds every Compose service. `host_access` is a normal bridge and holds `worker` only.
- Pins from this run: Python 3.12.14, Django 5.2.18, Django REST Framework 3.18.3, Celery 5.6.3, redis client 8.1.0, psycopg 3.3.6, Gunicorn 26.2.0, image `postgres:17.11`, image `redis:7.4.11`, Ollama 0.40.6.
- Input: `finding.txt`, case FP-EXP02-001, lift FP-E2-01. It is fictional. It is not one of the 12 evaluation cases.
- The skeleton has no validators. The calls were sent from inside the `web` container.

### Experiment 02 — Commands

```
docker compose up -d --build
docker compose exec -T web python manage.py create_test_user
```

T1 called `GET http://host.docker.internal:11434/api/version` from `worker`, then from `web`. T2 logged in, posted `finding.txt`, and polled every 2 s. T3 repeated that POST with the same `Idempotency-Key`. T4 recreated `worker` with `OLLAMA_TIMEOUT_S=1`, posted a job, then restored 180. T5 stopped native Ollama, posted a job, then started Ollama again. Raw outputs are in `experiments/02_end_to_end_job/results/`.

### Experiment 02 — Measured results

Client times include the 2 s polling pause. Row time is `finished_at` minus `created_at`. Those are separate measurements.

| Test | Expected | Observed | Pass/fail | Measured time |
|---|---|---|---|---|
| T1 | `worker` gets a version. `web` cannot. | `worker` HTTP 200, `{"version":"0.40.6"}`. `web` raised `URLError`, errno -3, temporary failure in name resolution. | Pass | Not timed. |
| T2 | POST 202, then completed. The row stores the Ollama timings. | POST HTTP 202. Polls HTTP 200: `processing`, then `completed`. Job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`. Row: model `mistral:7b-instruct-v0.3-q4_K_M`, seed 1, `prompt_eval_count` 94, `eval_count` 95, `total_duration_ms` 3735. | Pass | Client 4.226818 s. Row 3.922239 s. |
| T3 | Same `job_id`, HTTP 200. | Same job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`, HTTP 200. | Pass | That POST took 0.011580 s. |
| T4 | `failed`, `ollama_timeout`. `findings_text` kept. Timeout then put back to 180. | Status `failed`, `error_code` `ollama_timeout`. The findings text was unchanged. `printenv` after restore was `180`. | Pass | Row 1.021250 s. Client 2.030330 s. |
| T5 | `failed`, `ollama_unavailable`, after one retry. | Status `failed`, `error_code` `ollama_unavailable`. Polls were `processing`, `processing`, then `failed`. | Pass | Row 5.040427 s. Client 6.086109 s. |

### Experiment 02 — Observations

- `127.0.0.1:8000` refused the connection. The container config had the binding, and the published port list was empty.
- `web` failed T1 by DNS. `host.docker.internal` did not resolve.
- `osascript` quit of Ollama returned `User canceled` (-128). The version endpoint still returned HTTP 200. `kill` stopped the processes. `open -a Ollama` brought it back. The third version check returned `{"version":"0.40.6"}`.
- The worker log did not print a retry line. T5's row time is 5.040427 s. The task waits 5 s before the second connection attempt.
- `GET` does not return `prompt_eval_count`, `eval_count`, or `total_duration_ms`. Those values were read from `postgres`.
- The completed draft added wording that is not in the finding, including "forensic investigation" and "No definitive conclusion was reached."

### Experiment 02 — Limitations

One job per test. No concurrency. The skeleton has no `proxy`, no validators, and no full permissions. The calls were sent from inside the `web` container. This was measured on the Mac. The production target was not measured.

### Experiment 02 — Design implications

- Confirmed: an internal-only network blocks both host access (`web` could not resolve `host.docker.internal`) and port publishing (`127.0.0.1:8000` was not published). This supports the Section F design: `proxy` on `frontend`, and `worker`, `mlflow`, and `grafana` on `host_access`.
- Confirmed: `worker` reaches native `ollama` through `host_access`. No `OLLAMA_HOST=0.0.0.0` fallback is needed.
- Confirmed: the end-to-end job row time was 3.922239 s. The idempotent repeat took 0.011580 s. The timeout and unavailable paths store the right codes and keep the findings.
- Gap found: the retry left no log line. Add a log line and a Prometheus counter `ollama_retry_total`. Sections C and H state that counter.
- Second evidence of invented wording ("forensic investigation", "No definitive conclusion was reached") in a skeleton without validators. This confirms the Section D validators and the rule that conclusion sentences come only from the template's fixed phrases.
- Operating note: stop native Ollama with `pkill ollama`. `osascript` quit did not stop it.
