# Diagnosis of development-case failures (commit b95ef06)

Provisional champion only. Both models scored 0% automatic pass. Results are not yet meaningful for model choice.

## Template-only failures

### FP-D02 — V4 (not conclusions.py, not case data)

Failing Conclusions text (software-built, matches reference):

> The examiner was unable to identify or exclude R-02 as the source of latent print L1. Reason: Insufficient quality or clarity. The examiner was unable to identify or exclude R-02 as the source of latent print L2. Reason: Distortion.

V4 check (`v4_one_conclusion`):

```text
count = text.count(f"Latent print {latent_id}")  # capital "Latent"
# for L1 of_value: requires count == 1
```

Cause: **V4 counting logic**. The inconclusive template phrase uses lowercase `latent print [L-ID]`. `count("Latent print L1")` is 0, so V4 fails even though one correct conclusion is present. `conclusions.py` and the case data are fine.

### FP-D04 — V5 (not V4)

Earlier summary labelled both template failures as V4. D04 fails **V5**, not V4.

Failing Limitations sentence (copied from `case_specific_limitations`):

> Latent L1 shows limited ridge detail near the tip; the identification rests on a small clear area.

V5 check: narrative headings (including Limitations) must not contain conclusion terms; `identification` is in `CONCLUSION_TERMS_IN_NARRATIVE`.

Cause: **case data vs V5 rule**. Conclusions text is correct (`Latent print L1...`). V4 would pass.

## AI draft classification summary (24 drafts)

| Model | true_failure | validator_false_positive | checklist_matching |
|---|---:|---:|---:|
| mistral:7b-instruct-v0.3-q4_K_M | 0 | 9 | 3 |
| qwen3:8b | 5 | 6 | 1 |
| **Total** | **5** | **15** | **4** |

### Three most common offending sentences

| Count | Sentence |
|---:|---|
| 6 | The examiner was unable to identify or exclude R-02 as the source of latent print L1. |
| 3 | Latent L1 shows limited ridge detail near the tip; the identification rests on a small clear area. |
| 3 | The latent shows limited ridge detail near the tip; the identification rests on a small clear area. |

(Detail per draft: `failure_analysis_dev.csv`.)

## Proposed fixes (not applied)

### Code bugs

- V4: count conclusions case-insensitively (or match `latent print {id}` in any case) so inconclusive phrases pass.

### Validator rules

- V5: stop treating Limitations meta-language like “the identification rests on…” as a narrative conclusion term, or drop `identification`/`identified` when used only as “located/developed”.
- V5: keep flagging real conclusion language in Results/Examination (for example “identified as a right thumb print”, “of value for source identification”).

### Prompt changes

- Tell the model not to put conclusion category language in Examination/Results; say “developed” or “located” instead of “identified”.
- Require suitability wording exactly: `Latent print [L-ID] is of value for comparison` / `of no value for comparison`.

### Checklist matching

- Accept common near-matches for suitability (optional parentheses around L-ID, “was” vs “is”, “for comparison purposes”).
- Rewrite FP-D04 `case_specific_limitations` to avoid the substring `identification` if V5 stays strict on Limitations.
