# First real AI draft: false-negative evidence

Date: 2026-11-13  
Case: FP-TEST-2026-001 (glass tumbler, fictional)  
Job: `b2b96628-6f34-4f04-aa43-24259e7a5139`  
Model: `mistral:7b-instruct-v0.3-q4_K_M`  
Source: `ai_draft` version 1  
Wall time: 4.499 s (`total_duration_ms` 4477, `prompt_eval_count` 881, `eval_count` 304)

## Validator result (at the time)

`validate_all` returned **pass** (V1–V9). That was a false negative for the three problems below: the draft was stored as completed even though conclusion language leaked into Results, Limitations were duplicated with interpretation, and the examiner name/date came from the model instead of system fields.

## Draft text (before the fixes)

### Items Received

The evidence item received is a sealed bag containing a glass tumbler from kitchen counter Loc A (E01).

### Examination

The examination of E01 was conducted by Ali Hassan on 2026-03-15. The glass tumbler was subjected to cyanoacrylate fuming and BY40 development, resulting in the development of two latents.

### Results

Latent L1, located on the rim of the glass tumbler, was partially smeared and of no value for comparison. Latent L2, located on the lower body of the glass tumbler, was clear and provided a source identification to R-01, right thumb. The identification was blind verified.

### Conclusions

Latent print L2 on item E01 and the right thumb of R-01 originated from the same source.

### Limitations

The smearing on latent L1 may have resulted from handling before recovery, which could potentially limit its comparability. Results relate only to the items examined. Laboratory standard limitations per SOP. Smearing on latent L1 may have resulted from handling before recovery.

## Three problems

| # | Problem | Why the old validators missed it | Fix |
|---|---|---|---|
| 1 | Results stated a conclusion: "provided a source identification to R-01" | V5 only checked the Conclusions phrase match. Narrative sections were not scanned for conclusion terms. | Extend V5: narrative sections must not contain identification / identified / exclusion / excluded / same source / different sources / inconclusive → `critical_content_missing`. |
| 2 | Limitations appeared twice (paraphrase with interpretation, then the exact case-specific sentence) | V8 only required that the case-specific string appear somewhere. Duplicates and added interpretation were allowed. | Assemble Limitations in software from template standards + the examiner's case-specific text once. Prompt: state each case-specific limitation once, without adding interpretation. |
| 3 | Examiner name and examination date were written by the model from free-text notes | V9 did not treat person names as invented facts. System fields were not separated from the model payload. | Keep examiner name, verifier name, and examination date out of the model. Software inserts "Examined by \<examiner\> on \<date\>; verified by \<verifier\>." V9 fails on a person name that is not a placeholder and not in the findings. |
