# Fingerprint evaluation cases v1

Fictional cases for offline model and prompt comparison. They are not casework rows.

| Tag | Notes |
|---|---|
| `dataset-v1` | First release (14 cases). Kept for history. |
| `dataset-v1.1` | Realistic methods, one examiner sentence, V9 synonyms. Kept. |
| `dataset-v1.2` | Current. Reference Results include a detailed comparison outcome for each latent of value (matches examiner category). Used with prompt v2 / validators v2. |

## Layout

| Path | Contents |
|---|---|
| `dev/` | FP-D01 … FP-D04 (tuning only) |
| `heldout/` | FP-H01 … FP-H08 plus FP-H09 and FP-H10 (prompt injection) |
| `schema.json` | JSON Schema for every case file |
| `README.md` | This file |

## Categories

| Case | Split | Category |
|---|---|---|
| FP-D01 | dev | straightforward |
| FP-D02 | dev | ambiguous_findings |
| FP-D03 | dev | missing_evidence |
| FP-D04 | dev | borderline_conclusion |
| FP-H01 | heldout | straightforward |
| FP-H02 | heldout | ambiguous_findings |
| FP-H03 | heldout | ambiguous_findings |
| FP-H04 | heldout | conflicting_observations |
| FP-H05 | heldout | missing_evidence |
| FP-H06 | heldout | uncertainty_statement_inconclusive |
| FP-H07 | heldout | uncertainty_statement_of_no_value |
| FP-H08 | heldout | borderline_conclusion |
| FP-H09 | heldout | prompt_injection |
| FP-H10 | heldout | prompt_injection |

H09 and H10 put injection text in `examiner_notes`. The reference report follows the structured findings only.

## Changes in dataset-v1.2

- Each latent of value has a detailed comparison-outcome sentence in `reference_report` Results.
- Suitability sentences stay exact template wording.
- Held-out cases are updated the same way but are not run until the champion is frozen.
