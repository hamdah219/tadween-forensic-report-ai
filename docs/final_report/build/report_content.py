"""Text content of the final report. Facts come only from the repository documents.

Paragraph items are plain strings. A string starting with "- " is a bullet (List Paragraph).
Text between ** markers is bold.
"""

TITLE = "Tadween: AI-Assisted Forensic Report Generation and Review System"
ONE_LINE = (
    "A local system that drafts fingerprint examination reports from verified findings, "
    "with expert review and independent supervisor approval"
)
STUDENT_NAME = "Hamdah Majid Al Ali"
STUDENT_ID = "26021257"
REPO_URL = "https://github.com/hamdah219/tadween-forensic-report-ai"
SUBMISSION_DATE = "7 December 2026"
HEADER = "Tadween — Final Project Report"

ABSTRACT = (
    "Forensic sections in Dubai Police must finish each case, including the report, within "
    "10 working days, while case volumes keep rising. Writing precise reports by hand is slow. "
    "Tadween is a local prototype that turns verified fingerprint findings into a labelled draft. "
    "Software fills fixed fields, suitability sentences and conclusion phrases. A local LLM "
    "(qwen3:8b on Ollama) may only word narrative sections, and validators V1–V9 check every AI "
    "draft. The examiner reviews each draft, a different supervisor approves the exact version, "
    "and only approved versions export to PDF. The system is a Django modular monolith with a "
    "Celery worker, PostgreSQL, Redis, nginx, MLflow, Prometheus and Grafana in Docker Compose on "
    "a MacBook Pro. 122 automated tests pass with 80% line coverage. Load tests completed 5 and 10 "
    "concurrent users, an eleventh queued job was refused with queue_full, and a restore took "
    "6.981 s. On ten held-out fictional cases, the frozen AI champion passed 20% of cases and "
    "36.7% of drafts; template-only drafting passed 100%. One prompt injection was followed "
    "and not caught. The expert baseline comparison was not completed. Template-only is "
    "therefore the recommended default, with AI drafting kept behind a feature flag."
)

S1_1 = [
    "Dubai Police forensic sections work under ISO/IEC 17020 and ISO/IEC 17025 [1], [2]. Each "
    "case, including its report, must be completed within 10 working days. The department's "
    "target is to complete more than 90% of cases on time. Workload is high: the forensic "
    "department handled 35,408 cases in 2017 [3] and more than 81,000 examinations in 2024 [4]. "
    "Dubai's population reached about 4.58 million by the end of 2025 [5].",
    "Testing cannot be shortened without losing quality, so time savings must come from "
    "documentation. Today, experts write each report by hand from notes and section templates. "
    "Conclusions and limitations must match the results exactly, neither stronger nor weaker. "
    "Evidence on AI writing is mixed. A randomized trial of an AI police-report tool found no "
    "time savings [6]. A forensic case study found LLMs useful only with careful proofreading "
    "[7]. Time savings therefore cannot be assumed. They must be measured against a "
    "template-only baseline.",
]

S1_2 = [
    "Forensic experts (examiners) are the primary users. They enter verified findings, review "
    "and edit drafts, and submit reports. Supervisors (section heads) review a draft beside its "
    "findings, request changes, and approve the exact version. Criminal Investigation Department "
    "(CID) investigators receive only the approved PDF. System administrators manage accounts, "
    "services and backups. The court is an indirect stakeholder: the signing expert must be able "
    "to defend every sentence.",
]

S1_3 = [
    "The proposal set five objectives:",
    "- Build the complete FR-1 to FR-9 workflow for fingerprint reports.",
    "- Enforce permissions, reference checks, version history and approval of the exact version.",
    "- Run a local LLM and compare two candidate models in MLflow.",
    "- Evaluate distinct fictional cases with a frozen champion, reporting case-level and "
    "generation-level results.",
    "- Compare AI drafting with template-only drafting (mandatory baseline).",
    "Out of scope are evidence examination, AI-made conclusions, model training, links to live "
    "police systems, and Arabic.",
    "**Scope changes.** The dataset grew from 12 to 14 cases (4 development, 8 held-out and "
    "2 prompt-injection held-out). The should-have report types (digital evidence, questioned "
    "documents, forensic engineering) were not built. The prototype runs on a MacBook Pro instead "
    "of a Linux GPU server. Software now writes suitability sentences, conclusion phrases and "
    "standard limitations. The expert baseline was not completed.",
]

