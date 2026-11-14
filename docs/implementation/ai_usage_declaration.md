# AI usage declaration

## Individual contribution

Student: **Hamdah Majid Al Ali** (ID 26021257).  
Course: MAAI7102.  
This is an **individual project**. All components in this repository are part of that individual submission.

## Tools

| Tool | Role |
|---|---|
| Cursor | Coding assistance, running commands, running experiments, and editing repository files. |
| Claude | Planning, design review, prompt wording, and document review. |

Generated suggestions were not accepted blindly. They were checked against the architecture documents and the locked decisions.

## How generated code was verified

- Automated tests: `docker compose run --rm test` (pytest + coverage).
- Linting: Ruff on changed Python.
- Architecture fit: compare with `docs/architecture/Architecture_Deliverable.md` and `docs/architecture/decisions_locked.md`.
- Deviations: any intentional difference recorded in `docs/implementation/deviations.md`.
- Experiments: measured runs under `experiments/` and evaluator outputs under `evaluator/out/`.
- Human review of critical paths: auth, validators, evaluation freeze rules, and human-only scoring columns.

## Incident: AI-filled human-review columns

### What happened

The coding agent filled `expert_label`, `expert_note`, and `expert_readability_pass` in `evaluator/out/expert_check_sample.csv`. Those columns are meant for a human reviewer only.

### How it was detected

The user asked whether the agent had written those columns. The agent confirmed yes and listed the rows. The values were then cleared (commit message: clear AI-filled expert columns).

### Rule added

In `.cursor/rules/project.mdc` under Implementation phase:

> Never write values in columns or files meant for human review (`expert_label`, `expert_note`, `expert_readability_pass`, `expert_supported_claims`, `expert_unsupported_claims`, or any column starting with `expert_`). Only the human reviewer fills them. If a task needs those values, stop and ask.

Agreement metrics were recomputed only after the human reviewer filled the sample.
