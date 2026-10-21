# D. AI technical architecture

This section follows `docs/architecture/decisions_locked.md` and Sections A–C. The model phrases the expert's verified findings into report sections. The expert selects the conclusion. The model does not compare prints, approve a report, or release a PDF.

## Part 1 — Model, runtime, and execution

### 1. Model and runtime

The champion is deferred until the MLflow comparison. `mistral:7b-instruct-v0.3-q4_K_M` is the default until then. Both candidates stay in the architecture.

| Item | Mistral | Qwen |
|---|---|---|
| Ollama tag | `mistral:7b-instruct-v0.3-q4_K_M` | `qwen3:8b` |
| Ollama ID | `6577803aa9a0` | `500a1f067a9f` |
| Quantization | Q4_K_M | Q4_K_M |
| `ollama list` size | 4.4 GB | 5.2 GB |
| Loaded size (`ollama ps`) | 5.6 GB | 5.8 GB |
| Processor | 100% GPU | 100% GPU |
| Extra request field | None | `think` false |

Tags, IDs, and list sizes are from `ollama list` on this Mac. Loaded size is from Experiment 01.

On the prototype, Ollama 0.40.6 runs natively on macOS and uses the Metal GPU. `worker` calls `http://host.docker.internal:11434`. On the production target, `ollama` runs in a container on the NVIDIA GPU. That GPU memory stays Estimated.

`worker` calls one model at a time. Worker concurrency is 1.

| Setting | Value |
|---|---|
| `num_ctx` | 8192 |
| `num_predict` | 1024 |
| `temperature` | 0.2 |
| Client timeout | 180 s |
| `keep_alive` | 30 minutes |
| Seeds | 1, 2, and 3 in evaluation. Each job records its seed. |

Temperature 0.2 ran in Experiment 01. Its effect on draft quality is tested in the MLflow comparison.

Experiment 01 measured both models at 100% GPU, 5.6 GB (Mistral) and 5.8 GB (Qwen) loaded, and 1.936–10.32 s per request. Full results: Section I.

The longest wall-clock time was 10.32 s. Cold-start load was 2.533 s for Mistral and 1.277 s for Qwen. Warm load stayed under 0.001 s. Mistral's warm drafts added a microscope that was not in the input.

### 2. Execution steps

`worker` runs these steps for task `generation.run_job.v1`. The Celery payload is `job_id` only.

1. Load the input revision and the template version from `postgres` by `job_id`. The mechanism is SQL.
2. Validate the required fields. Enforce the 14,413-character limit. Findings over that limit are rejected. They are not cut.
3. Pseudonymize. Replace names, case numbers, and dates with placeholders such as `[PERSON_1]`, `[CASE_NO]`, and `[DATE_1]`. Evidence IDs such as E01 and E02 stay as they are.
4. `prompt_builder` builds the prompt. It contains the system rules, the template's section list, the permitted findings, and the JSON output schema. The findings sit in a clearly marked data block. That block is data. It is never treated as instructions.
5. Call `ollama` with the I6 settings. `format` is the JSON schema for the draft sections. The mechanism is HTTP REST.
6. Parse the JSON.
7. `output_validator` runs these checks, in order.

| Check | Pass rule | Failure code |
|---|---|---|
| Schema | The body is valid JSON, matches the schema, and each of the five headings appears exactly once. | `invalid_output` |
| Placeholder | Every placeholder required by the template is present exactly. No unknown placeholder appears. | `critical_content_missing` |
| Reference | Every `source_references` entry points to an existing evidence ID or finding. | `invalid_output` |
| One conclusion | Every latent of value has exactly one conclusion. A latent of no value has none. | `critical_content_missing` |
| Phrase | Each conclusion phrase matches its category word for word. | `critical_content_missing` |
| Inconclusive reason | Every inconclusive has a stated reason. | `critical_content_missing` |
| Prohibited phrase | No prohibited phrase from Part C of the template appears anywhere in the report. | `invented_fact` |
| Limitation | Every stated limitation appears. | `critical_content_missing` |
| Invented fact | A number, evidence ID, or term from the controlled equipment and methods list appears in the draft and not in the findings. | `invented_fact` |

