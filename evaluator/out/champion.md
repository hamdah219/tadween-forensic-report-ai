# Champion (frozen)

- Dataset tag: `dataset-v1.2`
- Prompt version: `fingerprint/v2`
- Validators tag: `validators_v2`
- Template version: `fingerprint/v2` (`templates/fingerprint/v2.json`)
- Champion model: `qwen3:8b`
- Ollama model ID: `500a1f067a9f`
- Development case-level pass rate: 100% (4/4)
- Development generation-level pass rate: 100% (12/12)
- Development invented_fact count: 0
- Development generation-time P90: 7.36 s
- Development mean distinct drafts per case: 2
- Status: **frozen** before held-out evaluation

## Reason

Highest case-level pass rate on the four development cases (100%). Mistral was 25% (V7 "match" and V9 invented-number failures on some seeds).

No prompt, validator, template, scorer, or dataset changes are allowed after held-out results are seen. Needed fixes are future work only.
