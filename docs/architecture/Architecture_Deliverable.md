# Tadween: AI-Assisted Forensic Report Generation and Review System — Technical Architecture

**Student:** Hamdah Majid Al Ali

**ID:** 26021257

**Course:** MAAI7102

## Table of contents

1. Introduction
2. How to read this document
3. Proposal-to-architecture traceability
4. A. Requirements and architecture decisions
5. B. System architecture and component design
6. C. Interfaces and communication
7. D. AI technical architecture
8. E. Data and storage
9. F. Deployment and infrastructure
10. G. DevOps, MLOps, and lifecycle
11. H. Security, reliability, and observability
12. I. Architecture validation
13. Appendix A — Summary of locked decisions
14. Appendix B — Fingerprint template reference

## Introduction

This document is the technical architecture of the AI-assisted forensic report system. The system is named Tadween (تدوين, Arabic for 'recording' or 'writing down'), because its role is to record the examiner's verified findings as a clear report. It does not judge evidence. The prototype is built and measured on a MacBook Pro, with Ollama running natively on the Mac. The production target is an Ubuntu 24.04 server with one NVIDIA GPU, and that target is described but not built. Measured values are marked separately from estimates.

## How to read this document

Start with the traceability table, then Appendix A. The traceability table shows what changed from the proposal. Appendix A is the locked decision list.

| Need | Read |
|---|---|
| The decision, the options rejected, and the measurable targets | Section A |
| Each component, its technology, and what happens when it fails | Section B |
| Caller, protocol, schema, error, timeout, and retry | Section C |
| What the model drafts, the checks, and the fallback | Section D |
| Tables, keys, retention, and deletion | Section E |
| Host, networks, ports, volumes, and capacity | Section F |
| Build, test, release, and rollback | Section G |
| Trust boundaries, metrics, backup, and restore | Section H |
| Measured numbers | Section I |
| Fingerprint report wording | Appendix B |
| Diagram sources | `docs/architecture/diagrams/` |

A number in Section I is a measurement. The same number in another section is that measurement being used. Estimated figures are marked Estimated.

# Proposal-to-architecture traceability

This table maps docs/proposal_v2.md to the locked decisions and Sections A–I.

| Proposal item | Architecture decision | Technical artifact | Change from proposal |
|---|---|---|---|
| Users and requirements (FR1–FR9, NFR1–NFR7) | Each requirement has a measurable target. | Section A tables. | Each FR and NFR now has a measurable target. |
| Hardware: a workstation with about 12 GB GPU | Prototype: MacBook Pro M4 Max, native Ollama. Production target: Ubuntu and one NVIDIA GPU. | Section F deployment diagram. ADR-04. | Changed. Docker on macOS cannot use the Apple GPU. |
| Two candidate models | Mistral and Qwen, with exact tags and IDs. Champion deferred. Mistral is the default. | Section D. Experiment 01. | Finalized. The champion is still chosen in MLflow. |
| Django backend | Django 5.2.18, Django REST Framework 3.18.3, Gunicorn 26.2.0. | ADR-01. | Versions pinned. |
| Browser interface | Django templates. No separate frontend. | ADR-08. | Decision added. |
| PostgreSQL | Database `app` schema, with transactions. | Section E ER diagram. | Tables defined. |
| Celery and Redis queue | Celery 5.6.3. Redis 7.4.11 with AOF. Job status in `postgres`. Queue limit 10. Advisory lock. Task sent on commit. | Sections C and E. ADR-06. ADR-07. | Queue limit 10, the advisory lock, and send-after-commit were added. |
| API contract for POST and GET jobs | Interfaces I1–I9, with schemas, errors, and idempotency. | Section C. | Schemas, error codes, and idempotency were added. |
| Input limit: reject oversized inputs | Reject `examiner_notes` over 14,413 characters. | ADR-10. Experiment 01. | Value set by measurement. The counted field is `examiner_notes`. |
| AI output checks | The nine validators V1–V9 (Section D). | Section D. | Expanded after Experiments 01 and 02. Numbered V1–V9. |
| Report types and wording | Suitability is in Results. Conclusions use source identification, source exclusion, or inconclusive. | Appendix B. Sections D and E. | Changed. The proposal example used "insufficient detail for comparison" as a conclusion. The template follows DOJ ULTR categories. |
| Submitted proposal: 5 cases and 3 drafts (revised in proposal v2 after professor feedback) | 12 distinct cases. Results are reported at case level and generation level. | Sections D and G. | Changed after professor feedback. |
| Submitted proposal: optional user study | Mandatory. `drafting_session` records the times and edits. | Sections E and G. | Changed after professor feedback. |
| Docker Compose | Three networks: `frontend`, internal `backend`, and `host_access`. Pinned images, health checks, and a `migrate` service. | Section F. Experiment 02. | Network design confirmed by measurement. |
| MLflow | Self-hosted. Database `mlflow`. CI checks the evaluation evidence file. | Section G. | Database `mlflow` and the CI evidence check were added. |
| CI on GitLab | GitLab.com CI uses simulated AI responses. Real-model evaluation runs on the Mac. | Section G. | Added because the cloud runner cannot reach Ollama. |
| Monitoring with Prometheus and Grafana | Metrics and alert table. `ollama_status` and `ollama_retry_total`. | Section H. | Expanded after Experiment 02. |
| Scalability | One model instance. No parallelism. Capacity about 349 to about 1,860 jobs/hour, from measured job times. | Section F. | Calculated from measured job times. |
| Security and privacy | Session, CSRF, login rate limit, trust boundaries, placeholders, FileVault, and LUKS. | Section H. | Session, CSRF, the login rate limit, and disk encryption were specified. |
| Backup | `pg_dump -Fc` and restic into `backup_repo`, outside Docker. | Sections F and H. | `pg_dump -Fc` and restic into `backup_repo` were specified. |
| PDF export | WeasyPrint. Approved versions only. Volume `pdf_exports`. | Sections B, C (I4), and E. | WeasyPrint, approved versions only, and `pdf_exports` were specified. |
| HTTPS access | nginx `proxy`. TLS is self-signed on the prototype and the police CA in production. Ports 443 and 80. | Sections B, F, and H. | nginx, TLS, and ports 443 and 80 were specified. |
| Release and rollback | Quality gates, the `approve-release` job, a release manifest, and rollback to the previous manifest. | Section G. | Quality gates, the release manifest, and rollback were specified. |
| Justification of AI (Section 5 of the proposal) | AI limited to narrative wording, behind `AI_DRAFTING_ENABLED`, decided by the baseline comparison. | ADR-11. Section D responsibility map. | Clarified after reviewer question. |
| Architecture style | Modular monolith plus an async `worker`. | ADR-12. Section B boundaries table. | Added to align with Lecture 8. |
| English only | English only. | Section A. | No change. |

# A. Requirements and architecture decisions

Requirements come from docs/proposal_v2.md. Decisions come from Appendix A.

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

**Decision.** Ollama 0.40.6. Experiment 01 loaded both models at 100% GPU. Loaded size was 5.6 GB and 5.8 GB. The longest wall-clock time was 10.32 s. The `ollama ps` RUNNER column was llamacpp (experiments/01_ollama_smoke_test/results/ollama_ps_mistral_7b-instruct-v0.3-q4_K_M_cold_seed1.txt).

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

# B. System architecture and component design

The diagrams show the prototype. Installed versions are in the component table.

## Part 1 — System context

The system boundary is the forensic report prototype on the MacBook. CID does not log in. GitLab.com receives code and CI configuration only. It receives no case data.

```mermaid
flowchart TB
  expert[Forensic expert]
  supervisor[Supervisor]
  admin[System administrator]
  developer[Developer]

  subgraph boundary ["System boundary"]
    sys[Tadween forensic report system]
  end

  cid[CID investigator]
  gitlab[GitLab.com]
  library[Ollama model library]
  ca[Police certificate authority]

  expert -->|HTTPS| sys
  supervisor -->|HTTPS| sys
  admin -->|HTTPS| sys
  sys -.->|"Approved PDF, authorized delivery (outside the system)"| cid
  developer -->|"git push over HTTPS (code only, no case data)"| gitlab
  library -->|"Model download over HTTPS, at setup only"| sys
  ca -->|"TLS certificate (production only)"| sys
```

- Expert, supervisor, and administrator use a browser. The mechanism is HTTPS.
- CID receives the approved PDF by authorized delivery. The arrow is dashed. CID stays outside the system.
- The developer pushes code to GitLab.com. The push contains code only. It contains no case data. CI on GitLab.com uses simulated model responses.
- The Ollama model library is used at setup only. The mechanism is model download over HTTPS.
- The police certificate authority supplies the production TLS certificate. The prototype uses a self-signed certificate instead.
- The production target uses an internal GitLab server, not GitLab.com. That server is not part of this prototype diagram.

## Part 2 — Components and containers

The diagram is the prototype. `ollama`, `evaluator`, and `backup` run on the macOS host. The other services run in Docker Compose on three networks: `frontend`, internal `backend`, and `host_access`. `postgres` and `redis` stay on `backend` only. `mlflow` is on 127.0.0.1:5000. `grafana` is on 127.0.0.1:3000. On the production target, `ollama` moves into Compose on `backend` and uses the NVIDIA GPU. `worker` then calls it at port 11434 on that network. `host_access` is not used for `ollama` in production.

```mermaid
flowchart TB
  subgraph userNet ["User network"]
    browser[Browser]
  end

  subgraph compose ["Docker Compose"]
    subgraph frontend ["frontend"]
      proxy["proxy nginx, frontend and backend"]
    end
    subgraph backend ["backend, internal"]
      web["web Django 5.2.18, Gunicorn 26.2.0"]
      worker["worker Celery 5.6.3, also on host_access"]
      redis["redis 7.4.11"]
      postgres["postgres 17.11, databases app and mlflow"]
      mlflow["mlflow, also on host_access"]
      prometheus[prometheus]
      grafana["grafana, also on host_access"]
    end
    subgraph hostAccess ["host_access, bridge, not internal"]
      hostNote["worker, mlflow, and grafana"]
    end
    pdf[pdf_exports]
    artifacts[mlflow_artifacts]
    pgdata[postgres_data]
    redisData[redis_data]
    promData[prometheus_data]
    grafData[grafana_data]
  end

  subgraph host ["macOS host"]
    adminBrowser[Admin browser]
    ollama["ollama native"]
    evaluator["evaluator uv CLI"]
    backup["backup launchd script"]
    backupRepo["backup_repo outside Docker"]
  end

  browser -->|"HTTPS 443. Port 80 redirects to 443"| proxy
  adminBrowser -->|"HTTP 127.0.0.1:5000"| mlflow
  adminBrowser -->|"HTTP 127.0.0.1:3000"| grafana
  proxy -->|"HTTP 8000"| web
  web -->|"SQL 5432 database app"| postgres
  worker -->|"SQL 5432 database app"| postgres
  mlflow -->|"SQL 5432 database mlflow"| postgres
  web -->|"Celery broker protocol 6379"| redis
  worker -->|"Celery consumer, Redis protocol 6379"| redis
  worker -->|"HTTP REST 11434 via host.docker.internal, host_access"| ollama
  evaluator -->|"HTTP REST 11434 localhost"| ollama
  evaluator -->|"MLflow REST 127.0.0.1:5000"| mlflow
  web -->|"file write"| pdf
  mlflow -->|"file write"| artifacts
  postgres -->|"file write"| pgdata
  redis -->|"file write"| redisData
  prometheus -->|"file write"| promData
  grafana -->|"file write"| grafData
  backup -->|"pg_dump -Fc, SQL 5432"| postgres
  backup -->|"restic, file read"| pdf
  backup -->|"restic, file read"| artifacts
  backup -->|"restic, encrypted file write"| backupRepo
  prometheus -->|"HTTP /metrics port 8000. nginx blocks /metrics"| web
  prometheus -->|"HTTP /metrics port 9808"| worker
  grafana -->|"HTTP 9090 PromQL"| prometheus
```

`mlflow` listens on 127.0.0.1:5000. `grafana` listens on 127.0.0.1:3000. `backup` is a host script. `backup_repo` is an encrypted restic folder outside Docker. On the production target, `backup_repo` is a separate backup disk or server.

## Part 3 — Internal modules

### `web` Django apps

| App | Responsibility |
|---|---|
| accounts | Login, roles, section, and case permissions. |
| cases | Case records and assignment. |
| findings | Structured findings, evidence IDs, conclusions, and limitations. |
| report_templates | Versioned forms and templates for each report type. |
| generation | `POST` and `GET /api/v1/generation-jobs`. Queue the job. |
| review | Show findings beside the draft. Edit, reject, or regenerate. |
| approval | A different supervisor approves one exact version. |
| export | Build the approved PDF with WeasyPrint. |
| audit | Append-only history of inputs, edits, and approvals. |
| api | Django REST Framework routes under `/api/v1`. |

### `worker` modules

| Module | Responsibility |
|---|---|
| prompt_builder | Build the prompt from the template and the permitted findings. |
| ollama_client | Call `ollama` over HTTP. Apply the locked generation settings. |
| output_validator | Run the nine validators V1–V9 (Section D). |
| result_writer | Write the draft or the failure to `postgres`. Do not overwrite a newer edit. |

## Part 4 — Component table