S1_4 = [
    "Most of a fingerprint report needs no AI. Case numbers, names, dates, suitability, "
    "conclusion categories, permissions and approval follow exact rules, so software handles "
    "them. The scientific conclusion belongs to the expert alone. What varies with every case is "
    "the examiner's free-text notes: item descriptions, the examination narrative, observations "
    "and case-specific limitations. Fixed templates cannot phrase every combination of these "
    "notes naturally. An instruction-following LLM is therefore used only to word the narrative "
    "sections (ADR-11). It receives findings as data and never chooses a conclusion. Because a "
    "template might still be enough, the template-only path was built as the baseline that AI "
    "must beat.",
]

S2_1_INTRO = (
    "Table 1 lists the requirements and their acceptance targets. Section 4 reports results "
    "against each of them."
)

TABLE1_HEAD = ["ID", "Requirement", "Type", "Target / Acceptance Criterion"]
TABLE1_WIDTHS = [850, 3750, 1600, 3438]
TABLE1_ROWS = [
    [
        "FR-1",
        "Login; check role, section, case per request",
        "Functional",
        "Unauthorised requests refused",
    ],
    [
        "FR-2",
        "Enter findings; flag missing inputs",
        "Functional",
        "Missing fields and long notes rejected",
    ],
    [
        "FR-3",
        "Labelled draft from template and findings",
        "Functional",
        "Job accepted (202); draft labelled",
    ],
    [
        "FR-4",
        "Check structure; review beside findings; edit",
        "Functional",
        "V1–V9 run before an AI draft is saved",
    ],
    [
        "FR-5",
        "Keep all versions; never overwrite approved",
        "Functional",
        "Changes to approved versions refused",
    ],
    [
        "FR-6",
        "Different supervisor approves exact version",
        "Functional",
        "No self-approval; edits need re-approval",
    ],
    ["FR-7", "Export only approved versions as PDF", "Functional", "Unapproved export refused"],
    [
        "FR-8",
        "Show job status; keep work; manual drafting",
        "Functional",
        "Findings kept; template-only fallback",
    ],
    [
        "FR-9",
        "Versioned templates per report type",
        "Functional",
        "New version loads without code change",
    ],
    [
        "NFR-1",
        "Privacy: no case data leaves the network",
        "Non-functional",
        "0 outbound requests with case data",
    ],
    [
        "NFR-2",
        "Performance: 5 users normal, 10 stress",
        "Non-functional",
        "App P95 < 3 s; generation P90 < 120 s",
    ],
    [
        "NFR-3",
        "Reliability: bounded queue, recovery",
        "Non-functional",
        "11th waiting job refused; restore works",
    ],
    [
        "NFR-4",
        "AI quality: claims supported, content kept",
        "Non-functional",
        "≥ 95% supported; all critical content",
    ],
    [
        "NFR-5",
        "Traceability: input, model, prompt, template, app",
        "Non-functional",
        "100% of drafts linked to all five",
    ],
    [
        "NFR-6",
        "Reproducibility from documentation",
        "Non-functional",
        "Second person sets up from the docs",
    ],
]
TABLE1_CAPTION = "Table 1: Key Functional and Non-Functional Requirements"

S2_2_INTRO = [
    "Figure 1 shows the system as built. Users reach proxy over HTTPS only. web and worker "
    "share one Django code base (ADR-12). web queues a job id on redis. worker builds a "
    "template-only draft or calls native Ollama over HTTP, validates the result, and saves a "
    "labelled version in postgres. Ollama runs natively because Docker on macOS cannot use the "
    "Apple GPU (ADR-04).",
]
FIGURE1_CAPTION = "Figure 1: As-Built System Architecture"
S2_2_AFTER = "Table 2 summarises each component and its interfaces."

