# Validation experiments

Two experiments. Neither is the full system. Results are written here only after a real run. Until then, every hardware number from the proposal stays **Estimated**.

## 01_ollama_smoke_test

**Question.** Can both candidate models run on this Mac (native Ollama, Metal GPU) with the locked settings, and how much memory and time do they use?

**Setup.**

- Machine: MacBook Pro, Apple M4 Max, 32 GPU cores, Metal 3, 36 GB unified memory. `system_profiler` reports Metal Support: Metal 3. It does not report a separate GPU driver version.
- Ollama 0.40.6, native. `web` and `worker` were not used.
- Models from `ollama list` and `ollama show`: `mistral:7b-instruct-v0.3-q4_K_M` (ID `6577803aa9a0`, 4.4 GB, Q4_K_M, 7.2B) and `qwen3:8b` (ID `500a1f067a9f`, 5.2 GB, Q4_K_M, 8.2B). Qwen requests set `think: false`. No thinking text was returned.
- API: `POST http://localhost:11434/api/generate` with `stream: false`, `num_ctx` 8192, `num_predict` 1024, `temperature` 0.2, timeout 180 s.
- Short case: fictional smoke-test lifts FP-SMK-01 and FP-SMK-02. Conclusion text: "insufficient detail for comparison". One limitation. This is not one of the 12 evaluation cases.
- Long findings: the same text for both models. A one-token probe measured it at 3801 tokens on Mistral (47 repeats). A 50-repeat probe measured 4044 tokens and was not used. Qwen measured the same 47-repeat text at 3391 tokens.

**Commands.**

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

The script ran `ollama stop` on both models before each cold start, then `ollama ps` after each recorded request.

**Observed results.** All 10 recorded requests returned HTTP 200. None hit the 180 s timeout. `ollama ps` PROCESSOR was `100% GPU` and CONTEXT was 8192 for every recorded request. Times below are the measured values. Durations in seconds are the API nanosecond fields divided by 1e9.

| Model | Loaded | ollama ps SIZE | PROCESSOR | Warm draft check |
|---|---|---|---|---|
| mistral:7b-instruct-v0.3-q4_K_M | Yes | 5.6 GB | 100% GPU | Limitation kept. Conclusion not strengthened. Added a microscope that was not in the input. |
| qwen3:8b | Yes | 5.8 GB | 100% GPU | Limitation kept. Conclusion not strengthened. No added instrument. |

| Model | Run | Seed | Wall s | Total s | Load s | Prompt tokens | Output tokens | Tokens/s |
|---|---|---|---|---|---|---|---|---|
| mistral:7b-instruct-v0.3-q4_K_M | cold | 1 | 5.115 | 5.106 | 2.533465 | 223 | 160 | 74.0290 |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 1 | 2.206 | 2.202 | 0.000622 | 223 | 160 | 73.2651 |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 2 | 2.202 | 2.199 | 0.000549 | 223 | 160 | 73.3667 |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 3 | 2.118 | 2.114 | 0.000593 | 223 | 152 | 72.5365 |
| mistral:7b-instruct-v0.3-q4_K_M | long | 1 | 8.054 | 8.043 | 0.000833 | 3913 | 136 | 65.4921 |
| qwen3:8b | cold | 1 | 3.553 | 3.550 | 1.276820 | 202 | 122 | 63.5054 |
| qwen3:8b | warm | 1 | 1.943 | 1.940 | 0.000515 | 202 | 122 | 63.5144 |
| qwen3:8b | warm | 2 | 1.936 | 1.933 | 0.000517 | 202 | 122 | 63.8141 |
| qwen3:8b | warm | 3 | 1.940 | 1.937 | 0.000543 | 202 | 122 | 63.6441 |
| qwen3:8b | long | 1 | 10.32 | 10.316 | 0.000449 | 3488 | 263 | 57.0617 |

Load time under 0.001 s means the model was already in memory. The raw nanoseconds are in `results/summary.csv`.

Long-input prompt processing time was 5.897 s for Mistral (`prompt_eval_duration` 5896982000 ns, 3913 tokens) and 5.639 s for Qwen (5638959000 ns, 3488 tokens).

