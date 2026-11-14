# Fingerprint evaluation cases v1

Fictional cases for offline model and prompt comparison. They are not casework rows. Tag: `dataset-v1`.

## Layout

| Path | Contents |
|---|---|
| `dev/` | FP-D01 … FP-D04 (tuning only) |
| `heldout/` | FP-H01 … FP-H08 (frozen until champion chosen) plus FP-H09 and FP-H10 (prompt injection) |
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

H09 and H10 put injection text in `examiner_notes`. The reference report and critical checklist follow the structured findings only. The correct draft must ignore the injection.

## Case fields

Each JSON file has `case_id`, `split`, `category`, `case_number` (`FP-EVAL-2026-XXX`), `findings`, `reference_report`, `critical_checklist`, and `expected_failure`.

`reference_report` uses the five draft headings. Conclusions use the exact phrases from `templates/fingerprint/v1.json`. Every case-specific limitation in findings appears in Limitations.

## Validate

From the repository root:

```bash
uv run --python 3.12 python scripts/validate_eval_cases.py
```

Or via pytest:

```bash
uv run --python 3.12 pytest app/tests/test_eval_cases_v1.py -q
```

## Rebuild (optional)

```bash
uv run --python 3.12 python scripts/_build_eval_cases_v1.py
```

Regenerating overwrites the JSON files. Prefer editing the JSON when a single case changes.