Experiment 01 found Mistral adding a microscope. That term fails the invented-fact check. This check can flag harmless numbers or words. Its false-positive rate is measured in the evaluation, and the controlled list is adjusted if needed.

8. Restore the placeholders with the real values. Software does this. The model does not.
9. `result_writer` saves the draft. The label is "AI draft". The row stores the model, prompt version, template version, seed, and token counts. The I7 rule applies. The draft is saved only if the job is still `processing` and the input revision is still the latest. Otherwise the job becomes `superseded` and nothing is overwritten.
10. The expert reviews the draft and edits it. The page counts those edits for the baseline comparison.

A failed check marks the job `failed` and stores the error code. The findings stay. The page offers regenerate or manual drafting. `ollama_timeout` and `ollama_unavailable` offer manual drafting. `invalid_output`, `invented_fact`, and `critical_content_missing` offer regenerate.

### 3. AI execution diagram

```mermaid
flowchart TD
  s1["1. Load input revision and template"]
  s2["2. Validate fields and the 14413-character limit"]
  s3["3. Pseudonymize names, case numbers, and dates"]
  s4["4. prompt_builder builds the prompt"]
  s5["5. Call ollama with the JSON schema"]
  s6["6. Parse the JSON"]
  c1["7a. Schema check"]
  c2["7b. Placeholder check"]
  c3["7c. Reference check"]
  c4a["7d. One conclusion per latent of value"]
  c4b["7e. Phrase matches the category"]
  c4c["7f. Inconclusive has a reason"]
  c4d["7g. No prohibited phrase"]
  c5["7h. Limitation check"]
  c6["7i. Invented-fact check"]
  s8["8. Restore placeholders in software"]
  s9["9. result_writer saves the AI draft"]
  s10["10. Expert reviews and edits"]
  fail["Job failed. Regenerate or draft manually"]
  keep["Expert keeps newer edit"]

  s1 -->|SQL| s2
  s2 -->|function call| s3
  s2 -->|"validation_error or input_too_large (second check in worker; web checks first), SQL"| fail
  s3 -->|function call| s4
  s4 -->|function call| s5
  s5 -->|HTTP REST| s6
  s5 -->|"ollama_timeout or ollama_unavailable → manual drafting offered, HTTP REST then SQL"| fail
  s6 -->|function call| c1
  s6 -->|"JSON cannot be parsed → invalid_output, function call then SQL"| fail
  c1 -->|pass, function call| c2
  c1 -->|invalid_output, SQL| fail
  c2 -->|pass, function call| c3
  c2 -->|critical_content_missing, SQL| fail
  c3 -->|pass, function call| c4a
  c3 -->|invalid_output, SQL| fail
  c4a -->|pass, function call| c4b
  c4a -->|critical_content_missing, SQL| fail
  c4b -->|pass, function call| c4c
  c4b -->|critical_content_missing, SQL| fail
  c4c -->|pass, function call| c4d
  c4c -->|critical_content_missing, SQL| fail
  c4d -->|pass, function call| c5
  c4d -->|invented_fact, SQL| fail
  c5 -->|pass, function call| c6
  c5 -->|critical_content_missing, SQL| fail
  c6 -->|pass, function call| s8
  c6 -->|invented_fact, SQL| fail
  s8 -->|function call| s9
  s9 -->|SQL| s10
  s9 -->|"newer edit saved → job superseded, nothing overwritten, SQL"| keep
```

## Part 2 — Schema, prompt, evaluation, and fallback

### 1. Output schema

The model returns one JSON object. `format` on the Ollama request is this schema. `heading` is one of five names. `source_references` is a list of IDs.

