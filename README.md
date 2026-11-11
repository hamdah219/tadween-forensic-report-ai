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

`evaluator` holds the host CLI lock for requests and the MLflow client. It is not in the casework path.

## Main document

The document to read is `docs/architecture/Architecture_Deliverable.md`. The PDF is submitted separately.

## Start the development stack

Prerequisites: Docker Desktop, Terraform 1.17.1, and a filled `.env` (copy from `.env.example`).

Terraform creates the Docker networks and volumes. Compose starts the application services.

```bash
cp .env.example .env
chmod 600 .env
terraform -chdir=infra/terraform init && terraform -chdir=infra/terraform apply
docker compose up -d
docker compose exec -T web curl -fsS http://127.0.0.1:8000/health
```

On Linux, set `TF_VAR_docker_host=unix:///var/run/docker.sock` before `terraform apply`. The prototype default is the Docker Desktop socket on macOS.

Run the model tests against PostgreSQL in Docker (the `test` service uses profile `test`):

```bash
docker compose run --rm test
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
