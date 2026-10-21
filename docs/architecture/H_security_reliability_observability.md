# H. Security, reliability, and observability

This section follows `docs/architecture/decisions_locked.md` and Sections A–G.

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

The recovery point is at most 24 hours. That figure is Estimated. The recovery time target is 1 hour. That figure is Estimated. The one restore test measures it.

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
| Checks | JSON schema, then the six validators in Section D. |
| Screen | Django templates auto-escape the draft. |
| PDF | Built from plain text only. No HTML from the model. |
| Names | The model sees placeholders. Section D states the replacement and the restore. |

### 9. Secrets

`.env` has permission `600` on the prototype. The production target uses Docker secrets. The file is never committed. CI runs gitleaks. Sections F and G state these rules.

### 10. Input validation

`web` validates every form field. It enforces the 14,413-character limit. A generation job accepts IDs only from the browser. Section C states that request. The model output is validated separately. Section D states those checks.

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
