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

`ollama list` must show ID `6577803aa9a0` for Mistral and ID `500a1f067a9f` for Qwen. Those IDs are in `decisions_locked.md`. Fill `.env` before `docker compose up`. The certificate is self-signed for the prototype.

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
