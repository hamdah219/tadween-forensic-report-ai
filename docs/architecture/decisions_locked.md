# Locked decisions

These decisions are locked. Architecture sections must follow this file. Do not change an item without asking.

Prototype hardware below was checked on this Mac. Production GPU figures stay **Estimated**.

## Deployment profiles

| Profile | What runs | Reason |
|---|---|---|
| Prototype (built and measured) | MacBook Pro, Apple M4 Max (32-core GPU, Metal 3), 36 GB unified memory, macOS 15.4.1. `ollama` runs natively on macOS and uses the Metal GPU. `web`, `worker`, `postgres`, `redis`, `proxy`, `mlflow`, `prometheus`, and `grafana` run in Docker Compose. `worker` calls Ollama at `http://host.docker.internal:11434`. The Docker Desktop VM gets about 8 GB memory. | This is the machine the prototype is built and measured on. |
| Production target (described, not built) | Ubuntu 24.04 server with an NVIDIA GPU. `ollama` runs in a container with GPU access. The other Compose services stay the same. | The police deployment stays a Linux server. It is specified now and built later. |

**ADR candidate.** On the prototype, `ollama` stays native. Docker on macOS cannot access the Apple GPU, so a containerized Ollama would be CPU-only.

**Hardware status.** Chip, 32 GPU cores, 36 GB memory, and macOS 15.4.1 are confirmed on this Mac. The system report shows Metal supported. Docker Desktop VM memory is locked at about 8 GB and was not re-measured here. Production GPU memory stays **Estimated**.

**Prototype metrics.** Use Ollama response fields only: `total_duration`, `load_duration`, `eval_count`, and `eval_duration`, exported by `worker` to Prometheus, plus `ollama ps` for model memory. Do not use `nvidia-smi`, CUDA, or DCGM on the prototype.

**Experiment 02.** The test must show that the `worker` container reaches native Ollama at `host.docker.internal`. Fallback if that fails: `OLLAMA_HOST=0.0.0.0` with the macOS firewall restricting access.

## Decisions

