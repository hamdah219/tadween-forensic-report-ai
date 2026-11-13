# D. AI technical architecture

The model phrases the expert's verified findings into report sections. The expert selects the conclusion. The model does not compare prints, approve a report, or release a PDF.

## Why AI is needed

ADR-11 limits AI to narrative wording. The flag `AI_DRAFTING_ENABLED` turns that drafting on. The baseline comparison decides whether the flag stays on.

| Report content | Who writes it |
|---|---|
| Structured fields | Software and the template |
| Conclusion sentences | The template's fixed phrase |
| Free-text examiner notes | AI drafts the wording |

The notes below are fictional.

| Examiner notes | Template-only output | AI-assisted draft |
|---|---|---|
| E01 glass tumbler, kitchen counter Loc A. CA fumed + BY40, 2 latents dev. L1 rim, partial, smeared → NV. L2 lower body, clear → compared with R-01 right thumb → ID, blind verified. Smear maybe from handling at scene. | Item E01: glass tumbler. Method: CA, BY40. Latent L1: of no value. Latent L2: of value. Conclusion: source identification. | Item E01, a glass tumbler recovered from the kitchen counter at Location A, was processed with cyanoacrylate fuming followed by BY40 dye stain. Two latent prints were developed. Latent L1, on the rim, was partial and smeared and is of no value for comparison. Latent L2, on the lower body, showed clear ridge detail and is of value for comparison. Conclusion (template phrase): Latent print L2 on item E01 and the right thumb of R-01 originated from the same source. Case-specific limitation: Smearing on latent L1 may have resulted from handling before recovery. |

### AI responsibility map

Each box is one section of the fingerprint template. Template and software share one colour. AI sections share a second colour. Expert-only sections share a third.

```mermaid
flowchart TD
  header["Section 1: Report header<br/>Software"]
  request["Section 2: Request and purpose<br/>AI drafts wording, expert verifies"]
  items["Section 3: Items received<br/>AI drafts wording, expert verifies"]
  method["Section 4: Examination method<br/>AI drafts wording, expert verifies"]
  results["Section 5: Results<br/>AI drafts wording, expert verifies"]
  conclusions["Section 6: Conclusions<br/>Template"]
  limitations["Section 7: Limitations and qualifications<br/>AI drafts wording, expert verifies"]
  review["Section 8: Review and authorisation<br/>Expert only"]
  appendices["Section 9: Appendices<br/>Expert only"]
  header ~~~ request ~~~ items ~~~ method ~~~ results ~~~ conclusions ~~~ limitations ~~~ review ~~~ appendices

  classDef ai fill:#d6eaf8,stroke:#1a5276,color:#1a252f
  classDef fixed fill:#e5e8e8,stroke:#1c2833,color:#1a252f
  classDef expert fill:#fdebd0,stroke:#7d6608,color:#1a252f

  class request,items,method,results,limitations ai
  class header,conclusions fixed
  class review,appendices expert
```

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

Experiment 01 measured both models at 100% GPU, 5.6 GB (Mistral) and 5.8 GB (Qwen) loaded, and 1.936–10.32 s per request. Cold-start load was 2.533 s for Mistral and 1.277 s for Qwen. Warm load stayed under 0.001 s. Mistral's warm drafts added a microscope that was not in the input. Section I lists every run.

### 2. Execution steps

`worker` runs these steps for task `generation.run_job.v1`. The Celery payload is `job_id` only.

1. Load the input revision and the template version from `postgres` by `job_id`. The mechanism is SQL.
2. Validate the required fields. Enforce the 14,413-character limit on `examiner_notes`. Notes over that limit are rejected. They are not cut.
3. If `AI_DRAFTING_ENABLED` is off, stop. `worker` does not call `ollama`. Software fills the structured fields and the template phrases. `result_writer` saves the draft with the label "template-only". Steps 4–10 do not run. The expert still reviews that draft.
4. Pseudonymize. Replace names, case numbers, and dates with placeholders such as `[PERSON_1]`, `[CASE_NO]`, and `[DATE_1]`. Evidence IDs such as E01 and E02 stay as they are.
5. `prompt_builder` builds the prompt. It contains the system rules, the template's section list, the permitted findings, and the JSON output schema. The findings sit in a clearly marked data block. That block is data. It is never treated as instructions.
6. Call `ollama` with the I6 settings. `format` is the JSON schema for the draft sections. The mechanism is HTTP REST.
7. Parse the JSON.
8. `output_validator` runs the nine validators V1–V9, in order. V4–V7 are the conclusion review checks.