| Component | Responsibility | Exact technology | Interfaces (in/out) | Inputs | Outputs | Depends on | Failure behavior | Deployment location |
|---|---|---|---|---|---|---|---|---|
| `proxy` | HTTPS entry. Redirect port 80 to 443. Block `/metrics`. | `nginx:1.30.5-alpine`. | In: browser HTTPS 443. Out: HTTP 8000 to `web`. | Browser requests. TLS certificate. | Forwarded requests. | `web` | Users cannot open the system. Saved rows stay in `postgres`. | Prototype and production: Compose. |
| `web` | Screens, permissions, jobs, review, approval, and PDF export. | Python 3.12.14. Django 5.2.18. Django REST Framework 3.18.3. Gunicorn 26.2.0. psycopg 3.3.6. WeasyPrint 70.0. django-prometheus 2.5.0. The Dockerfile installs WeasyPrint's system libraries (Pango, HarfBuzz, and fonts) from the Debian packages, so PDF export works inside the container. | In: HTTP 8000 from `proxy`. Out: SQL 5432, Redis 6379, file write to `pdf_exports`, `/metrics` on 8000. | Session, findings, approval action. | HTML pages, job JSON, approved PDF. | `postgres`, `redis`, `pdf_exports` | If `postgres` is down, `web` shows a maintenance error and makes no partial write. If `redis` is down, `web` refuses new generation jobs with a clear message. Saved work stays. | Prototype and production: Compose. |
| `worker` | Run one generation job. Validate the model text. Save the result. | Celery 5.6.3. redis client 8.1.0. psycopg 3.3.6. requests 2.34.2. prometheus_client 0.26.0. Python 3.12.14. | In: Celery tasks from `redis`. Out: SQL 5432, HTTP 11434, `/metrics` on 9808. | Job id and findings snapshot. | Draft row or failed status. | `redis`, `postgres`, `ollama` | `ollama` down or timeout: job marked failed, inputs kept, manual drafting available. Worker crash during a job: late acknowledgement returns the task to the queue. The idempotency key prevents a duplicate job. A late result does not overwrite a newer edit. | Prototype and production: Compose. Prefork pool, concurrency 1. |
| `redis` | Broker for generation tasks. No result backend. | Redis 7.4.11. Image tag `redis:7.4.11`. `appendonly yes`. | In: broker protocol 6379 from `web`. Out: task delivery to `worker`. | Task messages. | Tasks for `worker`. | `redis_data` | `redis` down: `web` refuses new generation jobs with a clear message. Saved work in `postgres` is unaffected. | Prototype and production: Compose. Not published on the host. `backend` only. |
| `postgres` | Store users, cases, jobs, drafts, approvals, and audit rows. Store MLflow tracking rows in database `mlflow`. | PostgreSQL 17.11. Image tag `postgres:17.11`. | In: SQL 5432 from `web`, `worker`, `mlflow`, and `backup`. Out: files in `postgres_data`. | Rows and transactions. | Query results. | `postgres_data` | `postgres` down: `web` shows a maintenance error. No partial writes. | Prototype and production: Compose. Not published on the host. `backend` only. |
| `ollama` | Serve one model. No database access and no approval rights. | Ollama 0.40.6. Models `mistral:7b-instruct-v0.3-q4_K_M` and `qwen3:8b`. | In: HTTP REST 11434. Out: draft text and timing fields. | Prompt and options. | Generated text, `prompt_eval_count`, durations. | Model files in `~/.ollama/models` on the Mac. | Down or timeout: `worker` marks the job failed, keeps the inputs, and leaves manual drafting available. | Prototype: native macOS, Metal GPU. Production: Compose container with the NVIDIA GPU. Production GPU memory stays Estimated. |
| `mlflow` | Track comparison runs. Store fictional artifacts only. | `ghcr.io/mlflow/mlflow:v3.16.1-full`. | In: MLflow REST 127.0.0.1:5000 from `evaluator` and the admin browser. Out: SQL 5432 database `mlflow`, file write to `mlflow_artifacts`. | Parameters, metrics, fictional outputs. | Run records and artifacts. | `postgres`, `mlflow_artifacts` | `mlflow` down: `evaluator` fails with an error. Production drafting is unaffected. | Prototype and production: Compose. Bound to 127.0.0.1:5000. |
| `prometheus` | Scrape `/metrics` from `web` and `worker`. | `prom/prometheus:v3.15.0`. | In: HTTP 8000 `/metrics`, HTTP 9808 `/metrics`. Out: HTTP 9090 to `grafana`. | Metric samples. | Time series. | `web`, `worker` | `prometheus` down: monitoring gap only. No effect on users. | Prototype and production: Compose. Not published on the host. |
| `grafana` | Show dashboards and alerts. | `grafana/grafana-oss:13.0.2`. UI port 3000. | In: HTTP 127.0.0.1:3000 from the admin browser. Out: HTTP 9090 PromQL to `prometheus`. | PromQL queries. | Dashboards. | `prometheus` | `grafana` down: monitoring gap only. No effect on users. | Prototype and production: Compose. Bound to 127.0.0.1:3000. |
| `evaluator` | Run MLflow comparisons on the host. | Python 3.12.14 via uv 0.12.7. requests 2.34.2. mlflow 3.16.1. | Out: HTTP 11434 to `ollama`, MLflow REST 127.0.0.1:5000 to `mlflow`. | Fictional cases, prompt, model name. | MLflow runs. | `ollama`, `mlflow` | `mlflow` down: the CLI fails with an error. Drafting by `web` and `worker` is unaffected. | Prototype: macOS host. It is not in the casework path. Production comparisons are outside the drafting containers. |
| `pdf_exports` | Hold approved PDFs. | Docker named volume. | In: file write from `web`. | PDF bytes. | PDF files. | `web` | Export fails. The approved row in `postgres` stays. The user can retry. | Prototype and production: Compose volume. |
| `mlflow_artifacts` | Hold fictional evaluation files. | Docker named volume. | In: file write from `mlflow`. | Artifact files. | Artifact files. | `mlflow` | Artifact save fails. Case rows in database `app` stay. | Prototype and production: Compose volume. |
| `postgres_data` | Hold PostgreSQL files for database `app` and database `mlflow`. | Docker named volume. | In: file write from `postgres`. | Database files. | Database files. | `postgres` | Volume loss is restored from `backup_repo`. | Prototype and production: Compose volume. |
| `redis_data` | Hold the Redis append-only file. | Docker named volume. | In: file write from `redis`. | Task data. | Task data. | `redis` | A lost volume drops queued tasks. Case rows in `postgres` stay. This volume is not in the nightly backup. | Prototype and production: Compose volume. |
| `prometheus_data` | Hold Prometheus time series for 30 days. | Docker named volume. | In: file write from `prometheus`. | Metric samples. | Time series. | `prometheus` | A lost volume drops monitoring history. Drafting is unaffected. This volume is not in the nightly backup. | Prototype and production: Compose volume. |
| `grafana_data` | Hold Grafana state. Dashboards are provisioned from Git. | Docker named volume. | In: file write from `grafana`. | Dashboard state. | Dashboard state. | `grafana` | A lost volume drops local Grafana state. Dashboards in Git stay. | Prototype and production: Compose volume. |
| `backup` | Run the nightly `pg_dump -Fc` and the restic copy. | Host script. launchd on the Mac. restic 0.19.1. | Out: SQL 5432 to `postgres`. File read of `pdf_exports` and `mlflow_artifacts`. File write to `backup_repo`. | Database rows and volume files. | Dump and restic snapshot. Backup log. | `postgres`, `pdf_exports`, `mlflow_artifacts`, `backup_repo` | Failure leaves live data unchanged. The failure is visible in the backup log. One restore test is required on the prototype. It has not been run. | Prototype: macOS host. Production: host script writing to a separate backup disk or server. |
| `backup_repo` | Hold the encrypted restic repository. | Folder outside Docker. | In: restic file write from `backup`. | Encrypted snapshots. | Restore data. | `backup` | Loss of this folder removes the backup copies. Live data in Docker stays until a separate failure. | Prototype: folder on the Mac, for example an external drive. Production: separate backup disk or server. |

Production monitoring adds the NVIDIA DCGM exporter and node-exporter. They are not part of the prototype diagram.

### Architectural boundaries

| Boundary | Components |
|---|---|
| Client/UX | Browser and Django templates. |
| API/Edge | nginx `proxy` and the DRF API under `/api/v1`. |
| Domain | Django apps and `worker`. |
| Data & Events | `postgres` and the `redis` queue. |
| Infrastructure | Docker Compose, native `ollama`, `prometheus`, `grafana`, and `backup`. |

## Part 5 — Consistency check

Section A, Appendix A, and this section do not use different numbers for the same fact.

The names below are locked in Appendix A and match this section:

- Components `evaluator` and `backup`.
- Databases `app` and `mlflow`.
- Volumes `postgres_data`, `pdf_exports`, `mlflow_artifacts`, `redis_data`, `prometheus_data`, and `grafana_data`.
- Networks `frontend`, internal `backend`, and `host_access`.
- `backup_repo` outside Docker.
- Ports: nginx 443 and 80, `web` 8000, `postgres` 5432, `redis` 6379, `mlflow` 127.0.0.1:5000, `prometheus` 9090, `grafana` 127.0.0.1:3000, worker metrics 9808, `ollama` 11434.
- django-prometheus 2.5.0 and prometheus_client 0.26.0.
- The Django app is `report_templates`, so it does not clash with Django's templates folder.

GitLab.com is the prototype remote. The production remote is an internal GitLab server. The other production differences are in the component table and in Section F.

# C. Interfaces and communication

The API prefix is `/api/v1`.

Every API error uses this body:

```json
{"error": {"code": "...", "message": "...", "fields": {}}}
```

`fields` is present for validation errors. It is an empty object for other errors.

## Part 1 — Communication overview

| Interface | Caller → consumer | Sync or async | Mechanism | Why |
|---|---|---|---|---|
| Browser pages | Browser → `proxy` → `web` | Sync | HTTPS, then HTTP 8000 | The page is a Django template. The session cookie stays on the request. |
| Generation job | Browser → `web` → `redis` → `worker` | Async | HTTPS, then Redis protocol 6379, then Celery | Generation takes seconds. The page must not wait for it. |
| Model call | `worker` → `ollama` | Sync, inside the async job | HTTP REST 11434 | The task needs the draft before it can save a result. |
| Approval and export | Browser → `proxy` → `web` | Sync | HTTPS, then HTTP 8000 | The supervisor waits for a yes or a no. The PDF is returned on that request. |
| Metrics | `prometheus` → `web` and `worker` | Pull every 15 s | HTTP `/metrics` | Scraping stays inside the Compose network. `proxy` blocks `/metrics` from outside. |
| Evaluation | `evaluator` → `ollama` and `mlflow` | Sync | HTTP REST | Comparisons run offline. They are not part of casework. |

The browser creates a job and receives HTTP 202. `web` queues the job in `redis`. `worker` processes it. The browser polls status.

## Part 2 — Interface contracts

### I1 — Create a generation job

| Item | Contract |
|---|---|
| Caller → consumer | Browser → `proxy` → `web` |
| Protocol | HTTPS to `proxy`. HTTP 8000 to `web`. |
| Endpoint | `POST /api/v1/generation-jobs` |
| Authentication | Django session cookie and `X-CSRFToken`. The user must have permission on the case. |
| Request headers | `Idempotency-Key`: UUID, required. Stored 24 hours. Unique per user. |
| Request body | `case_id`, `report_type`, `input_revision_id`, `template_version_id`. IDs only. The browser never sends findings text or prompt text. |
| Success | `202 Accepted`. Body: `job_id`, `status` `"queued"`, `poll_url`, `created_at`. |
| Same key, same body | `200`. Body is the existing job. |
| Same key, different body | `409`. Code `idempotency_conflict`. |
| Other errors | `400` `validation_error` with a field list. `401` `not_authenticated`. `403` `forbidden`. `404` `not_found`. `409` `revision_not_latest`. `413` `input_too_large` when stored `examiner_notes` are over 14,413 characters. `503` `queue_full` with `Retry-After: 30` when `postgres` already has 10 waiting jobs. `503` `queue_unavailable` when `redis` is down. |
| Timeout | nginx `proxy_read_timeout` 30 s. Gunicorn timeout 30 s. `postgres` `statement_timeout` 10 s. |
| Retry | The browser does not retry a 202. It may retry a 503 `queue_full` after 30 s, with the same `Idempotency-Key`. |
| Idempotency | The key plus the user returns one job. |
| Versioning | Prefix `/api/v1`. A breaking change uses `/api/v2`. |
| Consistency | `web` inserts the job and counts waiting jobs in one `postgres` transaction, holding a PostgreSQL advisory lock so the 10-job limit cannot be exceeded by simultaneous requests. The Celery task is sent only after the transaction commits (`transaction.on_commit`). If sending to `redis` fails, the job is marked failed with code `queue_unavailable` and the response is `503` `queue_unavailable`. |

`web` loads the revision from `postgres` by `input_revision_id`. It counts `examiner_notes` there.

### I2 — Poll a generation job

| Item | Contract |
|---|---|
| Caller → consumer | Browser → `proxy` → `web` |
| Protocol | HTTPS, then HTTP 8000 |
| Endpoint | `GET /api/v1/generation-jobs/{job_id}` |
| Authentication | Django session cookie. The user must be allowed to see the case. |
| Request body | None. |
| Polling | Every 2 s. After 200 s the page stops and shows "still processing, check again". |
| Response | `job_id` and `status`: `queued`, `processing`, `completed`, `failed`, or `superseded`. `superseded`: the expert's newer edit was kept. The page offers regenerate from the latest revision. |
| Completed | Draft sections, each with a source reference. Version block: model, prompt, template, application. |
| Failed | `error.code` is one of `ollama_timeout`, `ollama_unavailable`, `invalid_output`, `invented_fact`, or `critical_content_missing`. `ollama_timeout` and `ollama_unavailable` offer manual drafting. `invalid_output`, `invented_fact`, and `critical_content_missing` offer regenerate. |
| Timeout | Same as I1 for each poll: 30 s at nginx and Gunicorn. |
| Retry | The next poll is the retry. A failed job is not started again by polling. |
| Idempotency | Read only. |
| Versioning | `/api/v1`. |

