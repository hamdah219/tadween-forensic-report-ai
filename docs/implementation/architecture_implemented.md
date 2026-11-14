# Architecture as implemented

This diagram matches the prototype that was built. The Ubuntu + NVIDIA production target is not built.

Sources: `docker-compose.yml`, `infra/terraform/`, `docs/architecture/decisions_locked.md`, `docs/implementation/deviations.md`.

## Component diagram

```mermaid
flowchart TB
  subgraph host["macOS host prototype"]
    user["Examiner / supervisor browser"]
    ollama["ollama native Metal\n11434"]
    evaluator["evaluator host CLI"]
    backup["backup host script\nscripts/backup.sh"]
    backupRepo["backup_repo\nencrypted restic"]
    tf["Terraform\ninfra/terraform\nnetworks + volumes"]
  end

  subgraph compose["Docker Compose"]
    subgraph frontend["network tadween_frontend"]
      proxy["proxy nginx\n80→443 TLS"]
    end
    subgraph backend["network tadween_backend internal"]
      web["web Gunicorn Django\n8000"]
      worker["worker Celery concurrency 1\nmetrics 9808"]
      postgres["postgres 17.11\n5432 app + mlflow DBs"]
      redis["redis 7.4.11\n6379"]
      prometheus["prometheus\n9090 internal"]
    end
    subgraph hostAccess["network tadween_host_access"]
      mlflow["mlflow\n127.0.0.1:5000"]
      grafana["grafana\n127.0.0.1:3000"]
    end
    pdf["volume pdf_exports"]
    artifacts["volume mlflow_artifacts"]
    pgdata["volume postgres_data"]
  end

  prod["Production target Ubuntu + NVIDIA\nNOT BUILT"]

  tf -.->|creates external| frontend
  tf -.->|creates external| backend
  tf -.->|creates external| hostAccess
  tf -.->|creates| pgdata
  tf -.->|creates| pdf
  tf -.->|creates| artifacts

  user -->|HTTPS 443| proxy
  user -->|HTTP 80 redirect| proxy
  proxy -->|HTTP reverse proxy| web

  web -->|SQL 5432| postgres
  web -->|Redis queue / ollama_status| redis
  web -->|file write PDF| pdf
  worker -->|SQL 5432| postgres
  worker -->|Redis broker| redis
  worker -->|HTTP host.docker.internal:11434| ollama
  worker -->|Prometheus scrape target 9808| prometheus
  prometheus -->|HTTP scrape :8000/metrics| web

  web -->|template-only path no Ollama| postgres
  worker -->|AI draft path| ollama

  mlflow -->|SQL 5432| postgres
  mlflow -->|artifacts| artifacts
  evaluator -->|HTTP 127.0.0.1:5000| mlflow
  evaluator -->|HTTP 127.0.0.1:11434| ollama
  grafana -->|HTTP query| prometheus

  backup -->|pg_dump -Fc SQL| postgres
  backup -->|restic read| pdf
  backup -->|restic read| artifacts
  backup -->|restic write| backupRepo
```

## Ports and mechanisms (prototype)

| From → To | Mechanism | Port / path |
|---|---|---|
| Browser → proxy | HTTPS / HTTP redirect | 443 / 80 |
| proxy → web | HTTP reverse proxy | web:8000 |
| web/worker → postgres | SQL | 5432 |
| web/worker → redis | Redis protocol | 6379 |
| worker → ollama | HTTP | host.docker.internal:11434 |
| worker metrics | Prometheus text | 9808 |
| web metrics | Prometheus text | 8000/metrics |
| mlflow UI | HTTP loopback | 127.0.0.1:5000 |
| grafana UI | HTTP loopback | 127.0.0.1:3000 |
| evaluator → mlflow / ollama | HTTP on host | 5000 / 11434 |

## Paths

- **AI draft:** `web` enqueues → `redis` → `worker` → `ollama` → validators → `postgres`.
- **Template-only:** software fills structured fields; no `ollama` call (`app/apps/generation/template_only.py`).
- **Fallback:** failed AI job keeps findings; template-only / manual drafting remains available.