```json
{
  "type": "object",
  "required": ["sections"],
  "properties": {
    "sections": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["heading", "text", "source_references"],
        "properties": {
          "heading": {
            "type": "string",
            "enum": [
              "Items Received",
              "Examination",
              "Results",
              "Conclusions",
              "Limitations"
            ]
          },
          "text": { "type": "string" },
          "source_references": {
            "type": "array",
            "items": { "type": "string" }
          }
        }
      }
    }
  }
}
```

Fictional example for case FP-TEST-2026-001. This is not one of the 12 evaluation cases.

```json
{
  "sections": [
    {
      "heading": "Items Received",
      "text": "Lift FP-T-01 was received from a training glass in Room 2.",
      "source_references": ["FP-T-01"]
    },
    {
      "heading": "Results",
      "text": "Latent print FP-T-01 is of no value for comparison.",
      "source_references": ["FP-T-01"]
    }
  ]
}
```

### 2. Prompt design and versioning

Prompts for the fingerprint template live in Git.

| File | Role |
|---|---|
| `prompts/fingerprint/v1/system.txt` | System rules, including the do-not rules. |
| `prompts/fingerprint/v1/user_template.txt` | Section list, data block, and placeholders. |
| `prompts/fingerprint/v1/schema.json` | The JSON schema above. |

`prompt_builder` fills `user_template.txt` from the loaded revision. Each saved draft records `prompt_version`. A prompt change is a new directory, such as `v2`, and a new `prompt_version`.

The main do-not rules are:

- Do not add facts, equipment, or methods.
- Do not strengthen or weaken the conclusion.
- Do not remove limitations.
- Do not change placeholders.

### 3. Token budget

| Budget | Value | Status |
|---|---|---|
| `num_ctx` | 8192 | Confirmed by Experiment 01. |
| Findings | Up to 14,413 characters, about 3600 Mistral tokens. | The limit is calculated. 14413 characters is 3599.93 Mistral tokens. |
| Output | Up to `num_predict` 1024. | Confirmed by Experiment 01. The longest measured draft was 263 tokens. |
| Instructions in the smoke-test long prompt | 112 tokens (3913 − 3801), Mistral only. | Measured on that one prompt. |
| Full production prompt | Not measured yet. | To be measured. |

The same findings text was 3801 Mistral tokens and 3391 Qwen tokens. `prompt_eval_count` is recorded on every request.

### 4. Why no RAG

All draft content comes from the expert's verified findings and the template. Embeddings, chunking, a vector store, and retrieval are not used. A retrieval step would add a source of unverified text. The model only phrases the findings that the expert already entered.

### 5. Fallback

If the AI call fails or `ollama` is unavailable, the expert gets a template-only draft. Software fills the structured fields. The model is not called. This is the same condition as the mandatory baseline comparison. Manual drafting is always available. The findings stay in `postgres`.

### 6. Evaluation pipeline

`evaluator` is the host CLI. It is offline from casework. It calls `ollama` with the I6 settings and writes runs to `mlflow` at `127.0.0.1:5000`.

| Step | What happens |
|---|---|
| Cases | 4 development cases. The 8 held-out cases stay unused until the champion is frozen. |
| Repeats | Seeds 1, 2, and 3. |
| Score | Drafts are scored against the expert-approved reference reports. |
| Store | Results go to MLflow, with model, prompt, template, seed, and token counts. |

The champion rule uses development cases only:

1. Highest case-level pass rate.
2. If tied, fewer invented facts.
3. If still tied, faster P90.

The choice is frozen before held-out testing. Until that freeze, `mistral:7b-instruct-v0.3-q4_K_M` remains the default.

### 7. Human correction

The expert edits every draft. The page keeps the source findings beside the draft. The supervisor approves that exact version (FR6). The supervisor cannot approve their own draft. An edit after approval needs a new approval.
