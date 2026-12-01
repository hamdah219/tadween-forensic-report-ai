# Tadween: AI-Assisted Forensic Report Generation and Review System

From the examiner's notes to a precise report.

Student: Hamdah Majid Al Ali. ID: 26021257. Course: MAAI7102.

All data in this repository is fictional.

## Folders

`docs/architecture` holds the architecture sections and the combined deliverable.

`docs/reference` holds the fingerprint report template.

`docs/implementation` holds the code map, deviations, traceability matrix, implemented architecture diagram, AI usage declaration, test summary, and the defense checklist.

`app` holds the Django application.

`infra/terraform` holds Terraform for Docker networks and volumes.

`experiments/` holds measured experiments (01–07). Results stay under each experiment’s `results/` folder when a run finished.

`VALIDATION.md` summarises automated tests, experiment results, AI evaluation, and how to reproduce them.

`data/eval_cases/fingerprint/v1` holds fictional fingerprint evaluation cases (tag `dataset-v1.2`).

`evaluator` holds the host CLI for development and held-out comparison. It is not in the casework path.

`scripts/backup.sh` is the host backup script (`pg_dump -Fc` + restic).

`releases/` holds evaluation evidence files.

## Main document

The architecture document to read is `docs/architecture/Architecture_Deliverable.md`. Locked decisions are in `docs/architecture/decisions_locked.md`.

## Install and configure

Prerequisites: Docker Desktop, Terraform 1.17.1, uv, native Ollama on the Mac, and Homebrew `restic` for backups.

```bash
cp .env.example .env
chmod 600 .env
```

Edit `.env`. Replace every `change-me` secret. Set `SEED_PASSWORD`. Default model in `.env.example` is `qwen3:8b` (frozen champion).

```bash
./scripts/generate_dev_certs.sh
terraform -chdir=infra/terraform init && terraform -chdir=infra/terraform apply
```

On Linux, set `TF_VAR_docker_host=unix:///var/run/docker.sock` before `terraform apply`. The prototype default is the Docker Desktop socket on macOS.

## Start the stack

```bash
docker compose up -d
curl -sk https://localhost/health
```

Expected: HTTP 200.

Open Grafana at `http://127.0.0.1:3000` (user `admin`, password from `GRAFANA_ADMIN_PASSWORD`). Open MLflow at `http://127.0.0.1:5000`. The app is only on HTTPS through `proxy` (`https://localhost/`).

Pull the models used by the prototype:

```bash
ollama pull qwen3:8b
ollama pull mistral:7b-instruct-v0.3-q4_K_M
```

## Load templates and seed data

```bash
docker compose exec -T web python manage.py load_templates
docker compose exec -T web python manage.py seed_fictional
```

`seed_fictional` fails if `SEED_PASSWORD` is not set. It creates section Fingerprints, users `expert1`, `expert2`, `supervisor1`, `supervisor2`, `admin1`, and cases `FP-TEST-2026-001` / `FP-TEST-2026-002`.

Log in at `/login/`, open `/cases/`, save findings, then **Generate draft**. If a job fails, use **Create template-only draft**.

## Run tests

```bash
docker compose run --rm test
```

Default pytest skips tests marked `ollama`. Latest recorded count: see `docs/implementation/test_summary.md` (122 passed, 1 skipped, 80% coverage on 2026-11-14).

With native Ollama and the Compose `test` service on `host_access`:

```bash
docker compose run --rm test pytest -m ollama -q
```

## Run the evaluator

Prerequisites: Ollama on `localhost:11434`, MLflow at `http://127.0.0.1:5000`.

Development comparison (both models, FP-D01–D04):

```bash
cd evaluator
uv sync
uv run python run_eval.py
```

Held-out evaluation (frozen champion `qwen3:8b` only, FP-H01–H10):

```bash
cd evaluator
uv run python run_heldout.py
```

Do not change prompt, validators, template, scorer, or dataset after seeing held-out results. Evidence file: `releases/evidence-v1.0.0.json`.

## Backup (host)

```bash
./scripts/backup.sh
```

Writes `pg_dump -Fc` files and a restic snapshot under `backup_repo/` (gitignored). See Experiment 04 scripts under `experiments/04_restore_rollback/`.

## Troubleshooting

| Symptom | What to check |
|---|---|
| `curl https://localhost/health` fails | `docker compose ps`; certs under `deploy/certs/`; proxy healthy. |
| Login returns 429 | nginx login rate limit is 5 requests/minute (`deviations.md`). Wait about one minute. |
| Generate draft fails / banner says Ollama down | Native Ollama running; `worker` on `host_access`; `curl http://127.0.0.1:11434/api/version`. |
| `seed_fictional` errors | `SEED_PASSWORD` set in `.env`; recreate containers after editing `.env`. |
| Host pytest cannot reach Postgres | Use `docker compose run --rm test` (`deviations.md`). |
| Terraform cannot talk to Docker on Linux | `TF_VAR_docker_host=unix:///var/run/docker.sock`. |
| MLflow OOM on start | `mem_limit` is 1536m (`deviations.md`). |
| 502 from proxy after recreate | nginx uses Docker DNS for `web` (`deviations.md`). Recreate proxy if needed. |

## Experiments

| Experiment | Folder |
|---|---|
| 01 Ollama smoke | `experiments/01_ollama_smoke_test/` |
| 02 End-to-end job | `experiments/02_end_to_end_job/` |
| 03 Load test | `experiments/03_load_test/` |
| 04 Restore / rollback | `experiments/04_restore_rollback/` |
| 05 Full stack | `experiments/05_full_stack/` |
| 06 Validator accuracy | `experiments/06_validator_accuracy/` |