### I3 — Approve a report version

| Item | Contract |
|---|---|
| Caller → consumer | Supervisor's browser → `proxy` → `web` |
| Protocol | HTTPS, then HTTP 8000 |
| Endpoint | `POST /api/v1/report-versions/{version_id}/approve` |
| Authentication | Django session cookie and `X-CSRFToken`. The caller must be a supervisor for the section. |
| Request body | `version_number`. It must match the current version. |
| Success | `200`. The approved version id and `approved_at`. |
| Errors | `403` `self_approval_forbidden`. `409` `version_changed`. `409` `already_approved`. `401` `not_authenticated`. `404` `not_found`. |
| Transaction | One `postgres` transaction writes the approval and its audit row. |
| Timeout | Same web limits as I1. `statement_timeout` 10 s. |
| Retry | A repeat after success returns `409` `already_approved`. |
| Idempotency | The version can be approved once. |
| Versioning | `/api/v1`. |

### I4 — Download the approved PDF

| Item | Contract |
|---|---|
| Caller → consumer | Browser → `proxy` → `web` |
| Protocol | HTTPS, then HTTP 8000 |
| Endpoint | `GET /api/v1/report-versions/{version_id}/pdf` |
| Authentication | Django session cookie. The user must be allowed to see the approved report. |
| Success | `200`. Content type `application/pdf`. Approved versions only. |
| Errors | `409` `not_approved`. `403` `forbidden`. `401` `not_authenticated`. `404` `not_found`. |
| Timeout | Same web limits as I1. |
| Retry | Safe to repeat. The PDF is built from the approved version. |
| Idempotency | Read only. |
| Versioning | `/api/v1`. |

### I5 — Celery task

| Item | Contract |
|---|---|
| Caller → consumer | `web` → `redis` → `worker` |
| Protocol | Celery over Redis protocol 6379 |
| Task name | `generation.run_job.v1` |
| Payload | `job_id` only. `redis` does not store case text. |
| Authentication | The Compose network. The browser cannot reach `redis`. |
| Settings | `acks_late` true. Reject the task if the worker is lost. Soft time limit 180 s. Hard time limit 200 s. |
| Retry | Once, after 5 s, and only for an `ollama` connection error. The retry writes one log line and increments `ollama_retry_total` on `worker` port 9808. |
| No retry | Timeout and invalid output. The job is marked failed. The user can regenerate. |
| Idempotency | The `Idempotency-Key` already created one job. A redelivered task uses the same `job_id`. |
| Error handling | A lost worker returns the task to the queue. `result_writer` will not create a second draft. |
| Versioning | The `.v1` suffix is the task version. |

### I6 — Generate one draft

| Item | Contract |
|---|---|
| Caller → consumer | `worker` → `ollama` |
| Protocol | HTTP REST |
| Endpoint | `POST http://host.docker.internal:11434/api/generate` on the prototype. On the production target the host name is the Compose service `ollama`, still port 11434. |
| Request body | `model`, system prompt, user prompt, `stream` false, `keep_alive` `"30m"`, `format` as the JSON schema for the draft sections. Options: `num_ctx` 8192, `num_predict` 1024, `temperature` 0.2, `seed`. For `qwen3:8b`, also `think` false. |
| Response fields used | `response`, `prompt_eval_count`, `eval_count`, `total_duration`, `load_duration`, `eval_duration`. |
| Authentication | None. `ollama` is reachable from `worker` and from localhost only. |
| Timeout | Client timeout 180 s. |
| Retry | Connection refused: one retry, under the I5 rule. That attempt writes the log line and increments `ollama_retry_total`. |
| No retry | HTTP 404 model not found: status failed, and a configuration alert. Timeout: failed, code `ollama_timeout`. Body is not valid JSON, or it fails the schema: failed, code `invalid_output`. |
| Idempotency | One task calls `ollama` for one `job_id`. The retry uses the same job. |
| Versioning | The saved draft stores the model name, prompt version, and template version. |

### I7 — Save the result

| Item | Contract |
|---|---|
| Caller → consumer | `worker` → `postgres` |
| Protocol | SQL on port 5432, database `app` |
| What is written | One transaction. |
| Rule | The draft is saved only if the job is still `processing` and its input revision is still the latest. |
| If the expert saved a newer edit | The job becomes `superseded`. Nothing is overwritten. |
| Timeout | `statement_timeout` 10 s. |
| Retry | The transaction is attempted once in the task. A lost worker redelivers the task under I5. |
| Idempotency | The status check stops a second write. |
| Versioning | The draft row stores prompt, template, model, and application versions. |

### I8 — Metrics scrape

| Item | Contract |
|---|---|
| Caller → consumer | `prometheus` → `web` and `worker` |
| Protocol | HTTP |
| Endpoints | `web` `/metrics` on port 8000. `worker` `/metrics` on port 9808, including `ollama_up` and `ollama_retry_total`. |
| Interval | 15 s. |
| Authentication | Compose network only. `proxy` blocks `/metrics` from outside. |
| Timeout | Scrape timeout 10 s. |
| Retry | The next scrape is 15 s later. |
| Effect of failure | A missed scrape is a monitoring gap. Users are not affected. |
| Versioning | Metric names stay stable for the Grafana dashboards. |

### I9 — Offline evaluation

| Item | Contract |
|---|---|
| Caller → consumer | `evaluator` → `ollama`, and `evaluator` → `mlflow` |
| Ollama | `POST /api/generate` on localhost port 11434. The body and the timeout match I6. |
| MLflow | MLflow REST at `127.0.0.1:5000`. |
| Authentication | Localhost only. No case data is sent. |
| Timeout | The Ollama client timeout is 180 s. The MLflow client timeout is 30 s. |
| Retry | Not part of casework. A failed run is an error in the CLI. |
| Idempotency | Each comparison is a new MLflow run. |
| Versioning | The run records model, prompt, template, dataset, and application versions. |
| Failure | If `mlflow` is down, the CLI fails. Drafting by `web` and `worker` continues. |

## Part 3 — Realistic example

The case `FP-TEST-2026-001` is fictional. It is not one of the 12 evaluation cases. The browser sends IDs only.

I1 request:

```http
POST /api/v1/generation-jobs HTTP/1.1
Host: reports.example.police
Cookie: sessionid=example-session
X-CSRFToken: example-csrf-token
Idempotency-Key: 11111111-1111-4111-8111-111111111111
Content-Type: application/json

{
  "case_id": "FP-TEST-2026-001",
  "report_type": "fingerprint",
  "input_revision_id": "rev_test_001",
  "template_version_id": "tmpl_fp_1"
}
```

I1 response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "job_id": "job_test_001",
  "status": "queued",
  "poll_url": "/api/v1/generation-jobs/job_test_001",
  "created_at": "2026-10-19T09:00:00Z"
}
```

The stored findings, which the browser did not send, are: lift FP-T-01 from a training glass in Room 2 has broken ridge detail. Results record it as of no value for comparison. There is no conclusion. The limitation is that the lift cannot identify or exclude any person.

I2 response when the job is completed:

```json
{
  "job_id": "job_test_001",
  "status": "completed",
  "sections": [
    {
      "heading": "Items Received",
      "text": "Fingerprint lift FP-T-01 was received from a training glass in Room 2.",
      "source_references": ["FP-T-01"]
    },
    {
      "heading": "Results",
      "text": "Latent print FP-T-01 is of no value for comparison.",
      "source_references": ["FP-T-01"]
    }
  ],
  "versions": {
    "model": "mistral:7b-instruct-v0.3-q4_K_M",
    "prompt": "prompt_1",
    "template": "tmpl_fp_1",
    "application": "app_example"
  }
}
```

I2 response when the job fails on timeout:

```json
{
  "job_id": "job_test_001",
  "status": "failed",
  "error": {
    "code": "ollama_timeout",
    "message": "Drafting timed out. Write the draft manually. Your findings are saved.",
    "fields": {}
  }
}
```

## Part 4 — Sequence

```mermaid
sequenceDiagram
  participant Expert
  participant Browser
  participant proxy
  participant web
  participant postgres
  participant redis
  participant worker
  participant ollama

  Expert->>Browser: Request draft
  Browser->>proxy: HTTPS POST /api/v1/generation-jobs
  proxy->>web: HTTP 8000
  web->>postgres: SQL load revision, count waiting jobs (advisory lock)

  alt validation error 400 or input too large 413
    web-->>proxy: HTTP 400 validation_error or 413 input_too_large
    proxy-->>Browser: HTTPS error body
  else queue full or redis down
    web-->>proxy: HTTP 503 queue_full (Retry-After 30) or 503 queue_unavailable
    proxy-->>Browser: HTTPS error body
  else same Idempotency-Key and same body
    web-->>proxy: HTTP 200 existing job
    proxy-->>Browser: HTTPS existing job
  else new job
    web->>postgres: SQL insert job status queued (one transaction)
    Note over web,redis: Task sent only after commit (on_commit)
    web->>redis: Redis protocol 6379 task generation.run_job.v1
    web-->>proxy: HTTP 202 job_id and poll_url
    proxy-->>Browser: HTTPS 202
    worker->>redis: Celery consumer, Redis protocol 6379
    worker->>postgres: SQL load findings by job_id
    opt worker crash during the job
      Note over worker,redis: acks_late. Task not acknowledged.
      redis->>worker: Task redelivered to the restarted worker
      Note over worker,postgres: Status check prevents a second draft.
    end
    worker->>ollama: HTTP POST /api/generate
    alt ollama timeout
      worker->>postgres: SQL status failed, ollama_timeout
    else invalid output, invented fact, or critical content missing
      worker->>postgres: SQL status failed, invalid_output / invented_fact / critical_content_missing
    else newer edit saved during generation
      worker->>postgres: SQL status superseded, no overwrite
    else output accepted and revision still latest
      worker->>postgres: SQL save draft (one transaction)
    end
    loop Poll every 2 s, stop after 200 s
      Browser->>proxy: HTTPS GET /api/v1/generation-jobs/{job_id}
      proxy->>web: HTTP 8000
      web->>postgres: SQL read job
      web-->>proxy: HTTP status, draft, or error
      proxy-->>Browser: HTTPS response
    end
    Browser-->>Expert: Draft beside findings, or failure with regenerate or manual drafting
  end
```

# D. AI technical architecture

The model phrases the expert's verified findings into report sections. The expert selects the conclusion. The model does not compare prints, approve a report, or release a PDF.

## Why AI is needed

ADR-11 limits AI to narrative wording. The flag `AI_DRAFTING_ENABLED` turns that drafting on. The baseline comparison decides whether the flag stays on.

| Report content | Who writes it |
|---|---|
| Structured fields | Software and the template |
| Conclusion sentences | The template's fixed phrase |
| Free-text examiner notes | AI drafts the wording |

The notes below are fictional.

| Examiner notes | Template-only output | AI-assisted draft |
|---|---|---|
| E01 glass tumbler, kitchen counter Loc A. CA fumed + BY40, 2 latents dev. L1 rim, partial, smeared → NV. L2 lower body, clear → compared with R-01 right thumb → ID, blind verified. Smear maybe from handling at scene. | Item E01: glass tumbler. Method: CA, BY40. Latent L1: of no value. Latent L2: of value. Conclusion: source identification. | Item E01, a glass tumbler recovered from the kitchen counter at Location A, was processed with cyanoacrylate fuming followed by BY40 dye stain. Two latent prints were developed. Latent L1, on the rim, was partial and smeared and is of no value for comparison. Latent L2, on the lower body, showed clear ridge detail and is of value for comparison. Conclusion (template phrase): Latent print L2 on item E01 and the right thumb of R-01 originated from the same source. Case-specific limitation: Smearing on latent L1 may have resulted from handling before recovery. |

### AI responsibility map

Each box is one section of the fingerprint template. Template and software share one colour. AI sections share a second colour. Expert-only sections share a third.

```mermaid
flowchart TD
  header["Section 1: Report header<br/>Software"]
  request["Section 2: Request and purpose<br/>AI drafts wording, expert verifies"]
  items["Section 3: Items received<br/>AI drafts wording, expert verifies"]
  method["Section 4: Examination method<br/>AI drafts wording, expert verifies"]
  results["Section 5: Results<br/>AI drafts wording, expert verifies"]
  conclusions["Section 6: Conclusions<br/>Template"]
  limitations["Section 7: Limitations and qualifications<br/>AI drafts wording, expert verifies"]
  review["Section 8: Review and authorisation<br/>Expert only"]
  appendices["Section 9: Appendices<br/>Expert only"]
  header ~~~ request ~~~ items ~~~ method ~~~ results ~~~ conclusions ~~~ limitations ~~~ review ~~~ appendices

  classDef ai fill:#d6eaf8,stroke:#1a5276,color:#1a252f
  classDef fixed fill:#e5e8e8,stroke:#1c2833,color:#1a252f
  classDef expert fill:#fdebd0,stroke:#7d6608,color:#1a252f

  class request,items,method,results,limitations ai
  class header,conclusions fixed
  class review,appendices expert
