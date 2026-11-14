# Locked decisions

Architecture sections follow this file.

Prototype hardware below was checked on this Mac. Production GPU figures stay **Estimated**.

## Deployment profiles

| Profile | What runs | Reason |
|---|---|---|
| Prototype (built and measured) | MacBook Pro, Apple M4 Max (32-core GPU, Metal 3), 36 GB unified memory, macOS 15.4.1. `ollama` runs natively on macOS and uses the Metal GPU. `web`, `worker`, `postgres`, `redis`, `proxy`, `mlflow`, `prometheus`, and `grafana` run in Docker Compose. `worker` calls Ollama at `http://host.docker.internal:11434`. The Docker Desktop VM gets about 8 GB memory. | This is the machine the prototype is built and measured on. |
| Production target (described, not built) | Ubuntu 24.04 server with an NVIDIA GPU. `ollama` runs in a container with GPU access. The other Compose services stay the same. | The police deployment stays a Linux server. It is specified now and built later. |

**ADR candidate.** On the prototype, `ollama` stays native. Docker on macOS cannot access the Apple GPU, so a containerized Ollama would be CPU-only.

**Hardware status.** Chip, 32 GPU cores, 36 GB memory, and macOS 15.4.1 are confirmed on this Mac. The system report shows Metal supported. Docker Desktop VM memory is locked at about 8 GB and was not re-measured here. Production GPU memory stays **Estimated**.

**Prototype metrics.** Use Ollama response fields only: `total_duration`, `load_duration`, `eval_count`, and `eval_duration`, exported by `worker` to Prometheus, plus `ollama ps` for model memory. Do not use `nvidia-smi`, CUDA, or DCGM on the prototype.

**Experiment 02.** Measured on this Mac. `worker` reached native Ollama at `host.docker.internal` through `host_access`. `web` on internal `backend` only could not resolve the host, and its published port was not exposed. The `OLLAMA_HOST=0.0.0.0` fallback is not used.

## Decisions

