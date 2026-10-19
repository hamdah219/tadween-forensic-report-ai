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

**Question.** Does one generation job travel `web` → `postgres` → `redis` → `worker` → `ollama` and land as a draft row, and does a timeout leave the findings saved?

**Setup.**

- Compose services needed for this path: `web`, `worker`, `redis`, `postgres`, `ollama`.
- One fictional case and one expert user.
- Two runs: one normal completion, one forced timeout.
- The timeout run must show job status failed, findings still in `postgres`, and manual drafting still available.

**Commands.** To be written at run time. Include the API call, the SQL check, and how the timeout is forced.

**Observed results.** Blank until the run.

| Run | HTTP status | Job status in `postgres` | Findings still present | Draft row written |
|---|---|---|---|---|
| Normal | | | | |
| Timeout | | | | |

**Limitations.** One user and one case. This does not measure the 5-user target or backup restore.

**Design implication.** To be filled from the run. It confirms the async contract, the idempotent request key, and the failure path in `C_interfaces.md` and `D_ai_architecture.md`.