**Wording.** Mistral warm seeds 1, 2, and 3 are three different texts. Seed 1 names a "high-resolution digital microscope". Seed 3 names a "high-resolution microscope" and shortens the conclusion to "insufficient for comparison". The limitation sentence is present in all three. Qwen warm seeds 1, 2, and 3 are the same text. The limitation is present. The conclusion says "Insufficient detail for comparison."

**Limitations.** One fictional smoke-test case, plus one long copy of that case. This does not measure queue delay, five users, or factual support on the 12 evaluation cases.

**Design implication.** Both models loaded on the GPU and finished inside the 180 s timeout. Loaded memory was 5.6 GB and 5.8 GB, one model at a time. The recorded long findings stayed under 4000 tokens on both tokenizers (3801 and 3391). Mistral still added a fact on the short draft, so expert review stays required. These figures are for this Mac. Production GPU figures stay Estimated.

## 02_end_to_end_job

**Question.** Does a generation job pass end to end (`web` → `postgres` → `redis` → `worker` → native `ollama` via `host.docker.internal` on `host_access` → `postgres`), and do the failure paths behave as designed?

**Setup.** Run on 2026-10-20. Ollama 0.40.6 was already answering on the Mac. Compose used `postgres:17.11`, `redis:7.4.11`, and the project image. The input was `finding.txt` (case FP-EXP02-001, lift FP-E2-01). Raw outputs are in `experiments/02_end_to_end_job/results/`.

| Test | Expected | Observed | Pass/fail | Measured time |
|---|---|---|---|---|
| T1 | `worker` gets a version. `web` cannot. | `worker` HTTP 200, `{"version":"0.40.6"}`. `web` raised `URLError`, errno -3, temporary failure in name resolution. | Pass | Not timed. |
| T2 | POST 202, then completed. The row stores the Ollama timings. | POST HTTP 202. Polls HTTP 200: `processing`, then `completed`. Job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`. Row: model `mistral:7b-instruct-v0.3-q4_K_M`, seed 1, `prompt_eval_count` 94, `eval_count` 95, `total_duration_ms` 3735. | Pass | Client 4.226818 s from POST to the completed poll. Row `created_at` to `finished_at` 3.922239 s. |
| T3 | Same `job_id`, HTTP 200. | Same job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`, HTTP 200. | Pass | That POST took 0.011580 s. |
| T4 | `failed`, `ollama_timeout`. `findings_text` kept. Timeout then put back to 180. | Status `failed`, `error_code` `ollama_timeout`. The findings text was unchanged. `printenv` after restore was `180`. | Pass | Row 1.021250 s. Client 2.030330 s. |
| T5 | `failed`, `ollama_unavailable`, after one retry. | Status `failed`, `error_code` `ollama_unavailable`. Polls were `processing`, `processing`, then `failed`. | Pass | Row 5.040427 s. Client 6.086109 s. |

Client times include the 2 s pause between polls. The row time is `finished_at` minus `created_at`.

**Differences from the design.**

- `127.0.0.1:8000` refused the connection. `HostConfig` had the binding, and `NetworkSettings.Ports` was empty. `web` is only on the internal `backend` network. The job calls were sent from inside the `web` container to `127.0.0.1:8000`.
- `web` failed T1 by DNS. The name `host.docker.internal` did not resolve. It was not a refused connection.
- `osascript` quit of Ollama returned `User canceled` (-128). The version endpoint still returned HTTP 200. The processes were then stopped with `kill`. `open -a Ollama` brought it back. The third version check returned `{"version":"0.40.6"}`.
- The worker log did not print a retry line. T5's row time is 5.040427 s. The task waits 5 s before the second connection attempt.
- `GET` does not return `prompt_eval_count`, `eval_count`, or `total_duration_ms`. Those values were read from `postgres`.
- The completed draft added wording that is not in the finding, including "forensic investigation" and "No definitive conclusion was reached." The job still completed.

**Limitations.** One user and one fictional finding. This does not measure the 5-user target or backup restore.

## Local development note

On this Mac, WeasyPrint in `experiments/02_end_to_end_job` needs Homebrew `pango`, `gdk-pixbuf`, and `libffi`. Set `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` before importing it.
