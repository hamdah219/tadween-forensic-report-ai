# C. Interfaces and communication

This section follows `docs/architecture/decisions_locked.md`, Section A, and Section B. Names match the component list. The API prefix is `/api/v1`.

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
| Other errors | `400` `validation_error` with a field list. `401` `not_authenticated`. `403` `forbidden`. `404` `not_found`. `409` `revision_not_latest`. `413` `input_too_large` when the stored findings are over 14,413 characters. `503` `queue_full` with `Retry-After: 30` when `postgres` already has 10 waiting jobs. `503` `queue_unavailable` when `redis` is down. |
| Timeout | nginx `proxy_read_timeout` 30 s. Gunicorn timeout 30 s. `postgres` `statement_timeout` 10 s. |
| Retry | The browser does not retry a 202. It may retry a 503 `queue_full` after 30 s, with the same `Idempotency-Key`. |
| Idempotency | The key plus the user returns one job. |
| Versioning | Prefix `/api/v1`. A breaking change uses `/api/v2`. |
| Consistency | `web` inserts the job and counts waiting jobs in one `postgres` transaction, holding a PostgreSQL advisory lock so the 10-job limit cannot be exceeded by simultaneous requests. The Celery task is sent only after the transaction commits (`transaction.on_commit`). If sending to `redis` fails, the job is marked failed with code `queue_unavailable` and the response is `503` `queue_unavailable`. |

`web` loads the findings from `postgres` by `input_revision_id`. That is where the character count is checked.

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
