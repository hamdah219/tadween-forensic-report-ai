# Champion (development comparison)

- Dataset tag: `dataset-v1.2`
- Prompt version: `fingerprint/v2`
- Validators tag: `validators_v2`
- Comparison commit: see git history after diagnosis fixes
- Champion model: `qwen3:8b`
- Case-level pass rate: 100% (4/4)
- Generation-level pass rate: 100% (12/12)
- invented_fact count: 0
- Generation-time P90: 7.36 s
- Mean distinct drafts per case: 2

## Reason

Highest case-level pass rate (100% on 4 development cases). Mistral was 25% (V7 "match" and V9 invented-number failures on some seeds).

Held-out cases were not run.
