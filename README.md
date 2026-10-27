# Tadween: AI-Assisted Forensic Report Generation and Review System

From the examiner's notes to a precise report.

Student: Hamdah Majid Al Ali. ID: 26021257. Course: MAAI7102.

All data in this repository is fictional.

## Folders

`docs/architecture` holds the architecture sections and the combined deliverable.

`docs/reference` holds the fingerprint report template.

`experiments/01_ollama_smoke_test` holds the Ollama smoke test and its measured results.

`experiments/02_end_to_end_job` holds the minimal generation-job stack and its measured results.

`evaluator` holds the host CLI lock for requests and the MLflow client. It is not in the casework path.

## Main document

The document to read is `docs/architecture/Architecture_Deliverable.md`. The PDF is submitted separately.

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
