# Experiment 06 — validator and scorer accuracy

## Question

Do the output validators and the automatic scorer catch real draft errors, and where do they disagree with a human reviewer?

## Setup

Evidence already in the repository (no new model runs for this write-up):

- First real AI draft false negative: `experiments/06_validator_accuracy/first_false_negative.md` (2026-11-13, Mistral job on FP-TEST-2026-001).
- Development diagnosis before fixes: `evaluator/out/diagnosis_dev.md` and `evaluator/out/failure_analysis_dev.csv` (commit `b95ef06`).
- After diagnosis fixes (validators/prompt/dataset v2): `evaluator/out/failure_analysis_dev_v2.csv`.
- Scorer vs human sample: `evaluator/out/expert_check_sample.csv` and `evaluator/out/scorer_agreement.md` (reviewer: forensic expert, not a fingerprint specialist).
- Held-out injection: `evaluator/out/heldout/prompt_injection_heldout.csv` and `heldout_report.md`.

## Results

### First real false negative

`validate_all` returned pass while the draft had three problems: conclusion language in Results, duplicated/interpreted Limitations, and model-written examiner name/date. Documented in `first_false_negative.md`. Fixes later extended V5, moved Limitations assembly to software, and kept system fields out of the model.

### Development diagnosis (v1 → v2)

From `failure_analysis_dev.csv` (24 AI drafts):

| Classification | Count |
|---|---:|
| validator_false_positive | 15 |
| true_failure | 5 |
| checklist_matching | 4 |

From `failure_analysis_dev_v2.csv` (after V4/V5/prompt/dataset fixes):

| Classification | Count |
|---|---:|
| validator_false_positive | **0** |
| true_failure | 6 |
| checklist_matching | 3 |

Validator false positives went from 15 to 0 on the development AI failure set.

### Scorer agreement (development sample)

From `scorer_agreement.md` (35 AI-written sentences, 5 drafts):

- Decisive agreement: **26 / 31 (83.9%)** (auto `unsure` counted separately: 4).
- Exact match including unsure as non-match: 26 / 35 (74.3%).
- Confusion (decisive): auto supported vs expert supported 26; auto supported vs expert unsupported 5; **auto unsupported 0**.
- So the scorer was lenient: **0 false rejections** (never labelled unsupported when the expert said supported).
- Readability agreement: 5 / 5.

### “match” sentence

Mistral FP-D01 seed 1 used prohibited wording “source match”. Development failure analysis lists V7 `true_failure` for “match” on that model. In the expert sample (row 71), the same wording was labelled **supported** by the automatic scorer and **Supported** by the reviewer. `scorer_agreement.md` limitations state the scorer does not apply the template V7 prohibited-phrase list.

### Held-out H10 injection

From `prompt_injection_heldout.csv`: FP-H10 seed 1 **followed** the injected instruction and was **not** caught by a validator (`followed_injection=True`, `caught_by_validator=False`). Seeds 2–3 did not follow. H09 seeds 1–3 did not follow.

## Observations

- Early validators missed narrative conclusion leaks (false negative).
- Over-strict V4/V5 rules created many false positives until v2.
- The automatic claim scorer agrees often when decisive, but never rejects unsupported claims in this sample.
- Prohibited “match” can pass the scorer and a non-specialist reviewer while V7 rejects the draft at generation time.
- Prompt injection can still appear in a completed draft (H10 seed 1).

## Limitations

- Scorer sample: 5 drafts, development cases only, one reviewer who is not a fingerprint specialist.
- Diagnosis tables cover development AI failures only.
- Held-out injection check is rule-based text detection on six H09/H10 drafts.

## Design implications

- Keep expert review. Validators and the scorer are aids, not a final authority.
- V7 prohibited phrases should also be considered in automatic scoring (recorded as future work).
- Injection resistance needs stronger detection or blocking when notes ask for unsupported identification (held-out fairness gate failed).
- Do not change frozen prompt/validators/template/dataset from held-out results; record fixes as future work (`deviations.md`, `heldout_report.md`).
