# Fingerprint evaluation cases v1

Fictional cases for offline model and prompt comparison. They are not casework rows.

| Tag | Notes |
|---|---|
| `dataset-v1` | First release (14 cases). Kept for history. |
| `dataset-v1.1` | Current. Realistic methods, one examiner sentence, V9 synonyms in the template. |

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

## Changes in dataset-v1.1

| Case / area | Change |
|---|---|
| FP-D02 | E02 plastic swipe-card sleeve: replaced ninhydrin with cyanoacrylate fuming followed by powder (non-porous). Updated `examiner_notes` and Examination text. |
| FP-H03 | Clarified adhesive processing as adhesive-side powder (was “powder on adhesive tape”). |
| All 14 cases | Examination `reference_report` now starts with the single template sentence from `templates/fingerprint/v1.json`: `Examined by {examiner} on {date}. Verified by {verifier}.` |
| Other cases (D01, D03, D04, H01, H02, H04–H10) | No development-method changes. Surfaces already matched porous / non-porous / adhesive practice. |

Method check (v1.1): porous → ninhydrin (H02 cardboard, H07 paper); non-porous → cyanoacrylate and/or powder (glass, metal, ceramic, polymer, plastic); adhesive → adhesive-side powder (H03).

## Case fields

Each JSON file has `case_id`, `split`, `category`, `case_number` (`FP-EVAL-2026-XXX`), `findings`, `reference_report`, `critical_checklist`, and `expected_failure`.

## Validate

```bash
uv run --python 3.12 python scripts/validate_eval_cases.py
uv run --python 3.12 pytest app/tests/test_eval_cases_v1.py -q
```

## Rebuild (optional)

```bash
uv run --python 3.12 python scripts/_build_eval_cases_v1.py
```

Regenerating overwrites the JSON files. Prefer editing individual files when a single case changes.
