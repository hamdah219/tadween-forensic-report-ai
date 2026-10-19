# F. Deployment and infrastructure

Outline only. This section is worth 10 points.

## Host

- One Linux workstation. Distribution is still open.
- One GPU. CPU, RAM, GPU memory, and disk from the proposal are `Estimated`: about 32 GB RAM, about 12 GB GPU memory, about 100 GB plus backup.
- Replace those figures with measured values after experiment 01. Keep the word `Estimated` until then.
- The GPU is attached to `ollama` only.
- No second host, no Kubernetes, and no cloud service.

## Containers and network

- Docker Compose services: `proxy`, `web`, `worker`, `redis`, `postgres`, `ollama`, `mlflow`, `prometheus`, `grafana`.
- Only `proxy` is published to the workstation network, over HTTPS.
- Other services listen on the Compose network.
- Exact host ports are an open decision.
- Persistent volumes: `postgres` data, `redis` only if required for recovery, `ollama` model files, `mlflow` data, Prometheus data, PDF files.
- Secrets come from an env file that is not committed. `.env.example` lists the names only.
- Health check for each service, and what Compose does when a check fails.

## Startup

- Order: `postgres` and `redis` → `ollama` → `web` and `worker` → `mlflow`, `prometheus`, `grafana` → `proxy`.
- `web` runs database migrations before it accepts traffic.
- Clean checkout: clone the release tag → verify the model checksum → add local secrets → start Compose → load fictional data → run tests and one sample workflow.

## Environments

| Environment | Data | Purpose |
|---|---|---|
| Development | Fictional cases | Build and first checks |
| Testing | Versioned fictional reference cases | Correctness, load, security, recovery |
| Production | Authorized cases, later | Restricted access, backups, monitoring |

- The prototype architecture describes one Compose file. Production data is out of scope for implementation.
- Image tags are pinned. Versions are an open decision.