```

## Part 1 — Model, runtime, and execution

### 1. Model and runtime

The champion is deferred until the MLflow comparison. `mistral:7b-instruct-v0.3-q4_K_M` is the default until then. Both candidates stay in the architecture.

| Item | Mistral | Qwen |
|---|---|---|
| Ollama tag | `mistral:7b-instruct-v0.3-q4_K_M` | `qwen3:8b` |
| Ollama ID | `6577803aa9a0` | `500a1f067a9f` |
| Quantization | Q4_K_M | Q4_K_M |
| `ollama list` size | 4.4 GB | 5.2 GB |
| Loaded size (`ollama ps`) | 5.6 GB | 5.8 GB |
| Processor | 100% GPU | 100% GPU |
| Extra request field | None | `think` false |

Tags, IDs, and list sizes are from `ollama list` on this Mac. Loaded size is from Experiment 01.

On the prototype, Ollama 0.40.6 runs natively on macOS and uses the Metal GPU. `worker` calls `http://host.docker.internal:11434`. On the production target, `ollama` runs in a container on the NVIDIA GPU. That GPU memory stays Estimated.

`worker` calls one model at a time. Worker concurrency is 1.

| Setting | Value |
|---|---|
| `num_ctx` | 8192 |
| `num_predict` | 1024 |
| `temperature` | 0.2 |
| Client timeout | 180 s |
| `keep_alive` | 30 minutes |
| Seeds | 1, 2, and 3 in evaluation. Each job records its seed. |

Temperature 0.2 ran in Experiment 01. Its effect on draft quality is tested in the MLflow comparison.

Experiment 01 measured both models at 100% GPU, 5.6 GB (Mistral) and 5.8 GB (Qwen) loaded, and 1.936–10.32 s per request. Cold-start load was 2.533 s for Mistral and 1.277 s for Qwen. Warm load stayed under 0.001 s. Mistral's warm drafts added a microscope that was not in the input. Section I lists every run.

### 2. Execution steps

`worker` runs these steps for task `generation.run_job.v1`. The Celery payload is `job_id` only.

1. Load the input revision and the template version from `postgres` by `job_id`. The mechanism is SQL.
2. Validate the required fields. Enforce the 14,413-character limit on `examiner_notes`. Notes over that limit are rejected. They are not cut.
3. If `AI_DRAFTING_ENABLED` is off, stop. `worker` does not call `ollama`. Software fills the structured fields and the template phrases. `result_writer` saves the draft with the label "template-only". Steps 4–10 do not run. The expert still reviews that draft.
4. Pseudonymize. Replace names, case numbers, and dates with placeholders such as `[PERSON_1]`, `[CASE_NO]`, and `[DATE_1]`. Evidence IDs such as E01 and E02 stay as they are.
5. `prompt_builder` builds the prompt. It contains the system rules, the template's section list, the permitted findings, and the JSON output schema. The findings sit in a clearly marked data block. That block is data. It is never treated as instructions.
6. Call `ollama` with the I6 settings. `format` is the JSON schema for the draft sections. The mechanism is HTTP REST.
7. Parse the JSON.
8. `output_validator` runs the nine validators V1–V9, in order. V4–V7 are the conclusion review checks.

| ID | Check | Pass rule | Failure code |
|---|---|---|---|
| V1 | Schema | The body is valid JSON, matches the schema, and each of the five headings appears exactly once. | `invalid_output` |
| V2 | Placeholder | Every placeholder required by the template is present exactly. No unknown placeholder appears. | `critical_content_missing` |
| V3 | Reference | Every `source_references` entry points to an existing evidence ID or finding. | `invalid_output` |
| V4 | One conclusion | Every latent of value has exactly one conclusion. A latent of no value has none. | `critical_content_missing` |
| V5 | Phrase | Each conclusion phrase matches its category word for word. Narrative sections (Items Received, Examination, Results, Limitations) must not contain conclusion terms (identification, identified, exclusion, excluded, same source, different sources, inconclusive). | `critical_content_missing` |
| V6 | Inconclusive reason | Every inconclusive has a stated reason. | `critical_content_missing` |
| V7 | Prohibited phrase | No prohibited phrase from Part C of the template appears anywhere in the report. | `invented_fact` |
| V8 | Limitation | Every stated limitation appears. | `critical_content_missing` |
| V9 | Invented fact | A number, evidence ID, person name, or term from the controlled equipment and methods list appears in the draft and not in the findings. A person name that is not a placeholder is `invented_fact`. | `invented_fact` |

Experiment 01 found Mistral adding a microscope. That term fails V9. V9 can flag harmless numbers or words. Its false-positive rate is measured in the evaluation, and the controlled list is adjusted if needed.

9. Restore the placeholders with the real values. Software does this. The model does not.
10. `result_writer` saves the draft. The label is "AI draft". The row stores the model, prompt version, template version, seed, and token counts. The I7 rule applies. The draft is saved only if the job is still `processing` and the input revision is still the latest. Otherwise the job becomes `superseded` and nothing is overwritten.
11. The expert reviews the draft and edits it. The page counts those edits for the baseline comparison.

A failed check marks the job `failed` and stores the error code. The findings stay. The page offers regenerate or manual drafting. `ollama_timeout` and `ollama_unavailable` offer manual drafting. `invalid_output`, `invented_fact`, and `critical_content_missing` offer regenerate.

### 3. AI execution diagram

```mermaid
flowchart TD
  s1["Step 1: Load input revision and template"]
  s2["Step 2: Validate examiner_notes and the 14413-character limit"]
  tmpl["Step 3: Flag off. Save a template-only draft"]
  s3["Step 4: Pseudonymize names, case numbers, and dates"]
  s4["Step 5: prompt_builder builds the prompt"]
  s5["Step 6: Call ollama with the JSON schema"]
  s6["Step 7: Parse the JSON"]
  c1["V1. Schema check"]
  c2["V2. Placeholder check"]
  c3["V3. Reference check"]
  c4a["V4. One conclusion per latent of value"]
  c4b["V5. Phrase matches the category"]
  c4c["V6. Inconclusive has a reason"]
  c4d["V7. No prohibited phrase"]
  c5["V8. Limitation check"]
  c6["V9. Invented-fact check"]
  s8["Step 9: Restore placeholders in software"]
  s9["Step 10: result_writer saves the AI draft"]
  s10["Step 11: Expert reviews and edits"]
  fail["Job failed. Regenerate or draft manually"]
  keep["Expert keeps newer edit"]

  s1 -->|SQL| s2
  s2 -->|AI_DRAFTING_ENABLED off, function call| tmpl
  tmpl -->|SQL| s10
  s2 -->|AI_DRAFTING_ENABLED on, function call| s3
  s2 -->|"validation_error or input_too_large (second check in worker; web checks first), SQL"| fail
  s3 -->|function call| s4
  s4 -->|function call| s5
  s5 -->|HTTP REST| s6
  s5 -->|"ollama_timeout or ollama_unavailable → manual drafting offered, HTTP REST then SQL"| fail
  s6 -->|function call| c1
  s6 -->|"JSON cannot be parsed → invalid_output, function call then SQL"| fail
  c1 -->|pass, function call| c2
  c1 -->|invalid_output, SQL| fail
  c2 -->|pass, function call| c3
  c2 -->|critical_content_missing, SQL| fail
  c3 -->|pass, function call| c4a
  c3 -->|invalid_output, SQL| fail
  c4a -->|pass, function call| c4b
  c4a -->|critical_content_missing, SQL| fail
  c4b -->|pass, function call| c4c
  c4b -->|critical_content_missing, SQL| fail
  c4c -->|pass, function call| c4d
  c4c -->|critical_content_missing, SQL| fail
  c4d -->|pass, function call| c5
  c4d -->|invented_fact, SQL| fail
  c5 -->|pass, function call| c6
  c5 -->|critical_content_missing, SQL| fail
  c6 -->|pass, function call| s8
  c6 -->|invented_fact, SQL| fail
  s8 -->|function call| s9
  s9 -->|SQL| s10
  s9 -->|"newer edit saved → job superseded, nothing overwritten, SQL"| keep
```

## Part 2 — Schema, prompt, evaluation, and fallback

### 1. Output schema

The model returns one JSON object. `format` on the Ollama request is this schema. `heading` is one of five names. `source_references` is a list of IDs.

```json
{
  "type": "object",
  "required": ["sections"],
  "properties": {
    "sections": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["heading", "text", "source_references"],
        "properties": {
          "heading": {
            "type": "string",
            "enum": [
              "Items Received",
              "Examination",
              "Results",
              "Conclusions",
              "Limitations"
            ]
          },
          "text": { "type": "string" },
          "source_references": {
            "type": "array",
            "items": { "type": "string" }
          }
        }
      }
    }
  }
}
```

Fictional example for case FP-TEST-2026-001. This is not one of the 12 evaluation cases.

```json
{
  "sections": [
    {
      "heading": "Items Received",
      "text": "Lift FP-T-01 was received from a training glass in Room 2.",
      "source_references": ["FP-T-01"]
    },
    {
      "heading": "Results",
      "text": "Latent print FP-T-01 is of no value for comparison.",
      "source_references": ["FP-T-01"]
    }
  ]
}
```

### 2. Prompt design and versioning

Prompts for the fingerprint template live in Git.

| File | Role |
|---|---|
| `prompts/fingerprint/v1/system.txt` | System rules, including the do-not rules. |
| `prompts/fingerprint/v1/user_template.txt` | Section list, data block, and placeholders. |
| `prompts/fingerprint/v1/schema.json` | The JSON schema above. |

`prompt_builder` fills `user_template.txt` from the loaded revision. Each saved draft records `prompt_version`. A prompt change is a new directory, such as `v2`, and a new `prompt_version`.

The main do-not rules are:

- Do not add facts, equipment, or methods.
- Do not strengthen or weaken the conclusion.
- Do not remove limitations.
- Do not change placeholders.

### 3. Token budget

| Budget | Value | Status |
|---|---|---|
| `num_ctx` | 8192 | Confirmed by Experiment 01. |
| `examiner_notes` | Up to 14,413 characters, about 3600 Mistral tokens. | Calculated in Section I. |
| Output | Up to `num_predict` 1024. | Confirmed by Experiment 01. The longest measured draft was 263 tokens. |
| Instructions in the smoke-test long prompt | 112 tokens (3913 − 3801), Mistral only. | Measured on that one prompt. |
| Full production prompt | Not measured yet. | To be measured. |

### 4. Why no RAG

All draft content comes from the expert's verified findings and the template. Embeddings, chunking, a vector store, and retrieval are not used. A retrieval step would add a source of unverified text. The model only phrases the findings that the expert already entered.

### 5. Fallback

If the AI call fails or `ollama` is unavailable, the expert gets a template-only draft. Software fills the structured fields. Manual drafting is always available. The findings stay in `postgres`.

### 6. Evaluation pipeline

`evaluator` is the host CLI. It is offline from casework. It calls `ollama` with the I6 settings and writes runs to `mlflow` at `127.0.0.1:5000`.

| Step | What happens |
|---|---|
| Cases | 4 development cases. The 8 held-out cases stay unused until the champion is frozen. |
| Repeats | Seeds 1, 2, and 3. |
| Score | Drafts are scored against the expert-approved reference reports. |
| Store | Results go to MLflow, with model, prompt, template, seed, and token counts. |

The champion rule uses development cases only:

1. Highest case-level pass rate.
2. If tied, fewer invented facts.
3. If still tied, faster P90.

The choice is frozen before held-out testing. Until that freeze, `mistral:7b-instruct-v0.3-q4_K_M` remains the default.

### 7. Human correction

The expert edits every draft. The page keeps the source findings beside the draft. The supervisor approves that exact version (FR6). The supervisor cannot approve their own draft. An edit after approval needs a new approval.

# E. Data and storage

The operational tables live in database `app` on `postgres`.

## Part 1 — Logical model

`auth_user` is Django's user table. Its primary key is `bigint`. This model does not redefine it. `examiner_notes` over 14,413 characters is rejected before a revision is stored.

### 1. Tables

#### section

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| name | text | | NOT NULL, UNIQUE |

#### user_role

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| user_id | bigint | FK | NOT NULL, references `auth_user` |
| section_id | bigint | FK | NOT NULL, references `section` |
| role | text | | NOT NULL, CHECK `expert`, `supervisor`, or `admin` |

One user has one role in a section. The unique key is `(user_id, section_id)`.

#### case

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | uuid | PK | |
| case_number | text | | NOT NULL, UNIQUE |
| section_id | bigint | FK | NOT NULL, references `section` |
| report_type | text | | NOT NULL |
| assigned_expert_id | bigint | FK | NOT NULL, references `auth_user` |
| status | text | | NOT NULL, CHECK `open`, `report_submitted`, `approved`, or `closed` |
| created_at | timestamptz | | NOT NULL |

#### template_version

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_type | text | | NOT NULL |
| version_no | integer | | NOT NULL |
| form_schema | jsonb | | NOT NULL |
| section_list | jsonb | | NOT NULL |
| conclusion_phrases | jsonb | | NOT NULL |
| prompt_version | text | | NOT NULL |
| status | text | | NOT NULL, CHECK `active` or `retired` |

`section_list` holds the report headings. It is not the `section` table. The unique key is `(report_type, version_no)`.

`conclusion_phrases` holds the suitability phrases, the three categories with their phrases, the inconclusive reasons, and the prohibited-phrase list. The source is Appendix B.

#### input_revision

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| revision_no | integer | | NOT NULL |
| findings | jsonb | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

`findings` holds evidence items, findings, suitability, `conclusion_category` when a latent is of value, limitations, and `examiner_notes` (text). A latent of no value has no conclusion. The 14,413-character limit applies to `examiner_notes`. The unique key is `(case_id, revision_no)`. A row is never updated. A new edit inserts a new revision.

