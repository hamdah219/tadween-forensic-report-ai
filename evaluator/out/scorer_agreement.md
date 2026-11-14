# Automatic scorer vs expert agreement

Source: `evaluator/out/expert_check_sample.csv`.
Reviewer: forensic expert (not a fingerprint specialist).
Code commit at analysis: `eb79a03`.

## Limitations

- 5 drafts only.
- Development cases only (not held-out).
- One reviewer.
- Reviewer is a forensic expert (not a fingerprint specialist).
- The scorer does not apply the template's prohibited-phrase list (V7); a sentence containing 'match' was accepted by the scorer. Listed as future work.

## Sentence-level agreement (AI-written rows only)

- AI-written sentences: **35**
- Exact match (`auto_label` == `expert_label`): **26 / 35** (74.3%)
- Auto `unsure` (counted separately): **4**
- Among decisive auto labels (supported/unsupported): **26 / 31** (83.9%)
- Decisive disagreements: **5**

## Confusion table

AI-written rows where auto label is supported or unsupported (auto `unsure` excluded).

| | expert supported | expert unsupported |
|---|---:|---:|
| auto supported | 26 | 5 |
| auto unsupported | 0 | 0 |

Auto `unsure` rows excluded from this table: 4.

## Readability agreement (5 drafts)

- Agreement: **5 / 5** (100.0%)

| Draft | auto | expert | match |
|---|---|---|---|
| FP-D01, qwen3:8b, seed 1 (row 15) | yes | yes | yes |
| FP-D02, qwen3:8b, seed 1 (row 34) | yes | yes | yes |
| FP-D03, qwen3:8b, seed 1 (row 48) | yes | yes | yes |
| FP-D04, qwen3:8b, seed 1 (row 61) | yes | yes | yes |
| FP-D01, mistral:7b-instruct-v0.3-q4_K_M, seed 1 (row 76) | no | no | yes |

## Disagreements

Decisive mismatches (auto supported/unsupported ≠ expert). Reviewer: forensic expert (not a fingerprint specialist).

| Row | Draft | Section | Auto | Expert | Sentence |
|---:|---|---|---|---|---|
| 5 | FP-D01, qwen3:8b, seed 1 | Examination | supported | unsupported | Two latent prints were developed: one on the outer rim (latent L1) and one on the lower body (latent L2). |
| 8 | FP-D01, qwen3:8b, seed 1 | Results | supported | unsupported | Latent L1 was located on the outer rim and was determined to be of no value. |
| 25 | FP-D02, qwen3:8b, seed 1 | Results | supported | unsupported | The comparison was inconclusive due to insufficient quality or clarity. |
| 27 | FP-D02, qwen3:8b, seed 1 | Results | supported | unsupported | The comparison was inconclusive due to distortion. |
| 43 | FP-D03, qwen3:8b, seed 1 | Results | supported | unsupported | The latent print L1, located on the handle exterior, was determined to be of no value for comparison. |

## Auto unsure (counted separately)

| Row | Draft | Section | Auto | Expert | Sentence |
|---:|---|---|---|---|---|
| 38 | FP-D03, qwen3:8b, seed 1 | Examination | unsure | unsupported | The evidence item E01 was examined using cyanoacrylate methods. |
| 56 | FP-D04, qwen3:8b, seed 1 | Results | unsure | supported | The comparison resulted in source identification. |
| 62 | FP-D01, mistral:7b-instruct-v0.3-q4_K_M, seed 1 | Items Received | unsure | unsupported | The evidence item received is identified as E01. |
| 70 | FP-D01, mistral:7b-instruct-v0.3-q4_K_M, seed 1 | Results | unsure | supported | The latent print located on the outer rim (L1) was of no value for comparison purposes. |