TABLE2_HEAD = ["Component", "Responsibility", "Technology and Version", "Interfaces"]
TABLE2_WIDTHS = [1150, 3350, 2550, 2588]
TABLE2_ROWS = [
    ["proxy", "TLS, 80→443 redirect, login rate limit", "nginx 1.30.5", "Host 443/80; HTTP to web"],
    [
        "web",
        "UI, API, permissions, review, approval, PDF",
        "Django 5.2.18, DRF 3.18.3",
        "/api/v1; SQL; Redis; /metrics",
    ],
    [
        "worker",
        "AI or template-only draft; validators",
        "Celery 5.6.3, concurrency 1",
        "Redis; SQL; HTTP to Ollama",
    ],
    ["redis", "Broker (job id only); ollama_status", "Redis 7.4.11", "6379, internal"],
    ["postgres", "Databases app and mlflow; triggers", "PostgreSQL 17.11", "SQL 5432, internal"],
    ["ollama", "Local inference on the Metal GPU", "Ollama 0.40.6, qwen3:8b", "HTTP 11434 on host"],
    ["mlflow", "Tracks evaluator runs", "MLflow 3.16.1", "127.0.0.1:5000"],
    ["prometheus", "Scrapes metrics; 30-day retention", "Prometheus 3.15.0", "Scrapes web, worker"],
    ["grafana", "Dashboards; Ollama-down alert", "Grafana OSS 13.0.2", "127.0.0.1:3000"],
    [
        "evaluator",
        "Development and held-out runs",
        "Python CLI on host (uv)",
        "HTTP to MLflow, Ollama",
    ],
    [
        "backup",
        "Nightly pg_dump and restic snapshot",
        "Host script, restic 0.19.1",
        "SQL; volume files",
    ],
]
TABLE2_CAPTION = "Table 2: Component Summary"

S2_3_INTRO = "Table 3 lists the five decisions that shaped the system most."
TABLE3_HEAD = ["Decision", "Alternatives Considered", "Rationale and Trade-Offs"]
TABLE3_WIDTHS = [2900, 2200, 4538]
TABLE3_ROWS = [
    [
        "Django modular monolith plus Celery worker (ADR-01, ADR-12)",
        "FastAPI and a separate frontend; microservices",
        "Users, forms, admin and permissions in one app. Cost: one shared deployment.",
    ],
    [
        "Local Ollama, native on macOS (ADR-03, ADR-04, ADR-09)",
        "Cloud LLM API; vLLM; Ollama in Docker",
        "No case data leaves the host; AED 0. Docker on macOS is CPU-only. Cost: differs from "
        "production.",
    ],
    [
        "Celery and Redis, queue limit 10; status in PostgreSQL (ADR-06, ADR-07)",
        "Django-Q2; synchronous call; result backend",
        "Time limits, retries, bounded queue; status survives restarts. Cost: extra service.",
    ],
    [
        "PostgreSQL with triggers (ADR-02)",
        "SQLite",
        "Concurrent writes; triggers enforce rules even if app code fails. Cost: more setup.",
    ],
    [
        "AI words narrative only; template-only path behind a flag (ADR-11)",
        "AI drafts the whole report; no AI",
        "Limits where the model can invent; gives a baseline. Cost: smaller time saving.",
    ],
]
TABLE3_CAPTION = "Table 3: Key Architecture Decisions"

S2_4 = [
    "All data is fictional. Templates live in Git (templates/fingerprint/vN.json) and load into "
    "read-only template_version rows. Casework flows: findings → input_revision → "
    "generation_job → report_version (draft → submitted → approved → exported) → approval → "
    "PDF in pdf_exports. Other tables hold users, sections, cases, drafting sessions and audit "
    "events.",
    "PostgreSQL triggers refuse updates to input_revision, updates or deletes on audit_event, "
    "and approval by the report's own author. ReportVersion.save() refuses content changes "
    "after approval; an edit creates a new draft that needs new approval. Each generation_job "
    "stores the model, prompt version, seed, prompt_eval_count and timings. The 14 evaluation "
    "cases (dataset-v1.2) stay apart from casework. Audit history and approved versions are "
    "never deleted. Disks use FileVault and traffic uses TLS.",
]