#### generation_job

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | uuid | PK | |
| case_id | uuid | FK | NOT NULL, references `case` |
| input_revision_id | bigint | FK | NOT NULL, references `input_revision` |
| template_version_id | bigint | FK | NOT NULL, references `template_version` |
| requested_by | bigint | FK | NOT NULL, references `auth_user` |
| idempotency_key | uuid | | NOT NULL |
| request_hash | text | | NOT NULL |
| idempotency_expires_at | timestamptz | | NOT NULL |
| status | text | | NOT NULL, CHECK `queued`, `processing`, `completed`, `failed`, or `superseded` |
| error_code | text | | NULL until a failure |
| model | text | | NULL until the call |
| prompt_version | text | | NULL until the call |
| seed | integer | | NULL until the call |
| prompt_eval_count | integer | | NULL until the response |
| eval_count | integer | | NULL until the response |
| total_duration_ms | integer | | NULL until the response |
| created_at | timestamptz | | NOT NULL |
| started_at | timestamptz | | NULL until processing starts |
| finished_at | timestamptz | | NULL until the job ends |

The unique key is `(requested_by, idempotency_key)`. `idempotency_expires_at` is 24 hours after `created_at`. After `idempotency_expires_at`, the key is ignored. A request with a new key creates a new job. No cleanup job is needed.

#### report_version

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| version_no | integer | | NOT NULL |
| source | text | | NOT NULL, CHECK `ai_draft`, `template_only`, or `manual` |
| generation_job_id | uuid | FK | NULL, references `generation_job`, UNIQUE |
| input_revision_id | bigint | FK | NOT NULL, references `input_revision` |
| template_version_id | bigint | FK | NOT NULL, references `template_version` |
| sections | jsonb | | NOT NULL |
| state | text | | NOT NULL, CHECK `draft`, `submitted`, `approved`, or `exported` |
| content_hash | text | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

The unique key is `(case_id, version_no)`. `sections` holds heading, text, and `source_references`. One job creates at most one version. Template-only and manual versions have no job.

#### approval

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_version_id | bigint | FK | NOT NULL, UNIQUE, references `report_version` |
| approver_id | bigint | FK | NOT NULL, references `auth_user` |
| decision | text | | NOT NULL, CHECK `approved` or `changes_requested` |
| comment | text | | NULL |
| decided_at | timestamptz | | NOT NULL |

`approver_id` must differ from `report_version.created_by`.

#### pdf_export

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_version_id | bigint | FK | NOT NULL, references `report_version` |
| file_path | text | | NOT NULL, path in the `pdf_exports` volume |
| sha256 | text | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

#### drafting_session

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| method | text | | NOT NULL, CHECK `ai` or `template_only` |
| expert_id | bigint | FK | NOT NULL, references `auth_user` |
| opened_at | timestamptz | | NOT NULL |
| submitted_at | timestamptz | | NULL until submit |
| approved_at | timestamptz | | NULL until approval |
| edit_count | integer | | NOT NULL, default 0 |
| change_request_count | integer | | NOT NULL, default 0 |

This table supports the baseline comparison.

#### audit_event

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigserial | PK | |
| case_id | uuid | FK | NOT NULL, references `case` |
| actor_id | bigint | FK | NOT NULL, references `auth_user` |
| action | text | | NOT NULL |
| object_type | text | | NOT NULL |
| object_id | text | | NOT NULL |
| details | jsonb | | NOT NULL |
| created_at | timestamptz | | NOT NULL |

Rows are append-only.

### 2. Indexes

| Index | Columns | Purpose |
|---|---|---|
| `generation_job` `(created_at)` WHERE `status` = `'queued'` | created_at | Partial index used for the queue limit of 10. |
| `generation_job` `(case_id)` | case_id | List jobs for one case. |
| `report_version` `(case_id, version_no)` | case_id, version_no | Supplied by the unique constraint. |
| `audit_event` `(case_id, created_at)` | case_id, created_at | Read one case history in time order. |
| `input_revision` `(case_id, revision_no)` | case_id, revision_no | Supplied by the unique constraint. |

### 3. Integrity rules

An approved `report_version` row is never updated. In the prototype it is also never deleted.

`audit_event` allows INSERT only. The application database user has no UPDATE or DELETE on it.

The self-approval rule is checked in `web`. A database trigger rejects an `approval` whose `approver_id` equals `report_version.created_by`. A CHECK on `approval` alone cannot see `created_by`.

### 4. Transaction boundaries

- Create job: `web` takes an advisory lock, counts waiting jobs, and inserts the job in one transaction. The Celery task is sent only after commit.
- Save result: `worker` writes the draft only while the job is `processing` and the revision is still latest. Otherwise it sets `superseded` and overwrites nothing.
- Approve: `web` writes the approval, the state change, and the audit row in one transaction.
- Export: `web` writes the PDF to a temporary file, renames it into `pdf_exports`, then inserts the `pdf_export` row and the audit row in one transaction.

### 5. Logical data model

```mermaid
erDiagram
  auth_user ||--o{ user_role : "user FK, SQL"
  section ||--o{ user_role : "section FK, SQL"
  section ||--o{ case : "section FK, SQL"
  auth_user ||--o{ case : "assigned expert FK, SQL"
  case ||--o{ input_revision : "case FK, SQL"
  auth_user ||--o{ input_revision : "created_by FK, SQL"
  case ||--o{ generation_job : "case FK, SQL"
  input_revision ||--o{ generation_job : "revision FK, SQL"
  template_version ||--o{ generation_job : "template FK, SQL"
  auth_user ||--o{ generation_job : "requested_by FK, SQL"
  case ||--o{ report_version : "case FK, SQL"
  generation_job |o--o| report_version : "job FK, SQL"
  input_revision ||--o{ report_version : "revision FK, SQL"
  template_version ||--o{ report_version : "template FK, SQL"
  auth_user ||--o{ report_version : "created_by FK, SQL"
  report_version ||--o| approval : "version FK, SQL"
  auth_user ||--o{ approval : "approver FK, SQL"
  report_version ||--o{ pdf_export : "version FK, SQL"
  auth_user ||--o{ pdf_export : "created_by FK, SQL"
  case ||--o{ drafting_session : "case FK, SQL"
  auth_user ||--o{ drafting_session : "expert FK, SQL"
  case ||--o{ audit_event : "case FK, SQL"
  auth_user ||--o{ audit_event : "actor FK, SQL"
```

## Part 2 — Flow, artifacts, and retention

### 1. Data flow

Casework stays in database `app`. Evaluation stays in Git and in database `mlflow`. Backup copies both. CID does not log in. The approved PDF is handed over outside the system.

```mermaid
flowchart TD
  expert[Expert]
  web[web]
  revision["input_revision in database app"]
  worker[worker]
  pseudo[Pseudonymize]
  ollama[ollama]
  validate[Validate]
  restore[Restore placeholders]
  version[report_version]
  review["Expert review and edit"]
  approval[approval]
  exportNode[export]
  pdf[pdf_exports]
  cid[CID investigator]
  gitCases["Git data/eval_cases"]
  evaluator[evaluator]
  mlflow[mlflow]
  mlflowDb["database mlflow"]
  artifacts[mlflow_artifacts]
  pg[postgres]
  backup[backup]
  backupRepo[backup_repo]

  expert -->|HTTPS| web
  web -->|SQL| revision
  revision -->|SQL| worker
  worker -->|function call| pseudo
  pseudo -->|HTTP REST| ollama
  ollama -->|HTTP REST response| worker
  worker -->|function call| validate
  validate -->|function call| restore
  restore -->|SQL| version
  version -->|SQL| review
  review -->|SQL| approval
  approval -->|SQL| exportNode
  exportNode -->|file| pdf
  pdf -.->|file, authorized delivery| cid

  gitCases -->|file| evaluator
  evaluator -->|HTTP REST| ollama
  ollama -->|HTTP REST| evaluator
  evaluator -->|MLflow REST| mlflow
  mlflow -->|SQL| mlflowDb
  mlflow -->|file| artifacts

  pg -->|"pg_dump -Fc, SQL"| backup
  pdf -->|restic, file read| backup
  artifacts -->|restic, file read| backup
  backup -->|restic, encrypted file write| backupRepo
```

### 2. Artifact separation

| Artifact type | What it is | Where stored | Versioned how |
|---|---|---|---|
| Raw | Expert-entered findings. | `input_revision` in database `app`. | New edits insert a new `revision_no`. Rows are not updated. |
| Processed | Pseudonymized prompt. | Not stored in `app`. The draft stores `prompt_version` and token counts only. | `prompt_version` points at the Git prompt. |
| Training | None. The project does not train or fine-tune a model. | None. | None. |
| Evaluation | Fictional cases and comparison runs. | Git at `data/eval_cases/fingerprint/v1/`, with `dev/` and `heldout/`. Each case is one JSON file: category, findings, reference report, and critical checklist. Runs and charts are in `mlflow` and `mlflow_artifacts`. | Git history for the case files. MLflow run id for each comparison. |
| Output | Draft and approved report text, and the PDF. | `report_version` in database `app`. PDF files in `pdf_exports`. | `version_no` on `report_version`. A new edit is a new version. |

There are 4 development cases and 8 held-out cases. Held-out cases are not used during prompt or model tuning.

### 3. Data sources and validation

| Source | Where it comes from | Check |
|---|---|---|
| Findings | The expert form in `web`. | Field validation. `examiner_notes` over 14,413 characters is rejected. It is not cut. |
| Templates | `template_version` rows. | `report_type` plus `version_no` is unique. Only `active` versions are used for new drafts. |
| Evaluation cases | Git, under `data/eval_cases/fingerprint/v1/`. | `evaluator` reads the JSON files. It does not read casework rows. |

### 4. Retention and deletion

| Item | Rule | Status |
|---|---|---|
| Prototype case data | Fictional data only. | Locked. |
| Application logs | Kept 30 days. | Locked rule. Enforcement is to be measured. |
| Idempotency keys | Expire after 24 hours. | Locked. `idempotency_expires_at` stores the time. |
| Temporary export files | Deleted after export. | Locked. |
| Audit history and approved versions | Never deleted in the prototype. | Locked. |
| Restic snapshots | 7 daily and 4 weekly. | Estimated. To be confirmed. |
| Production records | Set by records policy. | Not set in this project. |

Any deletion is done by an administrator script. The script inserts an `audit_event` row.

### 5. Sensitive data handling

| Control | Rule |
|---|---|
| Before the model | Names, case numbers, and dates are replaced with placeholders. Evidence IDs stay. |
| Placeholder map (`[PERSON_1]` → real value) | Held only in `worker` memory during the job. Never stored in `postgres`, `redis`, logs, or MLflow. |
| `redis` | The Celery payload is `job_id` only. |
| Logs | Report contents are excluded. |
| `mlflow` | Fictional evaluation data only. |
| Disk | FileVault on the prototype. LUKS on the production target. |
| Network | TLS in transit. |
| Databases | Database `app` and database `mlflow` have separate users. |

# F. Deployment and infrastructure

The diagram shows the Mac prototype. Production differences are in the table at the end of this section.

## Part 1 — Prototype deployment

Docker 29.8.2 and Docker Compose v5.6.0 are installed. `postgres:17.11`, `redis:7.4.11`, `nginx:1.30.5-alpine`, `ghcr.io/mlflow/mlflow:v3.16.1-full`, `prom/prometheus:v3.15.0`, and `grafana/grafana-oss:13.0.2` are pinned. The project image for `web`, `worker`, and `migrate` is built by CI and tagged with the commit SHA (Section G). The Dockerfile installs WeasyPrint's system libraries (Pango, HarfBuzz, and fonts) from the Debian packages, so PDF export works inside the container.

### 1. Deployment diagram

`ollama`, `evaluator`, and `backup` run on macOS. The Compose services run in the Docker Desktop VM. A Docker internal network has no route outside Docker, including the Mac host. `backend` is internal. `host_access` is a normal bridge, not internal. The VM size is about 8 GB and was not re-measured. It stays Estimated.

`proxy` is on `frontend` and `backend`. `worker`, `mlflow`, and `grafana` are on `backend` and `host_access`. `postgres` and `redis` are on `backend` only. Experiment 02 verifies `worker` → `ollama` through `host_access`.

```mermaid
flowchart TB
  subgraph mac ["MacBook Pro M4 Max, 36 GB, macOS 15.4.1"]
    ollama["ollama, native, Metal GPU, port 11434"]
    models["~/.ollama/models"]
    evaluator["evaluator, uv"]
    backup["backup, launchd"]
    backupRepo["backup_repo, outside Docker"]
    subgraph vm ["Docker Desktop VM, about 8 GB"]
      subgraph frontend ["frontend network"]
        proxy["proxy, frontend and backend, host 443 and 80"]
      end
      subgraph backend ["backend network, internal"]
        web[web]
        worker["worker, backend and host_access"]
        postgres[postgres]
        redis[redis]
        mlflow["mlflow, backend and host_access, 127.0.0.1:5000"]
        prometheus[prometheus]
        grafana["grafana, backend and host_access, 127.0.0.1:3000"]
      end
      subgraph hostAccess ["host_access, bridge, not internal"]
        hostNote["worker, mlflow, grafana"]
      end
    end
    postgresData[postgres_data]
    pdf[pdf_exports]
    artifacts[mlflow_artifacts]
    redisData[redis_data]
    promData[prometheus_data]
    grafData[grafana_data]
  end

  browser[Browser] -->|HTTPS 443| proxy
  proxy -->|HTTP 8000| web
  web -->|SQL 5432| postgres
  worker -->|SQL 5432| postgres
  mlflow -->|SQL 5432, database mlflow| postgres
  web -->|Redis protocol 6379| redis
  worker -->|Redis protocol 6379| redis
  worker -->|HTTP REST 11434, host.docker.internal, host_access| ollama
  evaluator -->|HTTP REST 11434, localhost| ollama
  evaluator -->|MLflow REST 127.0.0.1:5000| mlflow
  prometheus -->|HTTP 8000 /metrics| web
  prometheus -->|HTTP 9808 /metrics| worker
  grafana -->|HTTP 9090| prometheus
  ollama -->|file| models
  postgres -->|file| postgresData
  web -->|file| pdf
  mlflow -->|file| artifacts
  redis -->|file| redisData
  prometheus -->|file| promData
  grafana -->|file| grafData
  backup -->|pg_dump -Fc, SQL 5432| postgres
  backup -->|restic, file read| pdf
  backup -->|restic, file read| artifacts
  backup -->|restic, encrypted file write| backupRepo
```

