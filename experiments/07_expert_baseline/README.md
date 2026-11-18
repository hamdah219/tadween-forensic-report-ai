# Experiment 07 — expert baseline (AI vs template-only)

Question: for the same fictional fingerprint cases, does AI drafting reduce total drafting + correction + approval time without worse quality than template-only?

This is the ADR-11 **business gate**. A completed gate needs a **human examiner**. Do not invent times or quality scores.

## Status

**Technical dry-run done (SIMULATED).** See `results/summary.md`.

| Item | Status |
|---|---|
| Instrumented path (generate → review → submit → approve) | Ran on `FP-BASE2-*` |
| AI drafts usable for correction timing | **No** — both AI jobs failed `critical_content_missing`; template-only fallback used |
| Human correction / quality notes | **Not filled** (`quality_notes.csv` empty expert columns) |
| ADR-11 business gate | Still **pending** |

`releases/evidence-v1.0.0.json` is unchanged (`business: pending`).

## What to measure (human run)

Per architecture (`drafting_session`):

| Field | Meaning |
|---|---|
| method | `ai` or `template_only` |
| opened_at → submitted_at | expert drafting + correction time |
| submitted_at → approved_at | wait / approval time (other supervisor) |
| edit_count | expert edits before submit |
| change_request_count | supervisor change requests |

Plus human quality notes. Never auto-fill those columns.

## Commands

```bash
# technical dry-run (SIMULATED review timing)
python3 experiments/07_expert_baseline/run_baseline.py

# export sessions after any run
python3 experiments/07_expert_baseline/export_sessions.py \
  --out experiments/07_expert_baseline/results/sessions.csv
```

## Decision rule (ADR-11)

If AI shows no time benefit without lower quality, keep `AI_DRAFTING_ENABLED=false` as the operating default.

This dry-run supports that default: AI did not produce valid drafts on the two AI-planned cases.