| Decision | Locked value | Reason |
|---|---|---|
| Python | 3.12.14 (`cpython-3.12.14-macos-aarch64-none`, installed by uv). | Project runtime. The Mac system Python is 3.9.6 and is not used. |
| Docker | 29.8.2, build 7fc2dff | Docker Desktop installed on the prototype. |
| Docker Compose | v5.6.0 | Compose installed with Docker Desktop. |
| Ollama | 0.40.6 | Native macOS Ollama on the prototype. |
| Django | 5.2 LTS. Exact patch **To be pinned at setup**. | Long-term support release for `web`. |
| Django REST Framework | Exact version **To be pinned at setup**. | The API stays on Django REST Framework. |
| PostgreSQL | 17. Image tag **To be pinned at setup**. | Current major version for `postgres`. |
| Redis | 7. Image tag **To be pinned at setup**. | Current major version for `redis`. |
| Other packages and images | Exact versions in `pyproject.toml`, `uv.lock`, and `docker-compose.yml`. Anything not installed yet is **To be pinned at setup**. | Pins must match what is actually installed. uv 0.12.7 is installed on this Mac. The lock file does not exist yet. |
| Proxy | nginx | `proxy` terminates TLS and redirects port 80 to 443. |
| TLS | Self-signed certificate in development. Internal police CA certificate in production. | Development needs HTTPS without the police CA. Production uses the police CA. |
| App server | Gunicorn | `web` is served by Gunicorn behind nginx. |
| UI | Django templates, plus a small script that polls job status. | The screen stays in Django. No separate frontend. |
| Files | Docker named volumes `postgres_data`, `pdf_exports`, and `mlflow_artifacts`. | PDFs, database files, and MLflow artifacts stay on the workstation. No object store. |
| Models | `mistral:7b-instruct-v0.3-q4_K_M` (ID `6577803aa9a0`, list size 4.4 GB, Q4_K_M) and `qwen3:8b` (ID `500a1f067a9f`, list size 5.2 GB, Q4_K_M). | Both stay in the 7–8B range so they also fit the production target GPU. Tags, IDs, and sizes are from `ollama list` and `ollama show` on this Mac. |
| Champion | Deferred until the MLflow comparison. Mistral-7B-Instruct-v0.3 is the default until then. | The build has one model to call. The comparison still chooses the champion. |
| Context | `num_ctx` 8192 tokens. Confirmed by Experiment 01. | Longest measured prompt was 3913 tokens. Headroom was 4279 tokens. |
| Input limit | Reject findings over 14413 characters. Record `prompt_eval_count` on every request. | 14413 characters stays under 3600 Mistral tokens, which is 4000 tokens with a 10% margin. The same text was 3801 Mistral tokens and 3391 Qwen tokens. Characters per token varies with content (numbers and IDs use more tokens). `prompt_eval_count` is monitored; if real inputs approach 4000 tokens, the limit is reviewed. |
| Output limit | `num_predict` 1024. Confirmed by Experiment 01. | Longest measured draft was 263 tokens. Headroom was 761 tokens. |
| Temperature | 0.2. Runs correctly in Experiment 01 (Qwen drafts identical across seeds 1–3). Effect on draft quality is tested in the MLflow comparison. | The smoke test checked that the setting runs. Draft quality is scored in the MLflow comparison. |
| Timeout | 180 s. Confirmed by Experiment 01. | Longest measured wall-clock time was 10.32 s. Headroom to the timeout was 169.68 s. Headroom to the 120 s P90 target was 109.68 s. |
| keep_alive | 30 minutes. | Warm-run load time stayed under 0.001 s while the model was loaded. Cold-start load was 2.533 s for Mistral and 1.277 s for Qwen. |
| Seeds | Evaluation runs each case 3 times with seeds 1, 2, and 3. Each production job records its seed. All seeds go to MLflow. | Three seeds measure consistency. The stored seed makes a run traceable. |
| Celery results | No Celery result backend. Job status is the `generation_job` table in PostgreSQL. | Status has one store. |
| Worker concurrency | 1. | One model instance on one GPU. |
| Queue limit | 10 waiting jobs. Above that, return "queue full, retry later". | The queue stays bounded. |
| API auth | Django session cookie and CSRF. | The browser UI and the API share one login. |
| Idempotency | Header `Idempotency-Key` (UUID), stored 24 hours, unique per user. | The same key returns the same job. |
| Case status | `open`, `report_submitted`, `approved`, or `closed`. | `case.status` uses these four values. |
| Public ports | nginx publishes 443 and 80. Port 80 redirects to 443. | Users enter on HTTPS only. |
| Admin ports | `mlflow` binds to 127.0.0.1:5000. `grafana` binds to 127.0.0.1:3000. | Admin UIs stay on the workstation. |
| Other ports | `web` 8000, `postgres` 5432, `redis` 6379, `prometheus` 9090, worker metrics 9808. Internal to the Compose network. | `postgres`, `redis`, `web`, `worker`, and `prometheus` are not published on the host. |
| Prototype metrics | Worker exports Ollama timing fields to Prometheus. Model memory comes from `ollama ps`. | Those fields exist on the native macOS Ollama. |
| Prometheus scrape timeout | 10 s. | A slow `/metrics` response must not hold the scrape. |
| Production metrics | NVIDIA DCGM exporter and node-exporter. | Those exporters match the Ubuntu NVIDIA host. They are not part of the prototype. |
| Databases | Database `app` for application rows. Database `mlflow` with its own user for tracking. Both on the same `postgres` service. | One PostgreSQL service. Tracking credentials stay separate from case data. |
| Git remote | Prototype: GitLab.com private project, fictional data only. Production target: internal GitLab server. | The prototype remote is a private GitLab.com project. The production target uses the internal GitLab server. |
| Branching | GitHub flow, using GitLab merge requests. One branch per feature, then a merge request with review and green CI. | Each feature is reviewed and passes CI before it merges. |
| CI | Prototype: GitLab CI on GitLab.com runs Ruff, pytest, and pytest-cov with simulated AI responses. Real-model evaluation runs locally on the Mac and is logged to MLflow. Production target: internal GitLab server and runner. | A cloud runner cannot reach Ollama on the Mac. |
| Lock file | `pyproject.toml` and `uv.lock`. | uv locks the exact Python packages. |
| Retention | Prototype stores fictional data only. Production retention is set by records policy. Temporary files are deleted after export. | The prototype has no operational records schedule. |
| Encryption | FileVault on the prototype. LUKS on the production target. TLS in transit. | Disk encryption matches each operating system. TLS covers the network. |
| Backup | Host script `backup`, run by launchd on the prototype. Nightly `pg_dump` and restic into `backup_repo`. One restore test on the prototype. | Failure leaves live data unchanged. The failure is visible in the backup log. |
| backup_repo | Encrypted restic repository outside Docker. | Prototype: a folder on the Mac, for example an external drive. Production: a separate backup disk or server. |
| evaluator | Python CLI on the Mac host, run with uv. | MLflow comparisons. Not in the casework path. |
| MLflow client timeout | 30 s. | The evaluator stops waiting if `mlflow` does not answer. |
| Libraries | django-prometheus and prometheus_client. Versions **To be pinned at setup**. | `web` metrics and `worker` metrics. |

## Traceability

The proposal assumed one workstation with a GPU of about 12 GB. That production GPU figure stays **Estimated**. The prototype now runs on this MacBook. The production target is still the Ubuntu server with one NVIDIA GPU.
