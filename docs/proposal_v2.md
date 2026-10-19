# AI-Assisted Forensic Report Generation and Review System

## Section 1 — Project Title and Team Information

**Project title:** AI-Assisted Forensic Report Generation and Review System

**Student name:** Hamdah Majid Al Ali  
**Student ID:** 26021257

## Section 2 — Problem Definition

Forensic experts (examiners) turn verified findings into reports for Criminal Investigation Department (CID) investigators. Section heads review and approve each report. Reports are submitted to court, so every finding, conclusion, and limitation must be worded precisely.

### Current Process

Dubai Police forensic sections work under two ISO standards: ISO/IEC 17020 for inspection work, such as crime scene examination, and ISO/IEC 17025 for laboratory testing. Under these documented procedures, cases arrive by two routes:

- **Scene attendance:** the expert is called to the scene, examines it, and continues the work in the laboratory.
- **Laboratory receipt:** evidence arrives from police stations across Dubai and is examined or tested in the laboratory.

Both routes must be completed, including the report, within **10 working days**, a deadline set by the department. The department tracks the percentage of cases completed on time. The goal is **above 90%**, and scores below 90% are marked red.

**Achievement score (%) = cases completed within 10 working days ÷ total cases assessed × 100**

Scene work and testing use part of the same 10 days, so the report must fit in the remaining time. In my section (forensic engineering), testing and the careful wording of conclusions take the most time. Testing cannot be shortened without affecting quality, so time savings must come from documentation. Wording conclusions is slow because it must match exactly what the results support, neither stronger nor weaker.