| ID | Check | Pass rule | Failure code |
|---|---|---|---|
| V1 | Schema | The body is valid JSON, matches the schema, and each of the five headings appears exactly once. | `invalid_output` |
| V2 | Placeholder | Every placeholder required by the template is present exactly. No unknown placeholder appears. | `critical_content_missing` |
| V3 | Reference | Every `source_references` entry points to an existing evidence ID or finding. | `invalid_output` |
| V4 | One conclusion | Every latent of value has exactly one conclusion. A latent of no value has none. | `critical_content_missing` |
| V5 | Phrase | Each conclusion phrase matches its category word for word. Narrative sections (Items Received, Examination, Results, Limitations) must not contain conclusion terms (identification, identified, exclusion, excluded, same source, different sources, inconclusive). | `critical_content_missing` |
| V6 | Inconclusive reason | Every inconclusive has a stated reason. | `critical_content_missing` |
| V7 | Prohibited phrase | No prohibited phrase from Part C of the template appears anywhere in the report. | `invented_fact` |
| V8 | Limitation | Every stated limitation appears. | `critical_content_missing` |
| V9 | Invented fact | A number, evidence ID, person name, or term from the controlled equipment and methods list appears in the draft and not in the findings. A person name that is not a placeholder is `invented_fact`. | `invented_fact` |

Experiment 01 found Mistral adding a microscope. That term fails V9. V9 can flag harmless numbers or words. Its false-positive rate is measured in the evaluation, and the controlled list is adjusted if needed.

9. Restore the placeholders with the real values. Software does this. The model does not.
10. `result_writer` saves the draft. The label is "AI draft". The row stores the model, prompt version, template version, seed, and token counts. The I7 rule applies. The draft is saved only if the job is still `processing` and the input revision is still the latest. Otherwise the job becomes `superseded` and nothing is overwritten.
11. The expert reviews the draft and edits it. The page counts those edits for the baseline comparison.

A failed check marks the job `failed` and stores the error code. The findings stay. The page offers regenerate or manual drafting. `ollama_timeout` and `ollama_unavailable` offer manual drafting. `invalid_output`, `invented_fact`, and `critical_content_missing` offer regenerate.

### 3. AI execution diagram

```mermaid
flowchart TD
  s1["Step 1: Load input revision and template"]
  s2["Step 2: Validate examiner_notes and the 14413-character limit"]
  tmpl["Step 3: Flag off. Save a template-only draft"]
  s3["Step 4: Pseudonymize names, case numbers, and dates"]
  s4["Step 5: prompt_builder builds the prompt"]
  s5["Step 6: Call ollama with the JSON schema"]
  s6["Step 7: Parse the JSON"]
  c1["V1. Schema check"]
  c2["V2. Placeholder check"]
  c3["V3. Reference check"]
  c4a["V4. One conclusion per latent of value"]
  c4b["V5. Phrase matches the category"]
  c4c["V6. Inconclusive has a reason"]
  c4d["V7. No prohibited phrase"]
  c5["V8. Limitation check"]
  c6["V9. Invented-fact check"]
  s8["Step 9: Restore placeholders in software"]
  s9["Step 10: result_writer saves the AI draft"]
  s10["Step 11: Expert reviews and edits"]
  fail["Job failed. Regenerate or draft manually"]
  keep["Expert keeps newer edit"]

  s1 -->|SQL| s2
  s2 -->|AI_DRAFTING_ENABLED off, function call| tmpl
  tmpl -->|SQL| s10
  s2 -->|AI_DRAFTING_ENABLED on, function call| s3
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
| `examiner_notes` | Up to 14,413 characters, about 3600 Mistral tokens. | Calculated in Section I. |
| Output | Up to `num_predict` 1024. | Confirmed by Experiment 01. The longest measured draft was 263 tokens. |
| Instructions in the smoke-test long prompt | 112 tokens (3913 − 3801), Mistral only. | Measured on that one prompt. |
| Full production prompt | Not measured yet. | To be measured. |

### 4. Why no RAG

All draft content comes from the expert's verified findings and the template. Embeddings, chunking, a vector store, and retrieval are not used. A retrieval step would add a source of unverified text. The model only phrases the findings that the expert already entered.

### 5. Fallback

If the AI call fails or `ollama` is unavailable, the expert gets a template-only draft. Software fills the structured fields. Manual drafting is always available. The findings stay in `postgres`.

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