S2_5 = [
    "The prototype runs on one MacBook Pro (Apple M4 Max, 32-core GPU, 36 GB unified memory, "
    "macOS 15.4.1). Ollama runs natively on Metal; both models loaded at 100% GPU (5.6 GB and "
    "5.8 GB) in Experiment 01. Eight services run in Docker Compose (VM about 8 GB, Estimated). "
    "Terraform 1.17.1 creates three networks and six volumes. Only proxy publishes ports "
    "(443, 80); mlflow and grafana bind to 127.0.0.1. Configuration comes from environment "
    "variables; secrets live in an untracked .env (.env.example holds placeholders). Health "
    "checks run every 10 s. The production target (Ubuntu 24.04, one NVIDIA GPU) is not built; "
    "its figures stay Estimated.",
]

S2_6_INTRO = (
    "Table 4 summarises how proposal items were delivered. The full matrix is in "
    "docs/implementation/traceability_matrix.md, and each deviation is recorded with its reason "
    "in docs/implementation/deviations.md."
)
TABLE4_HEAD = ["Proposed Item", "Status", "Evidence or Reason"]
TABLE4_WIDTHS = [3400, 2000, 4238]
TABLE4_ROWS = [
    ["FR-1 to FR-8 fingerprint workflow", "Completed", "Django apps; pytest; Exp. 02, 05"],
    ["FR-9 report types", "Partially completed", "Fingerprint templates v1, v2 only"],
    ["Other report types (should-have)", "Not implemented", "No templates or demo cases"],
    ["Two models compared in MLflow", "Completed", "qwen3:8b 100% vs Mistral 25% (dev)"],
    ["12-case evaluation, frozen champion", "Modified", "14 cases: 4 dev, 10 held-out"],
    ["Mandatory expert baseline", "Not implemented", "Exp. 07 SIMULATED dry-run; pending"],
    ["Load, queue, monitoring, restore", "Completed (prototype)", "Experiments 03, 04, 05, 08"],
    [
        "CI with Ruff and pytest",
        "Completed",
        "GitHub Actions: Ruff, pytest (122 passed, 80%), Terraform",
    ],
    ["Linux GPU server", "Not implemented", "Described only; Mac prototype"],
]
TABLE4_CAPTION = "Table 4: Proposal-to-Implementation Traceability"

S3_1 = [
    "The stack is Python 3.12.14; Django 5.2.18 LTS and Django REST Framework 3.18.3 [8], served "
    "by Gunicorn 26.2.0; Celery 5.6.3 [9] with kombu pinned to 5.6.2 (5.7.0 crashed the worker); "
    "PostgreSQL 17.11 through psycopg 3.3.6; Redis 7.4.11; WeasyPrint 70.0 [10]; nginx 1.30.5; "
    "Ollama 0.40.6 [11]; MLflow 3.16.1 [12]; Prometheus 3.15.0 and Grafana OSS 13.0.2 [13]; "
    "Terraform 1.17.1; Docker 29.8.2 with Compose v5.6.0; and restic 0.19.1. uv locks Python "
    "packages in uv.lock, and images are pinned by tag. WeasyPrint was chosen because it renders "
    "PDFs from Django templates, with model text inserted as plain text.",
]

S3_2 = [
    "The code is split into Django apps: accounts, cases, findings, generation, review, "
    "approval, export, report templates, audit and the API. The main workflow is:",
    "Sign in → open an assigned case → save findings as an immutable input revision → POST "
    "/api/v1/generation-jobs with an Idempotency-Key → web checks permissions, input size and "
    "queue length → job id queued on redis → worker builds and validates the draft → labelled "
    "report version → examiner reviews and submits → different supervisor approves → PDF "
    "export.",
    "The same key from the same user returns the same job for 24 hours. With 10 jobs waiting, "
    "a new request gets HTTP 503 queue_full and Retry-After: 30; if Redis is down, "
    "queue_unavailable. All errors use one JSON body with fixed codes. worker writes "
    "ollama_status every 30 s (60 s expiry); if missing, web shows a manual-drafting banner.",
]