Today, reports are written from examination records and notes, using section templates and manual editing. Tools such as Autopsy can export findings ([Autopsy documentation](https://www.sleuthkit.org/autopsy/docs/user-docs/4.19.0/reporting_page.html)), but the expert still organizes the text and limitations by hand. This repeats for every report and every revision. Rushed writing risks omissions and unclear explanations; slow writing risks late cases and delayed findings for CID.

### Evidence

- **Growing workload:** The forensic department handled 35,408 cases in 2017 [(Gulf News, 2018)](https://gulfnews.com/amp/story/uae%2Fdubai-police-hailed-as-serious-crimes-rate-falls-by-15-1.2156360), more than 58,000 forensic tests in 2023 [(Gulf News, 2024)](https://gulfnews.com/uae/dubai-police-conducted-over-58000-forensic-tests-to-solve-cases-in-2023-1.103477012), and more than 81,000 examinations in 2024, with over 650 specialists [(Gulf News, 2025)](https://gulfnews.com/amp/story/uae%2Fgovernment%2Fdubai-police-forensic-department-handles-over-81000-examinations-in-2024-1.500503503). The units differ, but the trend is clearly upward.
- **Population growth:** Dubai reached about 4.58 million residents by the end of 2025, up 7.5% in one year [(Gulf News, 2026)](https://gulfnews.com/amp/story/uae%2Fbiggest-jump-how-dubais-population-crosses-458m-1.500625403), roughly double the 2 million of 2011 [(Khaleej Times, 2025)](https://www.khaleejtimes.com/dubai-population-4-million-residents).
- **International context:** US public crime laboratories received about 3.3 million requests in 2020, with about 710,900 backlogged at year-end [(BJS, 2023)](https://bjs.ojp.gov/library/publications/publicly-funded-forensic-crime-laboratories-2020). NIST's 2025 workshop stressed communicating forensic findings and their limitations clearly [(Koch, 2025, NIST IR 8510sup1)](https://doi.org/10.6028/NIST.IR.8510sup1).
- **Reporting rules:** ISO/IEC 17025:2017 sets requirements for reporting results (clause 7.8). The system must therefore enforce required content, expert review, and approval.
- **Evidence on AI writing:** A randomized trial of an AI police report-writing tool found no time savings [(Adams et al., 2024)](https://link.springer.com/10.1007/s11292-024-09644-7). A forensic case study found that LLMs can assist only when combined with careful proofreading [(Michelet & Breitinger, 2024)](https://doi.org/10.1016/j.fsidi.2023.301683). Time savings cannot be assumed, so this project compares AI drafting with a template-only baseline and keeps expert review central.

The workflow above follows the laboratory's documented ISO/IEC 17020 and 17025 procedures, as applied in my daily work. Section-level reporting times have not been measured for this proposal.

I chose this project to use AI to reduce errors in reports and speed up reporting, as Dubai's population growth increases demand on forensic sections. It suits software engineering because the inputs, AI drafting, permissions, version history, and approval can be built and tested as one workflow.

**Problem Statement:** Growing case volumes and time-consuming report writing put pressure on forensic sections working to a 10-working-day deadline. Sections need to reduce avoidable reporting delays to keep the achievement score above 90%, while keeping findings accurate, limitations preserved, and approval accountable.

## Section 3 — Objectives and Expected Outcomes

**Main objective:** To design and prototype an internally hosted AI-assisted system that drafts forensic reports from verified findings, with expert review and supervisor approval.

**Specific objectives:**

1. Build the complete workflow for the fingerprint report type (must-have), then add more types, including forensic engineering, using configurable templates.
2. Implement permissions, evidence-reference checks, version history, and approval of the exact report version.
3. Integrate a locally hosted LLM, comparing two candidate models in MLflow.
4. Evaluate 12 distinct fictional fingerprint cases (8 held out), including ambiguous, conflicting, missing-evidence, uncertain, and borderline findings, reporting case-level and generation-level results separately.
5. Compare AI-assisted and template-only drafting (mandatory) by total drafting, correction, and approval time, factual errors, omitted limitations, number of edits, and reviewer workload.

**Expected final product:** A working prototype with configurable templates, local LLM integration, automated tests and CI, a Docker Compose setup, a monitoring dashboard, MLflow evaluation results, and technical documentation.

## Section 4 — Target Users, Requirements, and Use Case

### Users

| User | Type | What they do | What they need |
|---|---|---|---|
| Forensic expert (examiner) | Primary | Enters findings, reviews and edits drafts, submits | Correct forms; conclusions and limitations preserved |
| Supervisor (section head) | Primary | Reviews, requests changes, approves | Findings shown beside the draft; version history |
| CID investigator | Secondary | Receives the approved PDF | Clear findings and limitations; no drafts |
| System administrator | Secondary | Manages accounts, services, backups | Restricted, logged privileges |

### Functional Requirements

| ID | Requirement |
|---|---|
| FR1 | **Access control:** Login, with role, section, and case permissions checked on every request. |
| FR2 | **Structured findings:** Enter findings, evidence IDs, conclusions, and limitations; flag missing inputs. |
| FR3 | **AI drafting:** Generate a labelled draft from the approved template and permitted findings only. |
| FR4 | **Review:** Check structure and references; show the draft beside the findings; edit, reject, or regenerate. |
| FR5 | **Versioning:** Keep every input and report version with audit history; never overwrite approved versions. |
| FR6 | **Independent approval:** A different supervisor approves the exact version; no self-approval; edits after approval need new approval. |
| FR7 | **Export:** Only approved versions are exported as PDF. |
| FR8 | **Failure handling:** Show queued and failed status, keep saved work, and allow manual drafting. |
| FR9 | **Configurable report types:** Versioned forms and templates per report type. |

### Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR1 | **Privacy and security:** Data stays inside the police network, encrypted and access-restricted. |
| NFR2 | **Performance:** Support five simultaneous users; latency targets in Section 10. |
| NFR3 | **Reliability:** No lost work or duplicate final reports; backups can be restored. |
| NFR4 | **AI quality:** Critical findings and limitations are always preserved. |
| NFR5 | **Traceability:** Each draft is linked to its input, model, prompt, template, and application versions. |
| NFR6 | **Reproducibility:** Pinned dependencies, tests, and documented setup and rollback. |
| NFR7 | **Usability:** Clear errors, job status, source references, and approval state. |

### Use-Case Flow

Experts use the system in a browser on a work computer, after the examination is complete. Scene work, evidence receipt, and testing stay outside the system.

**Sign in → Select case and report type → Enter verified findings → Validate inputs → Generate draft → Expert checks and edits → Supervisor approves or requests changes → Export approved PDF for CID**

Drafting runs as a background job. The expert sees whether it is queued, processing, completed, or failed, and can keep working meanwhile. A completed job is a draft for review, never an approved report.

## Section 5 — Why Use AI?

Not every part of this problem needs AI:

| Task | Handled by | Why |
|---|---|---|
| Case numbers, names, dates, permissions, approval, PDF export | Conventional software | Rules are clear and values must be exact |
| Turning varied written findings into readable report text | LLM | Wording varies by case; fixed templates cannot phrase every combination naturally |
| Scientific conclusions | Expert only | Legal responsibility; reports go to court |

If a report only inserts fixed fields into fixed sentences, a template is enough. That is why a comparison with template-only drafting is mandatory (Section 8): AI must show real value.

**Technology:** An existing instruction-following LLM, run locally. No model is trained from scratch.

**Limitations:** The model may invent details, drop limitations, or change technical meaning, and review time may cancel some savings. This is why every draft is reviewed by the expert, and why drafting and review time are measured together.

## Section 6 — AI Component and Technical Approach

### Model and Software Stack

- **AI models:** Two candidates served locally by Ollama, both Apache 2.0 licensed: Mistral-7B-Instruct-v0.3 ([model card](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3), 4-bit, about 4.4 GB) and Qwen3-8B ([Ollama page](https://ollama.com/library/qwen3), 4-bit, about 5 GB, with "thinking" mode off). Both are compared on the same development cases in MLflow; the better one is selected and frozen before final evaluation.
- **Application:** Python with Django ([overview](https://www.djangoproject.com/start/)). Django is used instead of FastAPI because it includes login, user roles, forms, and an admin panel, which this system needs for experts and supervisors.
- **Database and queue:** PostgreSQL stores cases, versions, and approvals. Celery with Redis runs AI jobs in the background.
- **Export:** WeasyPrint creates PDFs from application templates ([guide](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html)). Model text is inserted as plain text only.
- **Tools:** Docker Compose, Git, pytest, Ruff, MLflow, Prometheus, and Grafana.

### Inputs and Outputs

- **Input:** report type, verified findings, evidence references, expert conclusions, limitations, and the approved prompt.
- **Output:** structured draft sections with source references. Case numbers and other fixed values are inserted by software, not by the AI.
- **Knowledge:** section templates and terminology. No training data or knowledge base is needed. Evaluation uses fictional reference cases; NIST CFReDS can inform digital examples ([CFReDS](https://www.nist.gov/programs-projects/computer-forensic-reference-data-sets)).

The prompt follows a structured template: context, task, inputs, output format, constraints, and "do not" rules, such as *do not add facts* and *do not strengthen conclusions*.

**Fictional example:**

- **Expert finding:** fingerprint lift E03 from a glass; "insufficient detail for comparison; no identification or exclusion."
- **Acceptable draft:** "Fingerprint lift E03 from the glass at Location A had insufficient detail for comparison. No identification or exclusion could be reached."
- **Automatic fail:** any wording that implies a match. The expert checks the draft; the supervisor approves that exact version.

### Architecture

![Figure 1: System flow](fig1_system_flow.png)

*Figure 1: System flow. The reporting workflow and the isolated evaluation workflow both run inside the police network.*

The model service has no database access and no approval rights. The browser cannot send model instructions or approval status.

### API Contract

| Request | What happens |
|---|---|
| `POST /api/v1/generation-jobs` | Checks permissions and inputs, then queues the job. Returns `202 Accepted` with a job ID. Repeating the same request key returns the same job, so no duplicates are created. |
| `GET /api/v1/generation-jobs/{id}` | Returns the job status, or the draft with its source references. |
| Failure cases | Field-level validation errors; "queue full, retry later"; on timeout or invalid output, the job is marked failed, inputs are kept, and manual drafting stays available. |

A late result never overwrites newer edits, and approval is saved in one database transaction.

![Figure 2: Generation sequence](fig2_generation_sequence.png)

*Figure 2: Sequence for generating one draft.*

### Report States

![Figure 3: Report states](fig3_report_states.png)

*Figure 3: Main report states. A supervisor may instead request changes, returning the report to Draft. Any edit after approval creates a new Draft version that needs fresh approval.*

### Errors and Limitations

Missing fields and unknown references are flagged. Oversized inputs are rejected, never silently cut. Source notes are treated as data, so text inside them cannot override system rules (prompt injection). Quality depends on the inputs, model, language, and discipline.

## Section 7 — Deployment Strategy

### Hosting and Environments

One approved Linux server inside the police network runs all services with Docker Compose: Django, PostgreSQL, Redis, the Celery worker, Ollama, MLflow, Prometheus, and Grafana ([Docker guide](https://docs.docker.com/engine/install/ubuntu/)). Users connect over HTTPS from work computers. No case data is sent to external AI or cloud services.

| Environment | Data | Purpose |
|---|---|---|
| Development | Fictional cases | Build features and run first checks |
| Testing | Versioned fictional reference cases | Correctness, load, security, and recovery tests |
| Production | Authorized cases | Restricted access, backups, monitoring, controlled releases |

### Resources and Cost

- **Hardware:** an existing workstation with about 32 GB RAM and a GPU with about 12 GB memory; about 100 GB storage plus backup.
- **Effort:** about 100–140 hours of my own development time (roughly 11–16 hours per week), 15–25 expert hours, and 4–8 IT hours.
- **Direct cost:** AED 0. All components are open source and run locally, with no paid AI APIs or cloud hosting.

### Scalability

Using the rule *model memory ≈ parameters × bytes per parameter*, an 8B model at 4-bit needs about 8 × 0.5 = 4 GB for its weights, plus working memory. This fits on one 12 GB GPU, so data, tensor, or pipeline parallelism is not needed.

The system starts with one model instance and a bounded queue. When the queue is full, inputs are kept and the user can retry or draft manually. A second model replica or a larger GPU is added only if monitoring shows it is needed. IT keeps backups and tests restoring them.

### AI Governance

- **Responsibility:** The system owner authorizes releases. Supervisors approve templates. Experts verify drafts. A different supervisor approves each final report.
- **AI may:** organize and phrase text. **AI may not:** make conclusions, change evidence, or approve or release reports.
- **Human review:** every sentence of every draft.
- **Labelling:** AI drafts are labelled, and generation details are kept with each version.
- **Errors:** Serious errors suspend AI drafting. Corrections to released reports follow notification procedures.
- **Changes:** Under ISO/IEC 17025, software used in casework must be validated before use (clause 7.11). Each new model, prompt, or template is re-validated using the Section 8 and 9 evaluation.
- **External data:** No case data leaves the network; only fictional or public data is used elsewhere.

## Section 8 — Testing Strategy

Tests use pytest, Ruff, and pytest-cov, run automatically by **GitLab CI on an internal server**. Tests use fictional data and a separate database. Simulated AI responses test failure cases. AI-generated code is reviewed and tested like any other code.

| Level | What is tested |
|---|---|
| **Unit** | Forms, templates, permissions, references, versioning, approval, export, and queue timeouts. Target: **at least 80% code coverage**, and 100% of critical checks passing (for example, self-approval blocked; an edit cancels approval). |
| **Integration** | Frontend–backend (API contract, repeated requests, permission bypass); backend–database (transactions, concurrent edits); backend–AI (formats, timeouts, invalid output); queue–worker (duplicates, late results). |
| **System** | The full expert → supervisor → export workflow, including requested changes, AI outage with manual fallback, backup restoration, and no external data transfer. |
| **AI-specific** | Invented facts, omissions, changed measurements, lost uncertainty, and accusing wording; empty, contradictory, or oversized inputs; prompt injection hidden in notes; fairness checks with irrelevant personal details swapped. |
| **Performance** | 5 users normally, 10 under stress, and a 30-minute run. Measures queue wait, generation time, memory, and failures. |

### Test Data and Scoring

Drafting the same case several times does not create independent tests, so the evaluation is built on **distinct cases**. The must-have fingerprint type uses **12 fictional cases: 4 for development and 8 held out** for the final test. I write the cases, and a fingerprint expert checks them for realism. The model and prompt are frozen before the held-out cases are tested. The other report types use two demonstration cases each to show that their templates work.

The cases are deliberately varied, so the evaluation covers the hard situations, not only easy ones:

| Category | Fictional example | Development | Held out |
|---|---|---|---|
| Straightforward | Clear identification with sufficient detail | 1 | 1 |
| Ambiguous findings | Partial print with some features unclear | 1 | 2 |
| Conflicting observations | Two lifts from the same item give different results | — | 1 |
| Missing evidence | An expected lift was not recovered or was damaged | 1 | 1 |
| Uncertainty statements | "Insufficient detail; no identification or exclusion" | — | 2 |
| Borderline conclusions | Detail close to the threshold for comparison | 1 | 1 |

Each draft is scored against the expert-approved reference:

- **Supported claim:** matches the findings, with the right evidence and level of certainty. Rephrasing is fine; adding facts or strengthening a conclusion is not.
- **Critical content:** identifiers, names, dates, locations, findings, measurements, conclusions, and limitations. Any error here fails the draft. For example, changing "no conclusion" into an identification is an automatic fail.

Each case is drafted three times. The repetitions measure **consistency only**; they are not counted as extra cases. Results are reported at two levels:

- **Case level (main result):** a case passes only if **all three drafts** keep every critical item correct.
- **Generation level:** the percentage of all drafts that pass, and how consistent the three drafts of each case are.

Both levels are reported by category, so weak spots (for example, borderline conclusions) are visible.

### Baseline Comparison (Mandatory)

The project's main justification is that AI drafting saves effort without lowering quality, so this comparison is mandatory. Experts prepare reports for held-out-style cases with both methods: half with AI drafting and half with templates only, in a balanced order, so each expert uses both. It runs with the experts available (target 3–5), and the sample size is stated openly.

| Measure | How it is collected |
|---|---|
| **Total time** = drafting + correction + supervisor approval | Timestamps recorded by the system |
| Factual errors in the submitted report | Scored against the reference case |
| Omitted limitations | Scored against the reference case |
| Number of edits | Counted from the version history |
| Reviewer workload | Supervisor review time and number of change requests |

The system records these measures automatically, so the study does not depend on manual timing. AI drafting is justified only if total time is lower with no increase in errors or omitted limitations. If not, the result is reported honestly: templates alone are sufficient.

## Section 9 — MLOps and Lifecycle Management

### Lifecycle (LLMOps)

The model is not trained or fine-tuned. The system improves by changing the prompt, template, or model, and every change is tested first:

**Prepare test cases → Compare versions in MLflow → Pass quality gates → Release → Monitor → Improve or roll back**

Development cases are used to try changes; held-out cases are used for the final check.

**Tools:** MLflow Tracking, self-hosted with its own database and protected artifact storage ([MLflow self-hosting](https://mlflow.org/docs/latest/self-hosting)). Ollama serves the model, and Git versions the code. Seldon and Airflow are not needed, because there is only one model and no training pipeline.

### Versioning

| What | How |
|---|---|
| Code, tests, configuration, prompts, templates | Git with GitHub flow: one branch per feature, a pull request, review, green CI, then merge. Releases are tagged. Secrets are never committed. |
| Models | Exact name, quantization, and checksum, stored internally |
| Datasets | Versioned fictional reference cases |
| Drafts | Each linked to its input, code commit, model, prompt, and template versions |
| Releases | A manifest links all versions, for example app 1.0.0 + model checksum + prompt 1.2 + template 2.0 + dataset 1.0 + MLflow run. The approved release is recorded as the **champion** version. |

### Reproducibility

The repository includes a README, `environment.yml` (or `pyproject.toml` with a lock file), a `.env.example` without secrets, and a Docker Compose file with pinned image versions. A new team member can:

**Clone the release tag → Verify model checksums → Add local secrets → Start Docker Compose and load fictional data → Run tests and a sample workflow**

Another person tests this on a clean machine. Each MLflow run records the temperature and random seed, so runs can be repeated, although the exact wording may still vary.

### Quality Gates

A change becomes a release candidate only when all required gates pass:

| Gate | What is checked | Blocks release if |
|---|---|---|
| **Data** | Required fields and valid references | Invalid inputs reach the model |
| **Model** | Factual support and critical content | Below 95% support, or any critical error |
| **Fairness / safety** | Neutral wording; prompt-injection tests | Biased wording, or an injection succeeds |
| **System** | Latency, memory, and failures | P90 generation time above 120 s, or out-of-memory |
| **Business** | Total drafting, correction, and approval time vs. template-only | Reported to the system owner to inform the release decision |

### Updates and Controlled Release

**Change → CI checks (Ruff, pytest) → MLflow evaluation → Quality gates → Expert review → Owner approval → Deploy → Monitor**

Changes to the model, prompt, template, or Ollama version all go through this path on the same test cases. If monitoring finds a problem, the previous release manifest is restored without losing any case or audit history. One rollback will be demonstrated. Rollback is not a failure; it is a designed safety mechanism.

### Experiment Tracking

Each MLflow run records:

- **Parameters:** model, prompt, template, and dataset versions, code commit, temperature, seed, hardware, and the reason for the change.
- **Metrics:** factual support, omissions, critical errors, readability, generation time, and memory.
- **Artifacts:** fictional outputs, scores, charts, and the release manifest.
- **Decision:** accepted or rejected, with expert comments.

Two comparisons will be shown: Mistral-7B vs. Qwen3-8B, and the baseline prompt vs. a prompt designed to preserve limitations. Real case contents are never logged in MLflow.

## Section 10 — Monitoring and Evaluation

### What Is Monitored

| Area | Measures | Reviewed by |
|---|---|---|
| **System** | Availability, errors, P95 latency, queue length, CPU/RAM/GPU use | IT, daily |
| **AI quality** | Unsupported claims, omissions, altered findings, corrections | Experts and supervisors, weekly |
| **Data** | Missing or invalid fields, oversized inputs, changes in report mix or language (drift) | Monthly |
| **Model** | Quality compared with the approved baseline; bias checks with fictional cases | Monthly |

Prometheus collects metrics from Django, the worker, and the server, and Grafana shows them on dashboards with alerts. Logs exclude report contents. Critical issues, such as approval bypass or an altered finding, are investigated immediately. Declining quality leads to review and possible rollback.

### Evaluation Criteria

| ID | Metric | Target |
|---|---|---|
| EC1 | Functionality | All FR1–FR9 acceptance tests pass; a new template is added without code changes |
| EC2 | Tests and security | At least 95% of tests pass; all critical tests pass; 0 critical defects |
| EC3 | Factual support | Generation level: at least 95% of claims supported. Case level: every held-out case keeps all critical content in all three drafts |
| EC4 | Readability | At least 90% of drafts pass the checklist; at least 7 of 8 held-out cases pass in all three drafts |
| EC5 | Application response | P95 under 3 seconds with 5 users |
| EC6 | Generation speed | P90 under 120 seconds (timeout 180 seconds) |
| EC7 | Reliability | At least 35 of 36 requests produce valid drafts |
| EC8 | Stability | 30-minute run with no crash, out-of-memory, or lost work |
| EC9 | Reproducibility | Another person sets up the system from the documentation |
| EC10 | Usability and benefit | At least 80% of tasks completed unaided; lower total time (drafting + correction + approval) than template-only, with no more factual errors or omitted limitations |

These targets suit a student prototype and are confirmed after the first hardware benchmark. The 95% target applies to drafts only; approved final reports must have zero known errors. Results are reported at case level and generation level, by difficulty category, separating development and held-out cases, with raw counts. Charts are made with Pandas and plotnine and saved in MLflow. If later used in operation, the achievement score from Section 2 would be tracked against the 90% goal.

## Section 11 — Privacy and Responsible AI

### Privacy

- **Data collected:** names, case references, and findings, which may include biometric or health information. Only task-relevant data is collected.
- **Storage:** encrypted police storage for cases, drafts, logs, temporary files, and backups.
- **Access:** experts see their assigned cases, supervisors their section, CID approved reports only, and administrators the minimum needed.
- **Retention:** set by records personnel; temporary files are deleted when no longer needed.
- **External AI:** none. The model runs locally and is never trained on case data.
- **Anonymization:** names are replaced with placeholders where practical (pseudonymization, not full anonymity). Development uses fictional data only.

### Responsible AI

- **Fairness:** neutral language is required, tested with fictional cases where irrelevant personal details are swapped.
- **Accuracy and explainability:** source findings are shown beside every draft, so each sentence can be checked.
- **Court use:** reports are submitted to court, and the signing expert may be asked to explain any statement. The expert must be able to defend every sentence, so AI text is only ever a draft, and generation records and edits are kept in case disclosure is required.
- **Transparency:** AI drafts are labelled, and generation details are kept.
- **Human oversight:** experts verify drafts; a different supervisor approves the exact version.
- **Misuse:** tests cover invented inputs, hidden uncertainty, prompt injection, and drafts presented as final. Reviewers are trained to check evidence, not polished wording.
- **Safety:** known errors are fixed before release, AI drafting can be suspended, and manual drafting is always available.

## Section 12 — Project Scope and Limitations

### Report Types and Language

1. **Fingerprint examination (must-have, fully evaluated):** presents supplied observations, conclusions, and limitations; does not compare prints.
2. **Digital evidence (demonstration):** organizes verified findings; does not inspect devices.
3. **Questioned documents (demonstration):** presents supplied methods and conclusions; does not analyze handwriting.
4. **Forensic engineering (my own discipline):** presents the expert's engineering findings, measurements, and conclusions; does not perform calculations or determine causes. It is added as a new template without code changes, which demonstrates configurability (FR9, EC1).

**Why English only:** Real reports are bilingual. Instrument results and numbers are in English, while names, dates, and final conclusions are in Arabic. The prototype uses English only, to keep the scope achievable and the quality measures consistent, because the models' Arabic quality has not been tested. Arabic support, especially for conclusions, is the main next step and needs its own evaluation.

### In Scope and Out of Scope

**In scope:** the Django/PostgreSQL prototype with the FR1–FR9 workflow, Celery/Redis queue, two candidate models (one selected), configurable templates, version history, independent approval, PDF export, manual fallback, monitoring, rollback, MLflow comparisons, and documented setup.

**Out of scope:**

- Evidence examination or automated forensic analysis.
- AI-made conclusions, guilt assessment, or automatic release.
- Model training or fine-tuning.
- Links to live case-management, laboratory instruments, or CID systems.
- Mobile apps, scanning, digital signatures, and Arabic support.
- Organization-wide rollout and accreditation.

### Timeline

The project follows an iterative (Agile-style) approach: four two-week iterations, each ending with a working, tested increment.

| Dates (2026) | Iteration | Main deliverables |
|---|---|---|
| 5–18 Oct | 1. Foundation | Repository, Docker Compose, CI; data model; login and permissions (FR1); forms and templates (FR2, FR9) |
| 19 Oct–1 Nov | 2. AI drafting | Ollama, queue, and worker (FR3); review screen (FR4); 12 fictional fingerprint cases written and checked |
| 2–15 Nov | 3. Review and evaluation | Versioning, approval, PDF export, failure handling (FR5–FR8); MLflow comparisons; model selected |
| 16–29 Nov | 4. Testing and operations | Held-out evaluation; baseline comparison with experts; integration, system, and performance tests; monitoring; rollback demo |
| 30 Nov–4 Dec | Final week | Documentation, final report, demonstration, submission |

### Priorities

- **Must have:** the full FR1–FR9 workflow for fingerprint reports, evaluated on 12 distinct cases; the baseline comparison with template-only drafting; MLflow comparisons; CI tests; Docker Compose setup; monitoring; one rollback demo.
- **Should have:** the forensic engineering template (configurability demo); digital-evidence and questioned-document demonstrations; backup-restoration demo; 10-user stress test.
- **Could have:** full evaluation of other report types, such as forensic engineering; more experts in the baseline comparison.

### Limitations

- **Prototype only:** fictional cases are used; real use needs organizational approval and further validation.
- **Models:** selected for evaluation, not yet proven suitable for forensic reporting.
- **Fictional materials:** templates and examples are not official Dubai Police formats.
- **Small sample:** 12 cases (36 drafts) support early conclusions only.
- **Expert availability:** the baseline comparison runs with the experts available, and the sample size is stated. Any assessment that cannot be done is reported as "not evaluated," never assumed successful.
- **Real impact:** the prototype can measure time savings on test cases, but cannot prove an improvement in the real achievement score.

## Section 13 — Success Criteria

The project is successful if the must-have scope meets these criteria:

1. **Working workflow:** FR1–FR9 pass all acceptance tests, including requested changes and independent approval (EC1, EC2).
2. **AI quality:** factual-support, critical-content, and readability targets are met at both case level and generation level (EC3, EC4).
3. **Reliable operation:** response, reliability, and stability targets are met (EC5–EC8).
4. **Privacy and traceability:** all access and approval tests pass, and every draft keeps its version and audit links (EC2, NFR1, NFR5).
5. **Reproducible handover:** another person sets up the system, and two MLflow comparisons are documented (EC9).
6. **Measured benefit:** the mandatory baseline comparison reports total time, factual errors, omitted limitations, edits, and reviewer workload against template-only drafting (EC10).

Critical quality or security failures cannot be offset by good averages or fast responses.
