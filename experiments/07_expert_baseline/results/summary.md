# Experiment 07 results (technical dry-run)

**Label:** `SIMULATED` agent-driven review/submit/approve.  
**Not** a human examiner baseline. ADR-11 **business gate remains pending**.

Date: 2026-11-18. Cases: `FP-BASE2-*` (findings from FP-D01–D04).

## Generation outcomes

| Case | Planned method | Generate outcome | Effective draft source |
|---|---|---|---|
| FP-BASE2-AI-01 | ai | Job failed `critical_content_missing` (4.17 s) | template-only fallback |
| FP-BASE2-AI-02 | ai | Job failed `critical_content_missing` (6.28 s) | template-only fallback |
| FP-BASE2-TO-01 | template_only | OK (0.047 s) | template_only |
| FP-BASE2-TO-02 | template_only | OK (0.049 s) | template_only |

Both AI attempts failed validators before a draft was saved. The script then used **Create template-only draft** (same fallback an examiner would use). So this run did **not** compare AI-draft correction time vs template-only correction time.

## DraftingSession (BASE2 only)

Source: `sessions_baseline.csv` (system timestamps).

| Case | method | draft→submit s | submit→approve s | open→approve s | edits |
|---|---|---:|---:|---:|---:|
| FP-BASE2-AI-01 | template_only | 1.120 | 0.902 | 2.022 | 0 |
| FP-BASE2-AI-02 | template_only | 1.101 | 15.853 | 16.954 | 0 |
| FP-BASE2-TO-01 | template_only | 1.105 | 60.855 | 61.960 | 0 |
| FP-BASE2-TO-02 | template_only | 1.094 | 45.909 | 47.003 | 0 |

Notes on these times:

- `draft→submit` ≈ 1.1 s includes a fixed 1 s script pause. **Not** human correction time.
- `submit→approve` includes supervisor **login rate-limit waits** (nginx 5/min). **Not** human approval time.
- `edit_count` is 0 because the agent did not edit section text.

## Quality notes

`quality_notes.csv` lists session ids with **empty** quality columns for a human examiner. Do not invent factual-error or readability scores.

## ADR-11 decision from this run

- Cannot claim AI saves examiner time: AI drafts did not pass validators on these two cases.
- Template-only path completed submit → approve on all four cases.
- Keep **template-only as the operating default**; business gate stays **pending** until a human examiner completes a real timed review with quality notes.

## Files

- `run_log.json` — per-case HTTP/timing from the runner  
- `sessions.csv` — all DraftingSession rows  
- `sessions_baseline.csv` — FP-BASE2 only  
- `quality_notes.csv` — empty quality fields  
- `console.txt` — runner console  