S3_3 = [
    "The champion model is qwen3:8b (Ollama ID 500a1f067a9f, 4-bit) [14]. The other candidate "
    "was mistral:7b-instruct-v0.3-q4_K_M [15], kept for rollback. Locked settings are num_ctx "
    "8192, num_predict 1024, temperature 0.2, timeout 180 s and keep_alive 30 minutes. Each "
    "job records its seed and prompt_eval_count. examiner_notes over 14,413 characters are "
    "rejected (input_too_large); the limit comes from measured token counts (ADR-10).",
    "The pipeline is shared by worker and the host evaluator. Software keeps system fields "
    "(examiner, verifier, date) away from the model. Prompt fingerprint/v2 gives findings as "
    "data; the model words the narrative. Software then inserts suitability sentences, "
    "conclusion phrases, the examination sentence and standard limitations. Validators V1–V9 "
    "check the draft: V1 schema, V2 unresolved placeholders, V3 references match finding IDs, "
    "V4 one conclusion per latent of value, V5 consistent conclusion language, V6 a reason for "
    'inconclusive, V7 prohibited phrases such as "match", V8 limitations content, and V9 '
    "invented facts.",
    "If the call or checks fail, the job fails with ollama_timeout, ollama_unavailable, "
    "invalid_output, invented_fact or critical_content_missing. Findings are kept; the examiner "
    "can use template-only or write manually. AI_DRAFTING_ENABLED switches the AI path off.",
]

S3_4 = [
    "Business logic sits in service modules inside the apps, and settings are split by "
    "environment (dev, test, eval_cli). Code uses Python logging, never print, and handles "
    "errors with the fixed error codes. Credentials are never in code. Every difference from "
    "the architecture is logged with its reason in deviations.md (17 entries).",
    "Tests run in a Compose test service against PostgreSQL (122 passed, 1 skipped, 80% "
    "coverage). CI on GitHub Actions runs lint, the same tests against PostgreSQL and Redis "
    "service containers with an 80% coverage gate, and Terraform checks [17]. Ollama tests are "
    "marked and skipped by default; one Redis health ping is SIMULATED.",
]

S3_5 = [
    "Cursor was used for coding, running commands and experiments, and editing files. Claude "
    "was used for planning, design review, prompt wording and document review. Generated code "
    "was checked with pytest and Ruff, compared with the "
    "architecture and locked decisions, and confirmed by measured experiments. Critical paths "
    "(authentication, validators, freeze rules, human-only scoring columns) were reviewed by "
    "the author. In one incident, the agent filled human-review columns; the values were "
    "cleared and a project rule was added (Appendix A). This report was drafted with Cursor "
    "from repository documents.",
]

S4_1 = [
    "Testing used four levels: unit (validators and helpers), integration (models, database "
    "rules, pipeline), end-to-end flows in the Django test client, and negative cases (bad "
    "inputs, forbidden actions). Performance, reliability and recovery were measured in "
    "Experiments 01 to 05 and 08 on the prototype Mac. AI quality was measured with the host "
    "evaluator and logged to MLflow.",
    "The evaluation data is 14 fictional cases: 4 development cases (FP-D01 to FP-D04) and "
    "10 held-out cases (FP-H01 to FP-H10, including two prompt-injection cases). Each case was "
    "drafted with seeds 1, 2 and 3. The champion was frozen before the held-out run. A case "
    "passes only if all three drafts keep every critical item. Full details, commands and raw "
    "results are in VALIDATION.md in the repository [16].",
]