| Decision | Locked value | Reason |
|---|---|---|
| Python | 3.12.14 (`cpython-3.12.14-macos-aarch64-none`, installed by uv). | Project runtime. The Mac system Python is 3.9.6 and is not used. |
| Docker | 29.8.2, build 7fc2dff | Docker Desktop installed on the prototype. |
| Docker Compose | v5.6.0 | Compose installed with Docker Desktop. |
| Ollama | 0.40.6 | Native macOS Ollama on the prototype. |
| Django | 5.2.18. | Long-term support release for `web`. Pinned by Experiment 02. |
| Django REST Framework | 3.18.3. | The API stays on Django REST Framework. Pinned by Experiment 02. |
| PostgreSQL | 17.11. Image tag `postgres:17.11`. | Current major version for `postgres`. The tag matches the `postgres:17` image pulled on this Mac. |
| Redis | 7.4.11. Image tag `redis:7.4.11`. | Current major version for `redis`. The tag matches the `redis:7` image pulled on this Mac. |
| Celery | 5.6.3. | Pinned by Experiment 02. |
| redis client | 8.1.0. | The Python client. Pinned by Experiment 02. It is not the Redis server image. |
| psycopg | 3.3.6. | Pinned by Experiment 02. |
| Other packages and images | Experiment 02 also installed requests 2.34.2, django-prometheus 2.5.0, prometheus-client 0.26.0, and WeasyPrint 70.0. The Python image is `python:3.12.14-slim-bookworm`. The lock is `experiments/02_end_to_end_job/uv.lock`. | Pins match what was installed for the experiment. uv 0.12.7 is installed on this Mac. The full application lock at the repository root does not exist yet. |
| Proxy | nginx. Image `nginx:1.30.5-alpine`. Digest `sha256:0985e772fb9f729e6fa0980da05fca5d9c468e870eed43071545afa9d2e27d94`. | `proxy` terminates TLS and redirects port 80 to 443. Stable Alpine tag, pulled on this Mac. |
| TLS | Self-signed certificate in development. Internal police CA certificate in production. | Development needs HTTPS without the police CA. Production uses the police CA. |
| App server | Gunicorn 26.2.0 | `web` is served by Gunicorn behind nginx. Pinned by Experiment 02. |
| UI | Django templates, plus a small script that polls job status. | The screen stays in Django. No separate frontend. |
| Files | Docker named volumes `postgres_data`, `pdf_exports`, `mlflow_artifacts`, `redis_data`, `prometheus_data`, and `grafana_data`. | PDFs, database files, and MLflow artifacts stay on the workstation. No object store. `redis_data` and `prometheus_data` are not in the nightly backup. Grafana dashboards are in Git. |
| Models | `mistral:7b-instruct-v0.3-q4_K_M` (ID `6577803aa9a0`, list size 4.4 GB, Q4_K_M) and `qwen3:8b` (ID `500a1f067a9f`, list size 5.2 GB, Q4_K_M). | Both stay in the 7–8B range so they also fit the production target GPU. Tags, IDs, and sizes are from `ollama list` and `ollama show` on this Mac. |
| Previous model | The previous model stays in `ollama`. No `ollama rm` until the next release has been stable for one week. That week is **Estimated**. | Rollback can still call the previous model. |
| Templates | Authored in Git at `templates/<report_type>/vN.json`, including conclusion phrase lists. The management command `load_templates` loads them into `template_version` during release. Those rows are read-only copies. The app has no screen to edit them. | The Git file is the source. The database holds a copy for the running app. |
| Conclusions | Results record suitability per latent: "of value" or "of no value for comparison". A latent of value has one conclusion: source identification, source exclusion, or inconclusive. Inconclusive requires a reason. A latent of no value has no conclusion. Prohibited phrases are those in Part C of `docs/reference/fingerprint_template_v1.md`. The examiner selects the category. The model does not. | The fingerprint template is the wording source. |
| Champion | `mistral:7b-instruct-v0.3-q4_K_M` (provisional — results not yet meaningful (0% pass for both models); dataset `dataset-v1.1`). | highest case-level pass rate (0% on 4 development cases); fewer invented_fact failures (0 vs 0); lower generation-time P90 (5.776s vs 6.227s). Held-out cases not yet run. See `evaluator/out/diagnosis_dev.md`. |
| Context | `num_ctx` 8192 tokens. Confirmed by Experiment 01. | Longest measured prompt was 3913 tokens. Headroom was 4279 tokens. |
| Input limit | Reject `examiner_notes` over 14413 characters. Record `prompt_eval_count` on every request. | 14413 characters stays under 3600 Mistral tokens, which is 4000 tokens with a 10% margin. The same text was 3801 Mistral tokens and 3391 Qwen tokens. Characters per token varies with content (numbers and IDs use more tokens). `prompt_eval_count` is monitored; if real inputs approach 4000 tokens, the limit is reviewed. |
| Output limit | `num_predict` 1024. Confirmed by Experiment 01. | Longest measured draft was 263 tokens. Headroom was 761 tokens. |
| Temperature | 0.2. Runs correctly in Experiment 01 (Qwen drafts identical across seeds 1–3). Effect on draft quality is tested in the MLflow comparison. | The smoke test checked that the setting runs. Draft quality is scored in the MLflow comparison. |
| Timeout | 180 s. Confirmed by Experiment 01. | Longest measured wall-clock time was 10.32 s. Headroom to the timeout was 169.68 s. Headroom to the 120 s P90 target was 109.68 s. |
| keep_alive | 30 minutes. | Warm-run load time stayed under 0.001 s while the model was loaded. Cold-start load was 2.533 s for Mistral and 1.277 s for Qwen. |
| Seeds | Evaluation runs each case 3 times with seeds 1, 2, and 3. Each production job records its seed. All seeds go to MLflow. | Three seeds measure consistency. The stored seed makes a run traceable. |
| Celery results | No Celery result backend. Job status is the `generation_job` table in PostgreSQL. | Status has one store. |
| Worker concurrency | 1. Celery prefork pool with concurrency 1 (not solo), so the main process still answers celery inspect ping while a job runs. | One model instance on one GPU. |
| Queue limit | 10 waiting jobs. Above that, return "queue full, retry later". | The queue stays bounded. |
| API auth | Django session cookie and CSRF. | The browser UI and the API share one login. |
| Idempotency | Header `Idempotency-Key` (UUID), stored 24 hours, unique per user. | The same key returns the same job. |
| Case status | `open`, `report_submitted`, `approved`, or `closed`. | `case.status` uses these four values. |
| Public ports | nginx publishes 443 and 80. Port 80 redirects to 443. | Users enter on HTTPS only. |
| Admin ports | `mlflow` binds to 127.0.0.1:5000. `grafana` binds to 127.0.0.1:3000. | Admin UIs stay on the workstation. |
| Other ports | `web` 8000, `postgres` 5432, `redis` 6379, `prometheus` 9090, worker metrics 9808. Internal to the Compose network. | `postgres`, `redis`, `web`, `worker`, and `prometheus` are not published on the host. |
| Compose networks | `frontend`. `backend` is internal. `host_access` is a normal bridge, not internal. | An internal network has no route outside Docker, including the Mac host. |
| Network membership | `frontend`: `proxy`. `backend`: `proxy`, `web`, `worker`, `postgres`, `redis`, `mlflow`, `prometheus`, `grafana`. `host_access`: `worker`, `mlflow`, `grafana`. | `postgres` and `redis` stay on `backend` only. `worker` uses `host_access` to reach `ollama`. `mlflow` and `grafana` use it so loopback ports can be published. |
| Proxy config | `./deploy/nginx/nginx.conf` and `./deploy/certs`, mounted read-only. | The nginx config and TLS files stay in the project tree. |
| Redis persistence | `appendonly yes`. Volume `redis_data`. | Queued tasks survive a `redis` restart. |
| Prometheus retention | 30 days. Volume `prometheus_data`. `./deploy/prometheus/prometheus.yml` is read-only. | Time series stay for 30 days. The volume is not in the nightly backup. |
| Grafana config | Dashboards and the data source are provisioned from `./deploy/grafana/`, read-only, in Git. Volume `grafana_data`. | Dashboards are versioned in Git. |
| Prototype metrics | Worker exports Ollama timing fields to Prometheus. Model memory comes from `ollama ps`. | Those fields exist on the native macOS Ollama. |
| Prometheus scrape timeout | 10 s. | A slow `/metrics` response must not hold the scrape. |
| Compose health checks | Interval 10 s, timeout 5 s, retries 5. | Every Compose service uses the same check timing. |
| Compose restart | `restart: unless-stopped` on every long-running Compose service. `migrate` is `restart: no`. | `unless-stopped` restarts a service only if it exits. Docker does not restart an unhealthy container by itself. |
| Ollama status | Every 30 s, `worker` writes key `ollama_status` (`up` or `down`) to `redis` with a 60 s expiry, and sets `ollama_up` to 1 or 0 on port 9808. `web` reads the key. A missing key counts as down and shows the manual-drafting banner. The key is a status flag, not case data. | `web` does not call `ollama`. |
| Production metrics | NVIDIA DCGM exporter and node-exporter. | Those exporters match the Ubuntu NVIDIA host. They are not part of the prototype. |
| Databases | Database `app` for application rows. Database `mlflow` with its own user for tracking. Both on the same `postgres` service. | One PostgreSQL service. Tracking credentials stay separate from case data. |
| Git remote | Prototype: GitLab.com private project, fictional data only. Production target: internal GitLab server. | The prototype remote is a private GitLab.com project. The production target uses the internal GitLab server. |
| Branching | GitHub flow, using GitLab merge requests. One branch per feature, then a merge request with review and green CI. | Each feature is reviewed and passes CI before it merges. |
| CI | Prototype: GitLab CI on GitLab.com runs Ruff, pytest, and pytest-cov with simulated AI responses. Real-model evaluation runs locally on the Mac and is logged to MLflow. Production target: internal GitLab server and runner. | A cloud runner cannot reach Ollama on the Mac. |
| Lock file | `pyproject.toml` and `uv.lock`. | uv locks the exact Python packages. |
| Retention | Prototype stores fictional data only. Production retention is set by records policy. Temporary files are deleted after export. | The prototype has no operational records schedule. |
| Encryption | FileVault on the prototype. LUKS on the production target. TLS in transit. | Disk encryption matches each operating system. TLS covers the network. |
| Backup | Host script `backup`, run by launchd on the prototype. Nightly `pg_dump -Fc` and restic 0.19.1 into `backup_repo`. One restore test on the prototype. It has not been run. | Failure leaves live data unchanged. The failure is visible in the backup log. restic 0.19.1 was installed with Homebrew. |
| backup_repo | Encrypted restic repository outside Docker. | Prototype: a folder on the Mac, for example an external drive. Production: a separate backup disk or server. |
| evaluator | Python CLI on the Mac host, run with uv. requests 2.34.2 and mlflow 3.16.1. The lock is `evaluator/uv.lock`. | MLflow comparisons. Not in the casework path. The client matches `ghcr.io/mlflow/mlflow:v3.16.1-full`. |
| MLflow client timeout | 30 s. | The evaluator stops waiting if `mlflow` does not answer. |
| MLflow image | `ghcr.io/mlflow/mlflow:v3.16.1-full`. Digest `sha256:6af326440af64565c2ea5d1d28c9ee355f70a8d4af5b76e35938365e1ce2e428`. | Official image. The `-full` tag includes the PostgreSQL driver for database `mlflow`. Pulled on this Mac. |
| Prometheus image | `prom/prometheus:v3.15.0`. Digest `sha256:efd719c99d83b060d9daefdcf00360461adf279f45ef5391f8d111892118753e`. | Official image. Pulled on this Mac. |
| Grafana image | `grafana/grafana-oss:13.0.2`. Digest `sha256:5dad0df181cb644a14e13617b913b261a54f7d4fd4510721dba420929f35bea2`. | Official OSS image. Pulled on this Mac. |
| Libraries | django-prometheus 2.5.0. prometheus_client 0.26.0. The package name is prometheus-client. | `web` metrics and `worker` metrics. Pinned in `experiments/02_end_to_end_job/uv.lock`. |

## Traceability

The proposal assumed one workstation with a GPU of about 12 GB. That production GPU figure stays **Estimated**. The prototype now runs on this MacBook. The production target is still the Ubuntu server with one NVIDIA GPU.
