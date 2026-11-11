# A. Requirements and architecture decisions

Requirements come from `docs/proposal_v2.md`. Decisions come from `docs/architecture/decisions_locked.md`.

## Part 1 — Requirements summary

### Users

| User | Type | What they do | What they need |
|---|---|---|---|
| Forensic expert | Primary | Enters findings. Reviews and edits drafts. Submits the report. | Forms that keep conclusions and limitations. |
| Supervisor | Primary | Reviews, requests changes, and approves. | Findings beside the draft. Version history. |
| CID investigator | Secondary | Receives the approved PDF. | Clear findings and limitations. No drafts. |
| System administrator | Secondary | Manages accounts, services, and backups. | Restricted, logged privileges. |

### Functional requirements

| ID | Requirement | Main component(s) |
|---|---|---|
| FR1 | Login. Check role, section, and case on every request. | `proxy`, `web`, `postgres` |
| FR2 | Enter findings, evidence IDs, conclusions, and limitations. Flag missing inputs. | `web`, `postgres` |
| FR3 | Generate a labelled draft from the approved template and permitted findings only. | `web`, `redis`, `worker`, `postgres`, `ollama` |
| FR4 | Check structure and references. Show the draft beside the findings. Edit, reject, or regenerate. | `web`, `postgres` |
| FR5 | Keep every input and report version. Never overwrite an approved version. | `web`, `postgres` |
| FR6 | A different supervisor approves the exact version. No self-approval. An edit after approval needs a new approval. | `web`, `postgres` |
| FR7 | Export only an approved version as PDF. | `web` (WeasyPrint), `pdf_exports` volume |
| FR8 | Show queued and failed status. Keep saved work. Allow manual drafting. | `web`, `redis`, `worker`, `postgres` |
| FR9 | Versioned forms and templates per report type. | `web`, `postgres` |

### Non-functional requirements

| ID | NFR | Target | How measured | Status | Proposal link |
|---|---|---|---|---|---|
| NFR1 | Privacy and security | 0 outbound requests that contain case data. 0 critical security defects. | Capture outbound traffic during tests. Count critical defects from the security tests. | To be measured | EC2 |
| NFR2 | Performance | 5 users in the normal test. 10 users in the stress test. | Performance test of `web` with simultaneous users. | To be measured | EC5 |
| NFR2 | Performance | Up to 50 draft requests per working day. | Count of `generation_job` rows per day in the prototype. | Estimated | NFR2 |
| NFR2 | Performance | Application P95 under 3 s with 5 users. | Request timing on `web`, excluding model generation. | To be measured | EC5 |
| NFR2 | Performance | Generation P90 under 120 s. Timeout 180 s. | Experiment 01 wall-clock for one request was 1.936 s to 10.32 s. The 5-user P90 is a later test. | Measured for one request. To be measured for the P90. | EC6 |
| NFR2 | Performance | Reject `examiner_notes` over 14413 characters. | Character count before queueing. `prompt_eval_count` on every Ollama response. | Limit calculated from Measured counts. Enforcement: To be measured. | NFR2 |
| NFR2 | Memory | Loaded model 5.6 GB (Mistral) and 5.8 GB (Qwen). Docker Desktop VM about 8 GB. | `ollama ps` SIZE in Experiment 01. The VM size was not re-measured. | Model: Measured. Docker VM: Estimated. | NFR2 |
| NFR3 | Reliability | `worker` concurrency 1. At most 10 waiting jobs. | Attempt an 11th job and read the queue-full response. | To be measured | NFR3 |
| NFR3 | Reliability | At least 99% of health checks pass during the test period. | Health-check successes divided by health checks in that period. | To be measured | NFR3 |
| NFR3 | Reliability | At least 35 of 36 requests produce valid drafts. | Count valid drafts in the reliability test. | To be measured | EC7 |
| NFR3 | Reliability | 30-minute run with no crash, out-of-memory, or lost work. | One 30-minute run. Check for a crash, out-of-memory, and lost findings. | To be measured | EC8 |
| NFR4 | AI quality | Generation level: at least 95% of claims supported. Case level: every held-out case keeps all critical content in all three drafts. | Score drafts against the expert-approved reference. Report both levels. | To be measured | EC3, EC4 |
| NFR5 | Traceability | 100% of drafts linked to input, model, prompt, template, and application versions. | Inspect draft rows after the evaluation runs. | To be measured | NFR5 |
| NFR6 | Reproducibility | Another person sets up the system from the documentation. | A clean-machine setup by someone other than the author. | To be measured | EC9 |
| NFR7 | Usability | At least 80% of tasks completed unaided. | Task completion in the usability session. | To be measured | EC10 |
| Retention (NFR1) | Retention | Prototype stores fictional data only. Application logs are kept 30 days. Audit history and approved versions are never deleted in the prototype. Production retention is set by records policy. | Check log age, audit rows, and approved versions after the test period. | To be measured | Section 11 |