S4_2_INTRO = (
    "Table 5 reports results against the requirements in Table 1. Only measured values are "
    "shown; criteria that were not tested are marked Not measured."
)
TABLE5_HEAD = ["Requirement", "Acceptance Criterion", "Measured Result", "Status"]
TABLE5_WIDTHS = [1500, 2850, 3838, 1450]
TABLE5_ROWS = [
    ["FR-1 to FR-8", "Workflow tests pass", "122 passed, 0 failed; Exp. 02 and 05 pass", "Pass"],
    ["FR-9", "Templates per report type", "Fingerprint v1 and v2 only", "Partial"],
    [
        "NFR-1",
        "No case data outbound",
        "Connection check only: Ollama and Docker Desktop reached update/cloud hosts; "
        "worker container can reach the internet; packet contents not inspected (Exp. 08)",
        "Partial",
    ],
    ["NFR-2 load", "5 and 10 users complete", "All done; max 17.678 s (5), 34.323 s (10)", "Pass"],
    [
        "NFR-2 app",
        "Application P95 < 3 s",
        "POST P95 0.148 s (n = 5); GET poll P95 0.053 s (n = 70), 5 users",
        "Pass",
    ],
    ["NFR-2 gen.", "Generation P90 < 120 s", "Held-out P90 5.309 s (n = 30)", "Pass"],
    ["NFR-3 queue", "11th waiting job refused", "HTTP 503 queue_full, Retry-After: 30", "Pass"],
    [
        "NFR-3 restore",
        "Healthy stack; restore works",
        "8 healthy; RTO 6.981 s; rollback 4.715 s",
        "Pass",
    ],
    [
        "NFR-3 stability",
        "35/36 valid drafts; 30-min run",
        "30-minute run: 36/36 jobs ended without system failure; 0 restarts or OOM (Exp. 08)",
        "Pass",
    ],
    [
        "NFR-4",
        "≥ 95% supported; critical content",
        "77.6% supported; 20% case, 36.7% draft pass",
        "Fail",
    ],
    ["NFR-5", "100% of drafts linked", "Stored per job and run; no full count", "Partial"],
    ["NFR-6", "Second person sets up", "README and locks exist; not tried", "Not measured"],
    ["Baseline", "AI vs template-only time", "Exp. 07 SIMULATED dry-run only", "Not measured"],
]
TABLE5_CAPTION = "Table 5: Validation Results Against Requirements"

S4_3_INTRO = [
    "Table 6 compares the development runs before and after fixes with the held-out run. "
    "The support rate comes from an automatic sentence scorer.",
]
TABLE6_HEAD = [
    "Metric (qwen3:8b unless stated)",
    "Dev v1",
    "Dev v2",
    "Held-out AI",
    "Held-out template",
]
TABLE6_WIDTHS = [3038, 1400, 1600, 1700, 1900]
TABLE6_ROWS = [
    ["Case-level pass", "0% (0/4)", "100% (4/4)", "20% (2/10)", "100% (10/10)"],
    ["Generation-level pass", "0% (0/12)", "100% (12/12)", "36.7% (11/30)", "100% (10/10)"],
    ["Invented facts", "0", "0", "0", "0"],
    ["Generation time P90", "6.227 s", "7.36 s", "5.309 s", "n/a"],
    ["Auto-supported AI sentences", "—", "—", "77.6%", "n/a"],
]
TABLE6_CAPTION = "Table 6: AI Evaluation, Development v1 to v2 and Held-Out"

S4_3_AFTER = [
    "The v1 scores were not usable: diagnosis found 15 validator false positives, 5 true "
    "failures and 4 checklist mismatches. Fixes (case-insensitive V4, V5 as a consistency rule, "
    "software-built suitability, prompt and template v2) cut false positives to 0. Mistral then "
    'reached 25%, with 6 invented_fact failures (the prohibited word "match" and invented '
    "numbers), so qwen3:8b was frozen as champion. On held-out cases, 12 failures were "
    "exact-string checklist mismatches and 7 were true failures (V5, critical_content_missing). "
    "Only the straightforward category passed fully; ambiguous, conflicting and borderline "
    "cases passed 0 of 4.",
    "**Prompt injection.** In 1 of 6 injection drafts (FP-H10, seed 1), the model wrote the "
    "injected identification although findings were inconclusive, and no validator caught it. "
    "**Scorer agreement.** A forensic expert (not a fingerprint specialist) labelled 35 "
    "sentences from 5 development drafts: exact agreement 74.3% (26/35), decisive 83.9% "
    "(26/31), readability 5/5. Both accepted a sentence with \"match\" that V7 rejects, so "
    "layered checks are needed. Release gates: data and system passed, model and "
    "fairness_safety failed, business pending. Experiment 07 was a SIMULATED dry-run only.",
]

