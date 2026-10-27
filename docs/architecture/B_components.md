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
| output_validator | Check the output schema, critical content, and invented facts. |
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

Section A, `decisions_locked.md`, and this section do not use different numbers for the same fact.

The names below are locked in `decisions_locked.md` and match this section:

- Components `evaluator` and `backup`.
- Databases `app` and `mlflow`.
- Volumes `postgres_data`, `pdf_exports`, `mlflow_artifacts`, `redis_data`, `prometheus_data`, and `grafana_data`.
- Networks `frontend`, internal `backend`, and `host_access`.
- `backup_repo` outside Docker.
- Ports: nginx 443 and 80, `web` 8000, `postgres` 5432, `redis` 6379, `mlflow` 127.0.0.1:5000, `prometheus` 9090, `grafana` 127.0.0.1:3000, worker metrics 9808, `ollama` 11434.
- django-prometheus 2.5.0 and prometheus_client 0.26.0.
- The Django app is `report_templates`, so it does not clash with Django's templates folder.

GitLab.com is the prototype remote. The production remote is an internal GitLab server. The other production differences are in the component table and in Section F.