Port 80 on `proxy` redirects to 443. `mlflow` and `grafana` are published on the host loopback only.

### 2. Containers

Memory limits are Estimated. They are set so the containers fit the Docker Desktop VM of about 8 GB.

| Service | Image | Command | Networks | Published ports | Volumes | Memory limit | Depends on |
|---|---|---|---|---|---|---|---|
| `proxy` | `nginx:1.30.5-alpine`. | nginx. Listens on 80 and 443. | frontend and backend | Host 443 and 80 | `./deploy/nginx/nginx.conf` and `./deploy/certs`, read-only | 128 MB | `web`, service_healthy |
| `migrate` | Project image. Tagged with the commit SHA by CI (Section G); release tag `v1.0.0`. | `python manage.py migrate`. Restart: no. | backend | Not published | None | None | `postgres`, service_healthy |
| `web` | Project image. Tagged with the commit SHA by CI (Section G); release tag `v1.0.0`. The Dockerfile installs WeasyPrint's system libraries (Pango, HarfBuzz, and fonts) from the Debian packages, so PDF export works inside the container. | Gunicorn on 8000. | backend | Not published | `pdf_exports` | 1 GB | `postgres` and `redis`, service_healthy. `migrate`, service_completed_successfully |
| `worker` | Project image. Tagged with the commit SHA by CI (Section G); release tag `v1.0.0`. | Celery, concurrency 1. Metrics on 9808. Celery prefork pool with concurrency 1 (not solo), so the main process still answers celery inspect ping while a job runs. | backend and host_access | Not published | None | 512 MB | `postgres` and `redis`, service_healthy |
| `postgres` | `postgres:17.11` | Listens on 5432. | backend | Not published | `postgres_data` | 1 GB | None |
| `redis` | `redis:7.4.11` | Listens on 6379. `appendonly yes`. | backend | Not published | `redis_data` | 256 MB | None |
| `mlflow` | `ghcr.io/mlflow/mlflow:v3.16.1-full`. | Listens on 5000. | backend and host_access | 127.0.0.1:5000 | `mlflow_artifacts` | 1 GB | `postgres`, service_healthy |
| `prometheus` | `prom/prometheus:v3.15.0`. | Listens on 9090. Retention 30 days. | backend | Not published | `./deploy/prometheus/prometheus.yml` read-only, and `prometheus_data` | 512 MB | None |
| `grafana` | `grafana/grafana-oss:13.0.2`. | Listens on 3000. | backend and host_access | 127.0.0.1:3000 | `./deploy/grafana/` read-only, and `grafana_data` | 256 MB | `prometheus`, service_healthy |

The limits add up to 4736 MB, which is 4.625 GB. That total is Estimated.

Each long-running service uses `restart: unless-stopped`. `migrate` stays `restart: no`. It exits when the command finishes.

`ollama` is not a container on the prototype. `evaluator` and `backup` are host programs. They are not in this table.

### 3. Storage

| Volume or folder | Used by | Contents | Backed up by |
|---|---|---|---|
| `postgres_data` | `postgres` | Files for database `app` and database `mlflow`. | `backup`, by `pg_dump -Fc` over SQL 5432. |
| `pdf_exports` | `web` | Approved PDF files. | `backup`, by restic file read. |
| `mlflow_artifacts` | `mlflow` | Fictional evaluation files. | `backup`, by restic file read. |
| `redis_data` | `redis` | Append-only task data, so queued tasks survive a restart. | Not needed. |
| `prometheus_data` | `prometheus` | Time series. Retention is 30 days. | Not needed. |
| `grafana_data` | `grafana` | Grafana state. Dashboards and the data source are provisioned from `./deploy/grafana/` in Git. | Dashboards are in Git. |
| `~/.ollama/models` | `ollama` | Model files on the Mac. | Not in the nightly backup. |
| `backup_repo` | `backup` | Encrypted restic snapshots, outside Docker. | It is the backup store. |

### 4. Ports

| Service | Internal port | Published where |
|---|---|---|
| `proxy` | 443 and 80 | Host 443 and 80. Port 80 redirects to 443. |
| `web` | 8000 | Not published. |
| `worker` | 9808 | Not published. |
| `postgres` | 5432 | Not published. |
| `redis` | 6379 | Not published. |
| `prometheus` | 9090 | Not published. |
| `mlflow` | 5000 | 127.0.0.1:5000 only. |
| `grafana` | 3000 | 127.0.0.1:3000 only. |
| `ollama` | 11434 | Native on the Mac. Not published by Docker. |

## Part 2 — Configuration, startup, and capacity

### 1. Configuration and secrets

The `.env` file is never committed. `.env.example` is in Git and has names only, with no values. On the prototype, `.env` sits on the Mac with file permission `600`. On the production target, these values are Docker secrets.

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Signs the Django session. No value is written here. |
| `DATABASE_URL` | Connection for database `app`. No value is written here. |
| `MLFLOW_DATABASE_URL` | Connection for database `mlflow`, using the `mlflow` user. No value is written here. |
| `REDIS_URL` | Connection for `redis`. No value is written here. |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` on the prototype. |
| `OLLAMA_MODEL` | Default model tag until the champion is chosen. |
| `OLLAMA_TIMEOUT_S` | `180`. |
| `OLLAMA_KEEP_ALIVE` | `30m`. |
| `QUEUE_LIMIT` | `10`. |
| `INPUT_CHAR_LIMIT` | `14413`. |
| `ALLOWED_HOSTS` | Host names Django accepts. No value is written here. |
| TLS certificate paths | Paths to the certificate and key mounted from `./deploy/certs`. No values are written here. |
| Grafana admin password | Password for the Grafana admin user. No value is written here. |

### 2. Health checks

Each service below uses interval 10 s, timeout 5 s, and 5 retries. `migrate` has no health check. It exits when the command finishes.

| Service | Check | Interval | Timeout | Retries |
|---|---|---|---|---|
| `postgres` | `pg_isready` | 10 s | 5 s | 5 |
| `redis` | `redis-cli ping` | 10 s | 5 s | 5 |
| `web` | `GET /health`. The check tests database `app` and `redis`. | 10 s | 5 s | 5 |
| `worker` | `celery inspect ping` | 10 s | 5 s | 5 |
| `mlflow` | `GET /health` | 10 s | 5 s | 5 |
| `prometheus` | `/-/healthy` | 10 s | 5 s | 5 |
| `grafana` | `/api/health` | 10 s | 5 s | 5 |
| `proxy` | HTTPS `GET /health` | 10 s | 5 s | 5 |

`ollama` is native. It has no Compose health check. At startup, and every 30 s, `worker` calls `GET /api/version`. `worker` exposes `ollama_up` on port 9808. The value is 1 or 0. On that same check, `worker` writes key `ollama_status` (`up` or `down`) to `redis` with a 60 s expiry. `web` reads that key. A missing key counts as down and shows the manual-drafting banner. The key is a status flag, not case data. Job status stays in `postgres`. `web` does not call `ollama`.

### 3. Startup order

postgres and redis (healthy) → one-off migrate → `web` → `worker` (waits until `ollama` answers) → `proxy` → `mlflow` → `prometheus` → `grafana`

Running services use `depends_on` with condition `service_healthy`. The migrate step is one-off. It uses `service_completed_successfully`. `web` starts only after that step finishes.

### 4. Clean checkout

Install Docker Desktop and Ollama → `git clone` the release tag → `ollama pull` both models and check their IDs → copy `.env.example` to `.env` → create the self-signed certificate → `docker compose up -d` → load fictional data → open `https://localhost` and run the smoke check.

The Git remote is the private GitLab.com project. The URL is not written here.

```bash
git clone --branch <release-tag> <gitlab-private-project-url>
cd forensic-report-ai
ollama pull mistral:7b-instruct-v0.3-q4_K_M
ollama pull qwen3:8b
ollama list
cp .env.example .env
chmod 600 .env
mkdir -p deploy/certs
openssl req -x509 -newkey rsa:2048 -keyout deploy/certs/key.pem -out deploy/certs/cert.pem -days 365 -nodes -subj "/CN=localhost"
docker compose up -d
docker compose run --rm web python manage.py loaddata fictional
curl -kfsS https://localhost/health
```

`ollama list` must show ID `6577803aa9a0` for Mistral and ID `500a1f067a9f` for Qwen. Those IDs are in Appendix A. Fill `.env` before `docker compose up`. The certificate is self-signed for the prototype.

### 5. Logs

Every Compose service uses the Docker `json-file` driver. `max-size` is `10m`. `max-file` is `5`. That limit is by file size. Rotation is by size, so the 30-day rule is checked during the test period by measuring the age of the oldest log line. Prometheus keeps time series for 30 days. That matches the 30-day application log rule.

### 6. Capacity

| Item | Figure | Status |
|---|---|---|
| One job | 1.936–10.32 s | Measured in Experiment 01. |
| Jobs per hour | About 349 to about 1,860 | Calculated from those times. Worker concurrency is 1. |
| Daily workload | Up to 50 requests | Estimated. |
| Worst queue wait | 103.2 s | Calculated. The queue limit is 10. |
| Polling window | 200 s | Locked. The page stops polling after 200 s. |

The hourly range uses 3600 ÷ 10.32 = 348.8, about 349, and 3600 ÷ 1.936 = 1859.5, about 1,860. The worst wait is 10 × 10.32 s = 103.2 s. 103.2 s is under the 200 s polling window.

The bottleneck is the single model instance. A second replica, or a larger GPU, is the scaling path only if monitoring shows queue waits rising. Production GPU size stays Estimated.

Workload isolation: on the prototype, `evaluator` and `worker` share the same native `ollama`, so evaluation runs are scheduled outside working hours. On the production target, evaluation runs on a separate GPU or with a reserved quota.

### 7. Production target differences

This target is described, not built.

| Item | Production target |
|---|---|
| Host | Ubuntu 24.04. |
| GPU | One NVIDIA GPU. GPU figures stay Estimated. |
| `ollama` | A container on the `backend` network, with GPU access. `worker` does not need `host_access` to reach it. |
| Disk | LUKS. |
| Secrets | Docker secrets. |
| TLS | Internal CA certificate. |
| CI | Internal GitLab runner. |
| Metrics | NVIDIA DCGM exporter and node-exporter. They are not on the prototype. |

# G. DevOps, MLOps, and lifecycle

The software release path is separate from the model path.

## Part 1 — DevOps: software release

### 1. Source control

The prototype remote is a private project on GitLab.com. The production target uses an internal GitLab server.

The branch flow is GitHub flow, using GitLab merge requests.

One branch per feature or fix → a merge request → one review → green CI → merge.

`main` is protected. Direct pushes to `main` are rejected. Releases are Git tags. The first release tag is `v1.0.0`.

Development uses Cursor. AI-generated code is reviewed, linted, and tested like any other code before merge.

### 2. CI pipeline

The file is `.gitlab-ci.yml`. Prototype CI runs on GitLab.com. The runner cannot reach `ollama` on the Mac. Tests use simulated AI responses. A real-model run is done on the Mac and logged to `mlflow`.

| Stage | Tool | What it checks | Fails when |
|---|---|---|---|
| lint | Ruff | Python style and common errors. | Ruff reports a problem. |
| test | pytest, pytest-cov | Unit tests, with simulated AI responses. Simulated cases include timeout and invalid output. | Coverage is below 80%, or any critical test fails. |
| security | pip-audit, gitleaks | Known vulnerable packages, and secrets committed by mistake. | pip-audit finds a vulnerable package, or gitleaks finds a secret. |
| config check | JSON Schema validation | `prompts/*/schema.json`, template files, and the release manifest. | A file does not match its schema. |
| evaluation evidence | Merge-request check | A change under `prompts/`, `templates/`, `OLLAMA_MODEL`, or `data/eval_cases/`. | The change has no evaluation evidence file (`releases/evidence-<version>.json`, defined in Part 2) showing an MLflow run ID and all quality gates passed. |
| build | Docker build | Builds the project image for `web` and `worker`. Tags it with the commit SHA. Pushes it to the GitLab Container Registry. A release tag also tags the image `v1.0.0`. | The build fails. |

Held-out cases are not used to tune the prompt or the model. The GitLab.com job does not call `ollama`.

### 3. Build artifacts

| Artifact | Produced by | Stored in | Versioned by |
|---|---|---|---|
| Project image | The build stage. | GitLab Container Registry. | The commit SHA. A release tag also applies `v1.0.0`. |
| Coverage report | pytest-cov. | The CI job artifacts. | The pipeline for that commit. |
| Test report | pytest. | The CI job artifacts. | The pipeline for that commit. |
| Release manifest | Written in the release merge request from the approved versions and the evaluation evidence file. The config check validates it. | Git. | The manifest version and the Git tag. |
| Evaluation evidence file | The local evaluation on the Mac. | Git, at `releases/evidence-<version>.json`. | The version in the file name. |