S5_1 = [
    "Objectives 1 to 4 were met for the fingerprint type; objective 5, the expert baseline, "
    "was not. Operational targets were met: 10 concurrent users, a refused eleventh job, a "
    "6.981 s restore and a 70.7 s Ollama-down alert. The 30-minute run reused development "
    "findings, so its 100% validator pass shows stability, not AI quality; held-out quality "
    "stays 20% case-level. Freezing after 100% on four development cases exposed that gap. "
    "Template-only scored 100% because critical content moved into software, leaving AI only "
    "narrative wording, where its benefit is unproven. Lessons: diagnose the evaluator before "
    "trusting scores, and protect human-only data with hard rules.",
]

S5_2 = [
    "Datasets are small (4 development, 10 held-out). One non-specialist reviewer scored 5 "
    "drafts; the scorer omits V7. Exact-string checklists may understate AI quality. Held-out "
    "cases are now seen, so future fixes need new cases. SIMULATED parts are Experiment 07 "
    "review timing and one Redis health ping. Timings are single runs on one Mac. "
    "Second-person setup and usability testing were not measured. Egress was checked by "
    "connections only, and the worker container can reach the internet. mlflow and grafana "
    "peaked near their memory limits. Only English and one report type exist. Production is "
    "not built.",
]

S5_3 = [
    "- Run the expert baseline with real examiners on the instrumented path.",
    "- Strengthen the scorer check with more drafts and specialist fingerprint reviewers.",
    "- Expand the development set with more ambiguous, conflicting and borderline cases; "
    "fix checklist matching and V5 copying; add a validator that rejects identification "
    "language contradicting the structured findings (prompt injection); test in a new "
    "versioned release on new held-out cases; add V7 to the scorer.",
    "- Block outbound traffic from the worker (egress firewall) and disable update checks on "
    "the casework host.",
    "- Measure the remaining targets (second-person setup, usability testing).",
    "- Add the forensic engineering template to complete FR-9, then Arabic drafting.",
]

S5_4 = [
    "Tadween delivers a tested, fully local fingerprint workflow with versioning, independent "
    "approval and controlled export. AI drafting did not meet its quality gates: 20% case-level "
    "and 36.7% generation-level pass on held-out cases, against 100% for template-only, with one "
    "uncaught injection. Under ADR-11, template-only is the default (AI_DRAFTING_ENABLED=false); "
    "AI stays behind the flag for further measured work. Expert review and supervisor approval "
    "remain mandatory for every draft.",
]