The 120 s P90 and the 3 s P95 are targets. They are not Experiment 01 results. Production GPU memory stays Estimated.

### Deployment constraints

- Prototype: MacBook Pro, Apple M4 Max, 36 GB unified memory, macOS 15.4.1. `ollama` runs natively on Metal. The other services run in Docker Compose. `worker` calls `http://host.docker.internal:11434`.
- Production target, described and not built: Ubuntu 24.04 with one NVIDIA GPU. `ollama` runs in a container with GPU access. The other Compose services stay the same.
- Users reach `proxy` over HTTPS. No case data leaves the network. The prototype uses fictional data only.

### Assumptions

1. The expert enters verified findings after the examination. Scene work, evidence receipt, and testing stay outside the system.
2. The prototype uses fictional cases only.
3. One GPU runs one `ollama` instance. `worker` concurrency is 1.
4. The prototype language is English only.
5. The approver is a different person from the author.
6. The production NVIDIA GPU is not measured in this project. Its memory stays Estimated.

### Scope boundaries

In scope:

- The FR1–FR9 workflow for fingerprint reports.
- 12 distinct fictional fingerprint cases (4 development, 8 held out) across six difficulty categories, with case-level and generation-level results.
- The mandatory baseline comparison with template-only drafting (total drafting + correction + approval time, factual errors, omitted limitations, edits, reviewer workload).
- Forensic engineering template and two demonstration report types (should-have).
- Celery and Redis, two candidate models, configurable templates, version history, and independent approval.
- PDF export, manual fallback, monitoring, one rollback demo, and MLflow comparisons.
- Docker Compose and documented setup.

Out of scope:

- Evidence examination and automated forensic analysis.
- AI-made conclusions, guilt assessment, and automatic release.
- Model training and fine-tuning.
- Links to live case-management, laboratory, or CID systems.
- Mobile apps, scanning, digital signatures, and Arabic support.
- Organization-wide rollout and accreditation.

#### Future work (not in this project)

- Bilingual drafting: draft the Arabic version of narrative sections and conclusions from the English findings, since real reports are bilingual. Needs its own evaluation of Arabic quality.
- AI as a second reader: the model checks the examiner's final draft against the notes and flags mismatches (for example, a latent in the notes missing from Results), without writing text itself.
- Forensic engineering narratives: turning instrument outputs and measurements into narrative text.

These are candidates for later work, to be justified by the baseline comparison results, and are not part of this architecture.

## Part 2 — Architecture decision records

### ADR-01 Django versus FastAPI

**Context.** `web` needs login, roles, forms, an admin panel, and a JSON API for generation jobs.

**Options considered.** Django 5.2 LTS with Django REST Framework. FastAPI as a separate API.

**Decision.** Django 5.2.18 and Django REST Framework 3.18.3. Gunicorn 26.2.0 serves `web`. Screens are Django templates.

**Trade-offs.** Django includes users, forms, and admin. FastAPI is a smaller API layer, but the screens would still need another app.

**Consequences.** One app owns permissions, forms, and `/api/v1`. Experiment 02 pinned these versions.

**Status.** Accepted

### ADR-02 PostgreSQL versus SQLite

**Context.** Cases, versions, and approvals need concurrent writes and one transaction for approval.

**Options considered.** PostgreSQL 17. SQLite.

**Decision.** PostgreSQL 17.11. Image tag `postgres:17.11`. The `mlflow` database and user sit on the same `postgres` service.

