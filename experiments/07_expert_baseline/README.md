# Experiment 07 — expert baseline (AI vs template-only)

Question: for the same fictional fingerprint cases, does AI drafting reduce total drafting + correction + approval time without worse quality than template-only?

This is the ADR-11 **business gate**. It needs a human examiner. Do not invent times or quality scores.

## Status

**Not run yet.** `releases/evidence-v1.0.0.json` still has `business: pending`.

Existing `DraftingSession` rows from load tests are not a baseline (many never submitted/approved).

## What to measure

Per architecture (`drafting_session`):

| Field | Meaning |
|---|---|
| method | `ai` or `template_only` |
| opened_at → submitted_at | expert drafting + correction time |
| submitted_at → approved_at | wait / approval time (other supervisor) |
| edit_count | expert edits before submit |
| change_request_count | supervisor change requests |

Plus human quality notes (factual errors, omitted limitations). Leave empty until the examiner fills them.

## Procedure (small sample)

Use distinct cases (for example two AI, two template-only), same expert, different supervisor for approval.

1. Stack healthy; seed users ready (`expert1`, `supervisor1`).
2. For each case, set the path:
   - **AI:** `AI_DRAFTING_ENABLED=true`, Generate draft.
   - **Template-only:** Create template-only draft (or flag off).
3. Expert opens review, edits as needed, submits. Do not rush the clock.
4. Other user (`supervisor1`) approves or requests changes.
5. Export sessions:

```bash
# from repository root
python3 experiments/07_expert_baseline/export_sessions.py \
  --out experiments/07_expert_baseline/results/sessions.csv
```

6. Examiner fills quality columns in `results/quality_notes.csv` (copy from `quality_notes.template.csv`). Never auto-fill those columns.
7. Summarise means in `results/summary.md` from the measured CSV only.
8. If evidence is updated later, write a **new** evidence file (do not silently rewrite held-out freeze artefacts).

## Decision rule (ADR-11)

If AI shows no time benefit without lower quality, keep `AI_DRAFTING_ENABLED=false` as the operating default.
