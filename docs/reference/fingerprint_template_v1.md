# Fingerprint Examination Report — Template v1

Example wording based on the DOJ Uniform Language for Testimony and Reports (ULTR) for latent prints. The laboratory SOP wording replaces it where they differ. The structure stays the same.

## Part A — Section headings (fixed order)

1. Report header
2. Request and purpose
3. Items received
4. Examination method
5. Results
6. Conclusions (expert opinion)
7. Limitations and qualifications
8. Review and authorisation
9. Appendices (out of scope for the prototype)

## Part B — Form fields

| Section | Field | Type | Required | Filled by | AI may draft? |
|---|---|---|---|---|---|
| 1. Header | Report title ("Fingerprint Examination Report") | fixed text | Yes | Template | No |
| 1. Header | Report number (unique) | ID | Yes | System | No |
| 1. Header | Case / reference number | text | Yes | Examiner (manual entry in the prototype) | No |
| 1. Header | Laboratory name and section | fixed text | Yes | Template | No |
| 1. Header | Accreditation statement | fixed text | Yes | Template | No |
| 1. Header | Date of issue | date | Yes | System on approval | No |
| 1. Header | Page "x of y" and end-of-report marker | auto | Yes | System | No |
| 2. Request | Requesting agency / unit | text | Yes | Examiner (manual entry in the prototype) | No |
| 2. Request | Request date and reference | date / text | Yes | Examiner (manual entry in the prototype) | No |
| 2. Request | Examination requested | text | Yes | Examiner | Wording only |
| 2. Request | Background information supplied, with its source | text | If any | Examiner | Wording only |
| 3. Items | Item ID | ID | Yes | Examiner | No |
| 3. Items | Description (lifted latent, photograph, ten-print card) | text | Yes | Examiner | Wording only |
| 3. Items | Condition / seal on receipt | text | Yes | Examiner | Wording only |
| 3. Items | Date received; chain-of-custody reference | date / ref | Yes | Examiner (manual entry in the prototype) | No |
| 3. Items | Reference prints: person ID, finger/palm positions | text | If comparison | Examiner | No |
| 4. Method | Method / SOP reference (ACE-V) | dropdown | Yes | Examiner | No |
| 4. Method | Development or enhancement techniques used | multi-select | If applied | Examiner | Wording only |
| 4. Method | Equipment / imaging system | text | Optional | Examiner | No (only equipment entered here may appear in the report) |
| 4. Method | Database search (AFIS) and outcome | dropdown + text | If applied | Examiner | Wording only |
| 4. Method | Examiner name; verifier name | text | Yes | System | No |
| 4. Method | Verification outcome | dropdown: agreed / disagreed | Yes | Verifier | No |
| 4. Method | Blind verification | dropdown: yes / no | Yes | Verifier | No |
| 4. Method | Disagreement resolution | text | If disagreed | Supervisor | No |
| 4. Method | Dates of examination | date range | Yes | Examiner | No |
| 4. Method | Deviations from method | text | If any | Examiner | Wording only |
| 5. Results | Per latent: latent ID and location on item | text | Yes | Examiner | Wording only |
| 5. Results | Suitability: of value / of no value for comparison | dropdown | Yes | Examiner | No |
| 5. Results | Compared against (which reference, which positions) | text | If of value | Examiner | Wording only |
| 6. Conclusions | Per latent of value: conclusion category | controlled list (Part C) | Yes | Examiner only | No |
| 6. Conclusions | Conclusion statement | controlled phrase + IDs | Yes | Template | No |
| 6. Conclusions | Reason for inconclusive | dropdown + text | If inconclusive | Examiner | No |
| 7. Limitations | Standard limitation statements | fixed text | Yes | Template | No |
| 7. Limitations | Case-specific limitations | text | If any | Examiner | Wording only (must be kept) |
| 8. Review | Technical reviewer; date | text / date | Yes | System | No |
| 8. Review | Administrative reviewer; date | text / date | Yes | System | No |
| 8. Review | Authorised by (signatory) | text | Yes | Supervisor | No |
| 8. Review | Amendment history (supersedes report no., reason) | text | If reissued | System | No |
| 8. Review | Drafting assistance disclosure | fixed text | Per laboratory policy | Template | No |
| 9. Appendices | Images, charted comparisons, item photos | attachments | Out of scope for the prototype | — | No |

## Part C — Conclusion phrases

### Suitability (used in Results, not Conclusions)
- "Latent print [L-ID] is of value for comparison."
- "Latent print [L-ID] is of no value for comparison."

### Conclusion categories (per latent of value)
- **Source identification:** "Latent print [L-ID] on item [I-ID] and the [finger position] of [reference ID] originated from the same source."
- **Source exclusion:** "Latent print [L-ID] and the reference prints of [reference ID] originated from different sources."
- **Inconclusive:** "The examiner was unable to identify or exclude [reference ID] as the source of latent print [L-ID]." A reason is required.

### Inconclusive reasons (dropdown)
- Insufficient quality or clarity.
- Reference prints missing the areas needed (state which, for example palms or fingertips).
- Distortion.
- Other (free text).

### Standard limitation statements (fixed)
- "Results relate only to the items examined."
- Laboratory standard limitations per SOP.

### Prohibited phrases (the review step flags these)
- "individualize" or "individualization"
- "to the exclusion of all other sources"
- claims that the examination is infallible or has a zero error rate
- the examiner's career count of examinations as support for a conclusion
- "match", "100% certain", "positive identification", "scientific certainty"

## Part D — Review checks
1. Every latent of value has exactly one conclusion.
2. Each conclusion phrase matches its category word for word.
3. Every inconclusive has a stated reason.
4. No prohibited phrase appears anywhere in the report.

The conclusion category is selected by the examiner. The AI never generates or changes it.