### 4. Environment management

`uv.lock` pins the Python packages. `docker-compose.yml` pins the image tags. Each environment has its own `.env`: development, testing, and the production target. `.env` is never committed. The same image runs in every environment. Only `.env` changes.

### 5. Database migrations

Every migration stays compatible with the previous release. New columns are added first. Old columns are removed only in a later release. Rolling back the application does not break the database.

## Part 2 — MLOps: AI behaviour lifecycle

### 1. Why this path is separate

DevOps releases code. MLOps here controls behaviour-changing configuration: the model, prompt, template, phrase lists, and evaluation dataset. That configuration can change draft quality even when no code changes, so every such change must be evaluated.

### 2. Versioned items

| Item | Where | Version identifier |
|---|---|---|
| Model | `ollama` on the Mac. | Ollama tag plus ID. Default: `mistral:7b-instruct-v0.3-q4_K_M`, ID `6577803aa9a0`. |
| Prompt | Git. | `prompts/fingerprint/vN`. |
| Template and phrase lists | Git, at `templates/<report_type>/vN.json`. `load_templates` loads them into `template_version` during release. Those rows are read-only copies. The app has no screen to edit them. | `report_type` plus `version_no`. |
| Evaluation dataset | Git. | `data/eval_cases/fingerprint/v1`, Git tag `dataset-v1`. |
| Ollama runtime | Native Ollama on the prototype. | `0.40.6`. |
| Release manifest | Git. | `releases/manifest-<version>.json`. |

### 3. Release manifest

This JSON is fictional. It is not a measured release.

```json
{
  "app_version": "v1.0.0",
  "image_tag": "v1.0.0",
  "model_tag": "mistral:7b-instruct-v0.3-q4_K_M",
  "model_id": "6577803aa9a0",
  "prompt_version": "prompts/fingerprint/v1",
  "template_version": "fingerprint:1",
  "dataset_version": "dataset-v1",
  "ollama_version": "0.40.6",
  "mlflow_run_id": "run_example_001",
  "gate_results": {
    "data": "passed",
    "model": "passed",
    "fairness_safety": "passed",
    "system": "passed",
    "business": "reported"
  },
  "approved_by": "example-system-owner",
  "reviewed_by": "example-supervisor"
}
```

### 4. Experiment tracking

`evaluator` writes each comparison to `mlflow`. Seeds are 1, 2, and 3. Real case data is never logged.

| Record | What is stored |
|---|---|
| Parameters | Model, prompt, template, and dataset versions. Code commit. Temperature. Seed. Hardware. Reason for the change. |
| Metrics | Factual support, omissions, critical errors, readability, generation time, memory, case-level pass rate, and generation-level pass rate. |
| Artifacts | Fictional outputs, scores, charts, and the release manifest. |
| Decision | Accepted or rejected, with expert comments. |

### 5. Evaluation evidence

`evaluator` runs on the Mac. It logs the run to `mlflow`. It exports `releases/evidence-<version>.json`. The file contains the MLflow run ID and each gate result. The file is committed in the merge request. CI checks that file. The GitLab.com runner cannot reach `ollama` or `mlflow`.

### 6. Quality gates

The 95% support figure and the 120 s P90 figure are targets. They are not measured yet.

| Gate | Check | Blocks release if |
|---|---|---|
| Data | Required fields and valid references. | A required field is missing, or a reference is not valid. |
| Model | Claims supported, and critical content at case level. | Fewer than 95% of claims are supported, or any case has a critical error. |
| Fairness and safety | Wording, and prompt-injection tests. | The wording is biased, or a prompt injection succeeds. |
| System | Generation time and memory. | P90 generation time is over 120 s, or the run is out of memory. |
| Business | Total drafting, correction, and approval time against template-only drafting. | It does not block. The result is reported to the system owner for the decision. |

### 7. Release approval

The system owner approves the release in the merge request. GitLab CI has a manual job named `approve-release`. A supervisor reviews sample drafts before any new model, prompt, or template goes live.

### 8. Monitoring after release

| Area | What is watched | Where |
|---|---|---|
| System | Availability, errors, latency, and the queue. | `prometheus` and `grafana`. |
| AI | Expert corrections and quality flags. | Application rows. |
| Data | Drift in input length and in the report mix. | Application rows. |

The thresholds are in Section H.

### 9. Rollback

Rollback redeploys the previous release manifest. That restore uses the previous image tag, model, `prompt_version`, and `template_version`. Case rows and audit rows stay. Migrations are backward compatible, so the older application still runs on the current database. The previous model stays in `ollama` (no `ollama rm`) until the next release has been stable for one week (Estimated period). One rollback demonstration is required on the prototype. It has not been run.

### 10. Lifecycle

```mermaid
flowchart TD
  subgraph devops ["DevOps: software release"]
    branch[Feature branch]
    mr[Merge request]
    behave{Behaviour change?}
    ci["CI: lint, test, security, config, evidence, build"]
    review[Review]
    mainNode[main]
    manifest[Release manifest]
    owner["Owner approval, approve-release"]
    tag[Git tag]
    deploy[docker compose deploy]
    monitor[Monitor]
    alert{Alert?}
    rollback[Previous release manifest]
  end

  subgraph mlops ["MLOps: AI behaviour"]
    evaluator[evaluator on the Mac]
    mlflow[mlflow]
    gates[Quality gates]
    evidence[Evidence file]
  end

  branch -->|git push, HTTPS| mr
  mr -->|GitLab CI| ci
  mr -->|behaviour check| behave
  behave -->|yes, host CLI| evaluator
  behave -->|no| ci
  evaluator -->|MLflow REST 127.0.0.1:5000| mlflow
  mlflow -->|run metrics| gates
  gates -->|file write| evidence
  gates -->|fail, fix and retry| branch
  evidence -->|git commit| mr
  ci -->|merge request| review
  ci -->|fail| branch
  review -->|git merge| mainNode
  mainNode -->|git file| manifest
  manifest -->|GitLab manual job| owner
  owner -->|git tag| tag
  tag -->|docker compose| deploy
  deploy -->|Prometheus scrape| monitor
  monitor -->|Grafana alert| alert
  alert -->|yes, docker compose| rollback
  alert -->|no| monitor
  rollback -->|docker compose up previous tag| deploy
```

# H. Security, reliability, and observability

## Part 1 — Reliability and security

### 1. Workload and bottleneck

The bottleneck is one model instance. Section F states the capacity. `worker` concurrency is 1. The queue holds at most 10 waiting jobs. The worst wait is 103.2 s.

### 2. Timeouts and retries

Section C defines each contract. This table is the one list.

| Item | Setting |
|---|---|
| nginx | 30 s. |
| Gunicorn | 30 s. |
| `postgres` `statement_timeout` | 10 s. |
| `ollama` client | 180 s. |
| Celery | Soft 180 s. Hard 200 s. |
| Polling | The page stops after 200 s. |
| Prometheus scrape | 10 s. |
| MLflow client | 30 s. |
| `ollama` connection error | Retry once, after 5 s. The retry writes one log line and increments `ollama_retry_total`. |
| Timeout or invalid output | No retry. |

### 3. Consistency

Section E defines the four boundaries.

- Create job: one transaction in `web`. The Celery task is sent after commit.
- Save result: one transaction in `worker`. A newer edit is not overwritten.
- Approve: one transaction in `web`. It writes the approval, the state, and the audit row.
- Export: the PDF file is written, then one transaction in `web` writes the export row and the audit row.

### 4. Backup and recovery

`backup` runs nightly. It takes a `pg_dump -Fc` and copies files with restic into `backup_repo`. Section F lists what that run copies.

RPO (recovery point objective): at most 24 hours (Estimated). RTO (recovery time objective): 1 hour (Estimated). The one restore test measures it.

Restore: stop `web` and `worker` → restic restore files to `pdf_exports` and `mlflow_artifacts` → `pg_restore` into database `app` and database `mlflow` → start `web` and `worker` → run the smoke check (HTTPS `GET /health`).

### 5. Authentication

Login uses a Django session. The session is sent over HTTPS only.

| Rule | Setting |
|---|---|
| Session cookie | `Secure`, `HttpOnly`, `SameSite=Lax`. |
| CSRF | Required on every write. |
| Idle time | The session expires after 30 minutes idle. |
| Passwords | Django password validators. |
| Login rate limit | nginx `limit_req`. 5 attempts per minute per IP on the login page. |

### 6. Authorization

| Check | Rule |
|---|---|
| Every request | Role, section, and case. The check is object-level. Section A states this rule. |
| Approval | A supervisor approves only in their own section. |
| Self-approval | Blocked in `web`, and blocked by the database trigger. Section E states the trigger. |

### 7. Trust boundaries

| Boundary | What crosses it | Protection |
|---|---|---|
| Browser → `proxy` | Pages and API calls. | HTTPS. Port 80 redirects to 443. |
| `proxy` → `backend` | Requests to `web`. | `backend` is internal. Section F states which services are published. |
| `worker` → `ollama` on the host | Generate calls, over `host_access`. | `ollama` cannot read `postgres` and cannot set approval. |
| `evaluator` and `backup` on the host | Evaluation runs, and the nightly copy. | They are not in the casework path. `backup_repo` is encrypted. |
| GitLab.com | Code and images only. | No case data. `.env` is never committed. |

### 8. Untrusted AI output

The model output is treated as untrusted.

| Control | Rule |
|---|---|
| Checks | The nine validators V1–V9 (Section D). |
| Screen | Django templates auto-escape the draft. |
| PDF | Built from plain text only. No HTML from the model. |
| Names | The model sees placeholders. Section D states the replacement and the restore. |

### 9. Secrets

`.env` has permission `600` on the prototype. The production target uses Docker secrets. The file is never committed. CI runs gitleaks. Sections F and G state these rules.

### 10. Input validation

`web` validates every form field. It rejects `examiner_notes` over 14,413 characters. A generation job accepts IDs only from the browser. Section C states that request. The model output is validated separately. Section D states those checks.

## Part 2 — Metrics and alerts

| Metric | Collected where | Threshold | Action |
|---|---|---|---|
| HTTP 5xx rate | `web` `/metrics` | Over 2% for 5 minutes. | Alert the administrator. Check the logs. |
| Application P95 latency | `web` `/metrics` | Over 3 s for 10 minutes. | Investigate `web` and `postgres`. |
| Queue length | `web`, count of queued jobs. | 8 or more. | Warning. At 10, new jobs get `queue_full`. |
| `ollama_up` | `worker` `/metrics` on 9808. `worker` also writes `ollama_status` (`up` or `down`) to `redis` every 30 s, with a 60 s expiry. | 0 for 1 minute. | Alert. `web` reads the key. A missing key counts as down and shows the manual-drafting banner. The key is a status flag, not case data. |
| `ollama_retry_total` | `worker` `/metrics` on 9808. | No alert threshold. | Read it with the job failure rate. The matching log line names the job. |
| Generation P90 | `worker` `/metrics` | Over 120 s. | Review the model and the load. Consider rollback. |
| Job failure rate | `worker` `/metrics` | Over 10% in 1 hour. | Review the error codes. Suspend AI drafting if `invented_fact` or `critical_content_missing` rise. |
| `invented_fact` rate | `worker` `/metrics` | Any increase from one week to the next. | An expert reviews samples. |
| Input length (`prompt_eval_count` P95) | `worker` `/metrics` | Over 3,500 tokens. | Review the 14,413-character limit. |
| Expert edit rate | `drafting_session` rows. | Weekly review. | Compare with the baseline. Check the prompt or the model. |
| Worker down | Celery health check. | Unhealthy. | Grafana alert to the administrator, who restarts the service. Docker restart policy `unless-stopped` restarts a service only if it exits. Docker does not restart unhealthy containers by itself. |
| Disk use of volumes | Prototype: checked daily by the administrator (`docker system df`). Production target: node-exporter with alert rules. | Over 80%. | Clean up or extend storage. |
| Backup age | Prototype: checked daily by the administrator (the `backup` log). Production target: node-exporter with alert rules. | Older than 26 hours. | Alert. Run `backup` manually. |

These thresholds are initial values. They are Estimated. They are reviewed after the test period.

Alerts are Grafana alert rules. On the prototype they show on the Grafana dashboard for the administrator. Disk use and backup age are the exception on the prototype. The administrator checks those two daily.

# I. Architecture validation

Both experiments have been run on this Mac. Details are in experiments/README.md. Measured numbers come from those runs. The 120 s P90 figure and the production GPU figures are targets or estimates. They are not measurements from these tests.

The summary table is the result of both runs. The sections below it are the evidence.

## Summary of both experiments

| Experiment | Question | Result | Design impact |
|---|---|---|---|
| 01 | Can both candidate models run on this Mac with the locked settings, and how much memory and time do they use? | Both ran at 100% GPU. The longest wall-clock time was 10.32 s. Mistral's warm drafts added a microscope. | The character limit is 14413. `keep_alive` is 30 minutes. Validators must flag invented terms. No champion is chosen from this run. |
| 02 | Does a generation job pass end to end, and do the failure paths behave as designed? | `worker` reached native Ollama. The completed row took 3.922239 s. The idempotent POST took 0.011580 s. Timeout and unavailable stored the right codes and kept the findings. `web` (internal network only) could not resolve the host, and its published port was not exposed. | `host_access` is required. The `OLLAMA_HOST` fallback was not needed. A retry must write a log line and increment `ollama_retry_total`. Validators and fixed conclusion phrases stay required. |

