# Champion (development comparison)

**Status: provisional — results not yet meaningful (0% pass for both models).**

- Dataset tag: `dataset-v1.1`
- Code commit: `3b8f0af`
- Champion model: `mistral:7b-instruct-v0.3-q4_K_M`
- Case-level pass rate: 0% (0/4)
- Generation-level pass rate: 0% (0/12)
- invented_fact count: 0
- Generation-time P90: 5.776 s
- Mean distinct drafts per case: 2.75

## Reason

highest case-level pass rate (0% on 4 development cases); fewer invented_fact failures (0 vs 0); lower generation-time P90 (5.776s vs 6.227s)

Held-out cases were not run.

See `diagnosis_dev.md` and `failure_analysis_dev.csv` for why automatic scores are not yet usable.
