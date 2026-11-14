# Tadween: AI-Assisted Forensic Report Generation and Review System

From the examiner's notes to a precise report.

Student: Hamdah Majid Al Ali. ID: 26021257. Course: MAAI7102.

All data in this repository is fictional.

## Folders

`docs/architecture` holds the architecture sections and the combined deliverable.

`docs/reference` holds the fingerprint report template.

`docs/implementation` holds the code map and recorded deviations.

`app` holds the Django application.

`infra/terraform` holds Terraform for Docker networks and volumes.

`experiments/01_ollama_smoke_test` holds the Ollama smoke test and its measured results.

`experiments/02_end_to_end_job` holds the minimal generation-job stack and its measured results.

`experiments/05_full_stack` holds the full Compose stack run (proxy, MLflow, Prometheus, Grafana) and its measured results.

`data/eval_cases/fingerprint/v1` holds the fictional fingerprint evaluation cases (tag `dataset-v1`).

`evaluator` holds the host CLI lock for requests and the MLflow client. It is not in the casework path.

## Main document

The document to read is `docs/architecture/Architecture_Deliverable.md`. The PDF is submitted separately.

## Start the full stack

Prerequisites: Docker Desktop, Terraform 1.17.1, a filled `.env` (copy from `.env.example`), and self-signed TLS certs for `proxy`.

Terraform creates the Docker networks and volumes. Compose starts `postgres`, `redis`, `web`, `worker`, `proxy`, `mlflow`, `prometheus`, and `grafana`. Ollama stays native on the Mac.

```bash
cp .env.example .env
chmod 600 .env
./scripts/generate_dev_certs.sh
terraform -chdir=infra/terraform init && terraform -chdir=infra/terraform apply
docker compose up -d
curl -sk https://localhost/health
```

On Linux, set `TF_VAR_docker_host=unix:///var/run/docker.sock` before `terraform apply`. The prototype default is the Docker Desktop socket on macOS.

Open Grafana at `http://127.0.0.1:3000` (user `admin`, password from `GRAFANA_ADMIN_PASSWORD` in `.env`). Open MLflow at `http://127.0.0.1:5000`. The app is only on HTTPS through `proxy` (`https://localhost/`).

Run the model tests against PostgreSQL in Docker (the `test` service uses profile `test`):

```bash
docker compose run --rm test
```

## Load report templates and fictional seed data

With the stack up, load the Git template files into `template_version`, then create the fictional users and cases. Set `SEED_PASSWORD` in `.env` first (see `.env.example`).

```bash
docker compose exec -T web python manage.py load_templates
docker compose exec -T web python manage.py seed_fictional
```

`load_templates` validates `templates/<report_type>/vN.json` against `templates/schema.json` and upserts read-only copies. Running it twice does not create duplicates.

`seed_fictional` creates section Fingerprints, users `expert1`, `expert2`, `supervisor1`, `supervisor2`, and `admin1`, and cases `FP-TEST-2026-001` (expert1) and `FP-TEST-2026-002` (expert2). It fails if `SEED_PASSWORD` is not set.

Log in at `/login/` then open `/cases/`. On the findings page, save notes and use **Generate draft**. If a job fails, use **Create template-only draft**.

## Ollama integration tests

Default `pytest` skips tests marked `ollama` (CI cannot reach the Mac host). With native Ollama running and the Compose `test` service on `host_access`:

```bash
docker compose run --rm test pytest -m ollama -q
```

Or on the host, with `DATABASE_URL` pointing at a reachable Postgres and `OLLAMA_BASE_URL=http://127.0.0.1:11434`:

```bash
cd app && uv run pytest -m ollama -q
```

## Rerun Experiment 01

Prerequisites: Ollama 0.40.6 and uv. Pull both models first.

```bash
ollama pull mistral:7b-instruct-v0.3-q4_K_M
ollama pull qwen3:8b
uv run --python 3.12 --with requests experiments/01_ollama_smoke_test/run.py
```

Run these commands from the repository root.

## Rerun Experiment 02

Prerequisites: Docker Desktop, Ollama 0.40.6, uv, and both models pulled. Ollama must be running on the Mac.

```bash
cd experiments/02_end_to_end_job
cp .env.example .env
```

Set `POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`, and `TEST_PASSWORD` in `.env` before `docker compose up`. `.env` is not committed. `.env.example` has placeholders only.

```bash
docker compose up -d --build
docker compose exec -T web python manage.py create_test_user
```

Then run tests T1–T5 as described in `experiments/02_end_to_end_job/README.md`. Results are compared with `experiments/02_end_to_end_job/results/`.

## Rerun Experiment 05

Prerequisites: the full stack (above), native Ollama, and the evaluator uv lock.

```bash
# from repository root, with the stack already up
# follow T1–T6 in experiments/05_full_stack/README.md
```

Measured outputs and screenshots are in `experiments/05_full_stack/results/`.

## Run the evaluator (development comparison)

Prerequisites: native Ollama on `localhost:11434` with both candidate models pulled, and MLflow reachable at `http://127.0.0.1:5000` (Compose `mlflow` service).

```bash
# from repository root
cd evaluator
uv sync
uv run python run_eval.py
```

This runs the 4 development cases × 2 models × seeds 1–3 (24 AI drafts) plus one template-only draft per case. It reuses the production pipeline under `app/` with prompt `fingerprint/v2`, validators v2, and dataset tag `dataset-v1.2`. Outputs land in `evaluator/out/` (`summary_dev_v2.csv`, `expert_scoring_dev_v2.csv`, `failure_analysis_dev_v2.csv`, `champion.md`). Results are logged to MLflow experiment `tadween-dev-comparison` (v1 runs are kept). Held-out cases are not run.