**Trade-offs.** PostgreSQL handles concurrent edits. SQLite is one file and is weaker when `web` and `worker` write together.

**Consequences.** Approval is one transaction. A late model result does not overwrite a newer edit.

**Status.** Accepted

### ADR-03 Ollama versus vLLM versus a llama.cpp server

**Context.** The prototype must run a 4-bit 7–8B model on an Apple GPU. One model runs at a time.

**Options considered.** Ollama. vLLM. A separate llama.cpp server.

**Decision.** Ollama 0.40.6. Experiment 01 loaded both models at 100% GPU. Loaded size was 5.6 GB and 5.8 GB. The longest wall-clock time was 10.32 s. The `ollama ps` RUNNER column was llamacpp (`experiments/01_ollama_smoke_test/results/ollama_ps_mistral_7b-instruct-v0.3-q4_K_M_cold_seed1.txt`).

**Trade-offs.** vLLM targets NVIDIA GPUs. It was not run on this Mac. A separate llama.cpp server would repeat what Ollama already runs. Ollama adds a REST API and `keep_alive`.

**Consequences.** `worker` calls Ollama over HTTP. The production NVIDIA path is not measured. Those GPU figures stay Estimated.

**Status.** Accepted

### ADR-04 Native Ollama on macOS versus containerized Ollama

**Context.** The prototype is the MacBook. The production target is Ubuntu with an NVIDIA GPU.

**Options considered.** Native Ollama on macOS. Ollama inside Docker on the Mac.

**Decision.** Native Ollama on the prototype. Docker Compose runs the other services. `worker` uses `http://host.docker.internal:11434`.

**Trade-offs.** Docker on macOS cannot use the Apple GPU, so a container would be CPU-only. The prototype layout and the production layout are not the same.

**Consequences.** Experiment 01 measured cold-start load of 2.533 s and 1.277 s. Warm load stayed under 0.001 s. `keep_alive` is 30 minutes. Experiment 02 must show that `worker` can reach native Ollama.

**Status.** Accepted

### ADR-05 Docker Compose versus Kubernetes

**Context.** One machine runs the stack. The builder is one student. Direct model cost is AED 0.

**Options considered.** Docker Compose. Kubernetes.

**Decision.** Docker Compose. Prototype services are `proxy`, `web`, `worker`, `redis`, `postgres`, `mlflow`, `prometheus`, and `grafana`. Production adds containerized `ollama`.

**Trade-offs.** Kubernetes adds nodes and operations this project does not need. Compose fits one host and one GPU.

**Consequences.** Only `proxy` publishes ports 80 and 443. MLflow and Grafana bind to 127.0.0.1. A second model replica is out of scope unless monitoring later shows the queue cannot keep up.

**Status.** Accepted

### ADR-06 Celery and Redis versus Django-Q2 versus synchronous calls

**Context.** Drafting takes seconds. Experiment 01 measured wall-clock times from 1.936 s to 10.32 s for one request, plus a cold load of up to 2.533 s.

**Options considered.** Celery with Redis. Django-Q2. A synchronous call inside the HTTP request.

**Decision.** Celery 5.6.3 and Redis 7.4.11 (image `redis:7.4.11`). Concurrency is 1. At most 10 jobs wait.

**Trade-offs.** Celery supports task time limits, retries, and late acknowledgement, which enforce the 180 s timeout and avoid losing jobs if the worker stops. Django-Q2 could use the database as a broker and avoid Redis, but has fewer of these controls. A synchronous call would hold the page for the whole generation. The cost of Celery is the extra redis service.

**Consequences.** `POST /api/v1/generation-jobs` returns 202. The user sees queued, processing, completed, or failed. The 11th waiting job gets "queue full, retry later".

**Status.** Accepted

### ADR-07 Job status in PostgreSQL versus a Celery result backend

**Context.** Status must survive a worker restart. A late result must not replace a newer edit.

**Options considered.** A `generation_job` table in `postgres`. A Celery result backend in Redis.

**Decision.** No Celery result backend. Job status is the `generation_job` table.

**Trade-offs.** One table holds status. A result backend would copy that state into Redis.

**Consequences.** `web` reads status from `postgres`. The same `Idempotency-Key` returns the same job for 24 hours. Approval stays one database transaction.