## Experiment 01 — `01_ollama_smoke_test`

### Experiment 01 — Question

Can both candidate models run on this Mac, with native Ollama on the Metal GPU, using the locked settings? How much memory and time do they use?

### Experiment 01 — Setup

- Hardware: MacBook Pro, Apple M4 Max, 32 GPU cores, Metal 3, 36 GB unified memory. `system_profiler` reports Metal 3. It does not report a separate GPU driver version.
- Ollama: 0.40.6, native on macOS. `web` and `worker` were not used.
- Models: `mistral:7b-instruct-v0.3-q4_K_M` (ID `6577803aa9a0`, file size 4.4 GB, Q4_K_M) and `qwen3:8b` (ID `500a1f067a9f`, file size 5.2 GB, Q4_K_M). Qwen requests set `think: false`.
- Settings: `num_ctx` 8192, `num_predict` 1024, `temperature` 0.2, timeout 180 s, `keep_alive` 30 minutes. Seeds 1, 2, and 3 on the warm short drafts.
- Case: one fictional smoke-test case with lifts FP-SMK-01 and FP-SMK-02. This is not one of the 12 evaluation cases.

### Experiment 01 — Commands

```
ollama pull mistral:7b-instruct-v0.3-q4_K_M
ollama pull qwen3:8b
ollama --version
ollama list
ollama show mistral:7b-instruct-v0.3-q4_K_M
ollama show qwen3:8b
system_profiler SPDisplaysDataType SPHardwareDataType
uv run --python 3.12 --with requests experiments/01_ollama_smoke_test/run.py
```

The script called `POST http://localhost:11434/api/generate` with `stream: false`. It ran `ollama stop` before each cold start and `ollama ps` after each recorded request.

### Experiment 01 — Measured results

`ollama ps` reported `100% GPU` and context 8192 on every request. Total seconds are the API `total_duration` field divided by 1e9. Load seconds are `load_duration` divided by 1e9. The raw nanoseconds are in experiments/01_ollama_smoke_test/results/summary.csv.

| Model | Run | Seed | Wall s | Total s | Load s | Prompt tokens | Output tokens | Tokens/s | Loaded size |
|---|---|---|---|---|---|---|---|---|---|
| mistral:7b-instruct-v0.3-q4_K_M | cold | 1 | 5.115 | 5.106 | 2.533465 | 223 | 160 | 74.0290 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 1 | 2.206 | 2.202 | 0.000622 | 223 | 160 | 73.2651 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 2 | 2.202 | 2.199 | 0.000549 | 223 | 160 | 73.3667 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | warm | 3 | 2.118 | 2.114 | 0.000593 | 223 | 152 | 72.5365 | 5.6 GB |
| mistral:7b-instruct-v0.3-q4_K_M | long | 1 | 8.054 | 8.043 | 0.000833 | 3913 | 136 | 65.4921 | 5.6 GB |
| qwen3:8b | cold | 1 | 3.553 | 3.550 | 1.276820 | 202 | 122 | 63.5054 | 5.8 GB |
| qwen3:8b | warm | 1 | 1.943 | 1.940 | 0.000515 | 202 | 122 | 63.5144 | 5.8 GB |
| qwen3:8b | warm | 2 | 1.936 | 1.933 | 0.000517 | 202 | 122 | 63.8141 | 5.8 GB |
| qwen3:8b | warm | 3 | 1.940 | 1.937 | 0.000543 | 202 | 122 | 63.6441 | 5.8 GB |
| qwen3:8b | long | 1 | 10.32 | 10.316 | 0.000449 | 3488 | 263 | 57.0617 | 5.8 GB |

The findings text alone measured 3801 tokens on Mistral and 3391 tokens on Qwen. That text is 15218 characters. The full long prompts measured 3913 tokens (Mistral) and 3488 tokens (Qwen).

### Experiment 01 — Observations

These points are not columns in the table above.

- Mistral's three warm drafts each added a microscope that was not in the input. That is an invented fact. The limitation stayed. The conclusion was not strengthened.
- Qwen's three warm drafts were the same text for seeds 1, 2, and 3 at temperature 0.2.

### Experiment 01 — Limitations

This run used one fictional smoke-test case. It did not apply concurrent load. It was measured on the Mac. The production GPU was not measured, so production GPU figures stay Estimated. This was not a quality evaluation. No champion is chosen from it.

### Experiment 01 — Design implications

- Feasibility is confirmed on the prototype. Both models fit in memory. Both finished inside the latency target and the timeout.
- Output validation must flag terms in the draft that are not in the source findings. The prompt must say that only listed equipment and methods may be mentioned.
- Temperature 0.2 made Qwen's repeated drafts identical and Mistral's drafts close. The evaluation should use many distinct cases. Repeating one case is a weak test.
- Token counts differ by model. The input limit is a character limit taken from the Mistral count, which was the higher count. `prompt_eval_count` is recorded for every request.

Character-limit calculation, using the Mistral findings probe:

- Measured characters in the findings text: 15218.
- Measured Mistral `prompt_eval_count` for that text: 3801.
- Characters per token: 15218 / 3801 = 4.003683.
- Safety margin: 4000 × 0.9 = 3600 Mistral tokens.
- Character limit: 3600 × 15218 / 3801 = 14413.26, rounded down to 14413.

14413 characters is 3599.93 Mistral tokens. 14414 characters would pass 3600. `examiner_notes` over 14413 characters are rejected. They are not cut.

- Set Ollama `keep_alive` to 30 minutes. Warm-run load time stayed under 0.001 s. Cold-start load was 2.533 s and 1.277 s.

## Experiment 02 — `02_end_to_end_job`

### Experiment 02 — Question

Does a generation job pass end to end (`web` → `postgres` → `redis` → `worker` → native `ollama` via `host.docker.internal` on `host_access` → `postgres`), and do the failure paths behave as designed?

### Experiment 02 — Setup

The skeleton is experiments/02_end_to_end_job/. It is not the full application.

- Services: `postgres`, `redis`, `web`, `worker`, and the one-off `migrate`. `ollama` stayed native on the Mac. `proxy`, `mlflow`, `prometheus`, and `grafana` were not in this run.
- Networks: `backend` is internal and holds every Compose service. `host_access` is a normal bridge and holds `worker` only.
- Pins from this run: Python 3.12.14, Django 5.2.18, Django REST Framework 3.18.3, Celery 5.6.3, redis client 8.1.0, psycopg 3.3.6, Gunicorn 26.2.0, image `postgres:17.11`, image `redis:7.4.11`, Ollama 0.40.6.
- Input: `finding.txt`, case FP-EXP02-001, lift FP-E2-01. It is fictional. It is not one of the 12 evaluation cases.
- The skeleton has no validators. The calls were sent from inside the `web` container.

### Experiment 02 — Commands

```
docker compose up -d --build
docker compose exec -T web python manage.py create_test_user
```

T1 called `GET http://host.docker.internal:11434/api/version` from `worker`, then from `web`. T2 logged in, posted `finding.txt`, and polled every 2 s. T3 repeated that POST with the same `Idempotency-Key`. T4 recreated `worker` with `OLLAMA_TIMEOUT_S=1`, posted a job, then restored 180. T5 stopped native Ollama, posted a job, then started Ollama again. Raw outputs are in experiments/02_end_to_end_job/results/.

### Experiment 02 — Measured results

Client times include the 2 s polling pause. Row time is `finished_at` minus `created_at`. Those are separate measurements.

| Test | Expected | Observed | Pass/fail | Measured time |
|---|---|---|---|---|
| T1 | `worker` gets a version. `web` cannot. | `worker` HTTP 200, `{"version":"0.40.6"}`. `web` raised `URLError`, errno -3, temporary failure in name resolution. | Pass | Not timed. |
| T2 | POST 202, then completed. The row stores the Ollama timings. | POST HTTP 202. Polls HTTP 200: `processing`, then `completed`. Job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`. Row: model `mistral:7b-instruct-v0.3-q4_K_M`, seed 1, `prompt_eval_count` 94, `eval_count` 95, `total_duration_ms` 3735. | Pass | Client 4.226818 s. Row 3.922239 s. |
| T3 | Same `job_id`, HTTP 200. | Same job `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`, HTTP 200. | Pass | That POST took 0.011580 s. |
| T4 | `failed`, `ollama_timeout`. `findings_text` kept. Timeout then put back to 180. | Status `failed`, `error_code` `ollama_timeout`. The findings text was unchanged. `printenv` after restore was `180`. | Pass | Row 1.021250 s. Client 2.030330 s. |
| T5 | `failed`, `ollama_unavailable`, after one retry. | Status `failed`, `error_code` `ollama_unavailable`. Polls were `processing`, `processing`, then `failed`. | Pass | Row 5.040427 s. Client 6.086109 s. |

### Experiment 02 — Observations

- `127.0.0.1:8000` refused the connection. The container config had the binding, and the published port list was empty.
- `osascript` quit of Ollama returned `User canceled` (-128). The version endpoint still returned HTTP 200. `kill` stopped the processes. `open -a Ollama` brought it back. The third version check returned `{"version":"0.40.6"}`.
- The worker log did not print a retry line. T5's row time is 5.040427 s. The task waits 5 s before the second connection attempt.
- `GET` does not return `prompt_eval_count`, `eval_count`, or `total_duration_ms`. Those values were read from `postgres`.
- The completed draft added wording that is not in the finding, including "forensic investigation" and "No definitive conclusion was reached."

### Experiment 02 — Limitations

One job per test. No concurrency. The skeleton has no `proxy`, no validators, and no full permissions. The calls were sent from inside the `web` container. This was measured on the Mac. The production target was not measured.

### Experiment 02 — Design implications

- Confirmed: an internal-only network blocks both host access (`web` could not resolve `host.docker.internal`) and port publishing (`127.0.0.1:8000` was not published). This supports the Section F design: `proxy` on `frontend`, and `worker`, `mlflow`, and `grafana` on `host_access`.
- Confirmed: `worker` reaches native `ollama` through `host_access`. No `OLLAMA_HOST=0.0.0.0` fallback is needed.
- Confirmed: the timeout and unavailable paths store the right codes and keep the findings. The row times are in the table above.
- Gap found: the retry left no log line. Add a log line and a Prometheus counter `ollama_retry_total`. Sections C and H state that counter.
- Second evidence of invented wording ("forensic investigation", "No definitive conclusion was reached") in a skeleton without validators. This confirms the Section D validators and the rule that conclusion sentences come only from the template's fixed phrases.
- Operating note: stop native Ollama with `pkill ollama`. `osascript` quit did not stop it.

# Appendix A — Summary of locked decisions

| Area | Decision | Section |
|---|---|---|
| Deployment profiles | Prototype: MacBook Pro M4 Max, native Ollama, other services in Docker Compose. Production target: Ubuntu 24.04 with one NVIDIA GPU. That target is described and not built. | Section F |
| Backend | Django 5.2.18, Django REST Framework 3.18.3, and Gunicorn 26.2.0. Screens are Django templates. | Sections A and B |
| Database | PostgreSQL 17.11. Database `app` holds case rows. Database `mlflow` holds tracking rows. | Section E |
| Queue | Celery 5.6.3 and Redis 7.4.11 with AOF. Job status is in `postgres`. The limit is 10. An advisory lock counts waiting jobs. The task is sent after commit. | Sections C and E |
| LLM runtime and models | Ollama 0.40.6, native on the prototype. Default model `mistral:7b-instruct-v0.3-q4_K_M`. Candidate `qwen3:8b`. The champion is deferred. | Section D |
| Model limits | `num_ctx` 8192. `num_predict` 1024. Temperature 0.2. Timeout 180 s. `keep_alive` 30 minutes. Seeds 1, 2, and 3. | Section D |
| Input limit | Reject `examiner_notes` over 14,413 characters. | Sections A and D |
| Conclusion model | Suitability is in Results. A latent of value has one conclusion: source identification, source exclusion, or inconclusive. The examiner selects it. | Sections D and E, Appendix B |
| AI drafting | Narrative wording only, behind `AI_DRAFTING_ENABLED`. If the flag is off, the worker saves a template-only draft and does not call the model. The baseline comparison decides whether the flag stays on. | ADR-11 and Section D |
| Networks and ports | Networks `frontend`, internal `backend`, and `host_access`. HTTPS on 443 and 80. `mlflow` on 127.0.0.1:5000. `grafana` on 127.0.0.1:3000. | Section F |
| Authentication | Django session cookie and CSRF. Header `Idempotency-Key`, kept 24 hours. | Sections C and H |
| CI and Git | GitLab.com CI uses simulated AI responses. Real-model evaluation runs on the Mac. GitHub flow uses GitLab merge requests. | Section G |
| Monitoring | Prometheus and Grafana. `worker` writes `ollama_status` and `ollama_retry_total`. | Section H |
| Backup | Nightly `pg_dump -Fc` and restic 0.19.1 into `backup_repo`, outside Docker. The restore test has not been run. | Sections F and H |
| Encryption | FileVault on the prototype. LUKS on the production target. TLS in transit. | Section H |
| Pinned versions | `nginx:1.30.5-alpine`. `ghcr.io/mlflow/mlflow:v3.16.1-full`. `prom/prometheus:v3.15.0`. `grafana/grafana-oss:13.0.2`. django-prometheus 2.5.0. prometheus_client 0.26.0. WeasyPrint 70.0. restic 0.19.1. requests 2.34.2. mlflow client 3.16.1. | Sections B and F |

# Appendix B — Fingerprint template reference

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
