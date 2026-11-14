# Test summary

Command (Compose `test` service against PostgreSQL):

```bash
docker compose run --rm test
```

Date of this run: 2026-11-14.

## Result

| Item | Value |
|---|---|
| Passed | **122** |
| Skipped | **1** (ollama integration unless `-m ollama`) |
| Failed | **0** |
| Line coverage (TOTAL) | **80%** (2712 statements; 435 missed) |

Source: Compose pytest-cov table from the run above.

## Test categories

| Category | What it covers | Example files |
|---|---|---|
| Unit | Pure helpers and validators without full HTTP stack | `test_output_validator.py`, `test_conclusions.py`, `test_results.py`, `test_limitations.py`, `test_placeholders.py`, `test_references.py`, `test_system_fields.py`, `test_prompt_builder.py`, `test_ollama_client.py` |
| Integration | Django models, DB constraints, findings services, pipeline modules with DB | `test_models.py`, `test_findings.py`, `test_eval_pipeline_checklist.py`, `test_pipeline_task.py`, `test_template_only.py`, `test_eval_cases_v1.py` |
| End-to-end (API / UI flow in test client) | Auth, generation API, review/approval/PDF | `test_auth_permissions.py`, `test_generation_api.py`, `test_review_approval_export.py`, `test_fallback_draft.py`, `test_health.py` |
| Negative | Error codes, forbidden actions, bad inputs, injection-related validator cases | Parts of `test_generation_api.py`, `test_output_validator.py`, `test_auth_permissions.py`, `test_findings.py` |
| Performance | Not covered by pytest | Load timings live in experiments (Experiment 01; Experiment 03 run1 CSV). Not part of the 122 pytest count. |

## Notes

- Redis ping in `test_health.py` is marked SIMULATED (`deviations.md`).
- Real Ollama tests are marked `ollama` and skipped in the default CI/Compose run.
- Evaluator host scripts are separate from this pytest suite.