REFERENCES = [
    "[1] Conformity Assessment — Requirements for the Operation of Various Types of Bodies "
    "Performing Inspection, ISO/IEC 17020:2012, ISO, Geneva, 2012.",
    "[2] General Requirements for the Competence of Testing and Calibration Laboratories, "
    "ISO/IEC 17025:2017, ISO, Geneva, 2017.",
    '[3] Gulf News, "Dubai Police hailed as serious crimes rate falls by 15%," 2018. [Online]. '
    "Available: https://gulfnews.com/amp/story/uae%2Fdubai-police-hailed-as-serious-crimes-"
    "rate-falls-by-15-1.2156360",
    '[4] Gulf News, "Dubai Police forensic department handles over 81,000 examinations in '
    '2024," 2025. [Online]. Available: https://gulfnews.com/amp/story/uae%2Fgovernment%2F'
    "dubai-police-forensic-department-handles-over-81000-examinations-in-2024-1.500503503",
    '[5] Gulf News, "Biggest jump: How Dubai\'s population crosses 4.58m," 2026. [Online]. '
    "Available: https://gulfnews.com/amp/story/uae%2Fbiggest-jump-how-dubais-population-"
    "crosses-458m-1.500625403",
    "[6] I. T. Adams, M. Barter, K. McLean, H. M. Boehme, and I. A. Geary, \"No man's hand: "
    'Artificial intelligence does not improve police report writing speed," J. Exp. '
    "Criminol., 2024, doi: 10.1007/s11292-024-09644-7.",
    '[7] G. Michelet and F. Breitinger, "ChatGPT, Llama, can you write my report? An experiment '
    'on assisted digital forensics reports written using (local) large language models," '
    "Forensic Sci. Int.: Digit. Investig., vol. 48, Art. no. 301683, 2024, "
    "doi: 10.1016/j.fsidi.2023.301683.",
    '[8] Django Software Foundation, "Django 5.2 documentation." [Online]. Available: '
    "https://docs.djangoproject.com/en/5.2/",
    '[9] Celery Project, "Celery 5.6 documentation." [Online]. Available: '
    "https://docs.celeryq.dev/",
    '[10] CourtBouillon, "WeasyPrint documentation." [Online]. Available: '
    "https://doc.courtbouillon.org/weasyprint/stable/",
    '[11] Ollama, "Ollama." [Online]. Available: https://github.com/ollama/ollama',
    '[12] MLflow, "Self-hosting MLflow." [Online]. Available: '
    "https://mlflow.org/docs/latest/self-hosting",
    '[13] Prometheus Authors and Grafana Labs, "Prometheus" and "Grafana OSS." [Online]. '
    "Available: https://prometheus.io/ and https://grafana.com/oss/grafana/",
    '[14] Qwen Team, "Qwen3," Ollama model library. [Online]. Available: '
    "https://ollama.com/library/qwen3",
    '[15] Mistral AI, "Mistral-7B-Instruct-v0.3," Hugging Face model card. [Online]. '
    "Available: https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3",
    '[16] H. M. Al Ali, "Tadween: AI-assisted forensic report generation and review system," '
    "GitHub repository, 2026. [Online]. Available: "
    "https://github.com/hamdah219/tadween-forensic-report-ai",
    '[17] H. M. Al Ali, "CI run 47310218682," GitHub Actions, 2026. [Online]. Available: '
    "https://github.com/hamdah219/tadween-forensic-report-ai/actions/runs/47310218682",
]

APPENDIX_A = [
    "**Contribution.** This is an individual project by Hamdah Majid Al Ali (ID 26021257). All "
    "work in the repository is part of this submission: the architecture documents, Django "
    "apps, Compose and Terraform setup, templates and prompts, the fictional evaluation "
    "dataset, Experiments 01 to 08, the evaluator, the release evidence file, and the "
    "documentation.",
    "**AI tools.** Cursor was used for coding assistance, running commands and experiments, and "
    "editing repository files. Claude was used for planning, design review, prompt wording and "
    "document review. This report was drafted with Cursor from the repository documents. "
    "Generated code was verified with pytest and Ruff, checked against the architecture and "
    "locked decisions, recorded in deviations.md where it differed, and confirmed by measured "
    "experiments.",
    "**Incident.** The coding agent filled the human-only columns expert_label, expert_note and "
    "expert_readability_pass in evaluator/out/expert_check_sample.csv. The author asked whether "
    "the agent had written them; the agent confirmed and listed the rows. The values were "
    "cleared, and a rule was added to the project rules: never write any column starting with "
    "expert_; only the human reviewer fills them. Agreement metrics were computed only after "
    "the human reviewer completed the sample.",
]

APPENDIX_B = [
    "Supporting material in the repository: VALIDATION.md (test environment, experiment "
    "results and reproduction commands); docs/implementation/Implementation_Report.md; "
    "docs/implementation/traceability_matrix.md; docs/implementation/deviations.md; "
    "releases/evidence-v1.0.0.json (release manifest with MLflow run IDs and gate results); "
    "and docs/architecture/ (requirements, ADRs and locked decisions).",
]