**Status.** Accepted

### ADR-08 Django templates versus a React frontend

**Context.** Experts use a browser on a work computer. The page must show findings beside the draft and poll job status.

**Options considered.** Django templates and a small script. A separate React app.

**Decision.** Django templates. A small script polls job status. There is no separate frontend.

**Trade-offs.** Templates stay in `web` with the forms and permissions. React would add a build step and a second deploy.

**Consequences.** `proxy` forwards browser traffic to `web`. The API uses the Django session cookie and CSRF.

**Status.** Accepted

### ADR-09 Local LLM versus a cloud LLM API

**Context.** Findings can include names and biometric or health details. No case data may leave the network.

**Options considered.** Local Ollama. A cloud LLM API.

**Decision.** Local Ollama only. No paid API and no cloud model. The prototype uses fictional data only.

**Trade-offs.** A cloud API would remove the local GPU limit. It would send findings off the machine.

**Consequences.** Model cost stays AED 0. GitLab.com CI uses simulated model responses, because that runner cannot reach Ollama on the Mac. Real-model runs stay on the Mac and are logged to `mlflow`.

**Status.** Accepted

### ADR-10 Character input limit versus an exact tokenizer count

**Context.** The same findings text measured 3801 tokens on Mistral and 3391 tokens on Qwen. Numbers and IDs use more tokens than plain words. The counted field is `examiner_notes`.

**Options considered.** Count tokens with each model's tokenizer before every save. Reject by a character limit taken from the stricter tokenizer.

**Decision.** Reject `examiner_notes` over 14413 characters. Record `prompt_eval_count` on every request. If measured counts approach 4000 tokens, review the limit.

**Trade-offs.** A live tokenizer would match the model and add a call on every save. The character limit is simple. It can reject a text the model could still accept.

**Consequences.** Section I records the calculation. `web` refuses longer `examiner_notes`. It does not cut them.

**Status.** Accepted

### ADR-11 AI drafting versus template-only

**Context.** Structured fields and conclusion phrases need no AI. The examiner's free-text notes vary for every case. Those notes are item descriptions, the examination narrative, observations, and case-specific limitations.

**Options considered.** Template-only. AI drafting of narrative sections.

**Decision.** AI drafts narrative sections only. The feature flag is `AI_DRAFTING_ENABLED`.

**Trade-offs.** AI saves writing time on varied text. It can invent wording. Experiments 01 and 02 showed invented wording. Validators and expert review are required.

**Consequences.** The mandatory baseline comparison decides. If AI shows no benefit without lower quality, the flag is turned off. The system then runs template-only.

**Status.** Accepted

### ADR-12 Architecture style: modular monolith with an asynchronous worker

**Context.** One developer builds the system. One host runs it. Approval needs one database transaction. The `worker` already isolates the slow AI work.

**Options considered.** Monolith. Modular monolith. Microservices. Event-driven.

**Decision.** Modular monolith. Django apps are the modules. A separate Celery `worker` runs the AI jobs.

**Trade-offs.** The deployment is shared. The `worker`, the queue limit of 10, and the health checks keep a slow AI job from blocking the pages.

**Consequences.** `web` and `worker` stay one project. They share `postgres`. Section B names the boundaries.

**Status.** Accepted

### ADR-13 Terraform for infrastructure provisioning

**Context.** The prototype needs Docker networks and named volumes before Compose starts. The instructor asked for infrastructure as code. Compose already defines the application services.

**Options considered.** Compose only for networks, volumes, and services. Terraform for everything, including containers. Terraform for infrastructure (networks and volumes) and Compose for application services.

**Decision.** Terraform for infrastructure. Compose for application services.

**Trade-offs.** Two tools are needed. Compose alone would keep one file. Terraform for containers would duplicate the Compose service definitions. Splitting infrastructure from services keeps one definition of each container.

**Consequences.** `infra/terraform` creates `frontend`, `backend` (internal), and `host_access`, plus the six named volumes. Compose marks those resources `external: true` and starts `postgres`, `redis`, `migrate`, `web`, and `worker`. State is local. No credentials are stored in Terraform.

**Status.** Accepted
