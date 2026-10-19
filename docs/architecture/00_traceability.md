# Proposal-to-architecture traceability

Outline only. Fill this table when each decision is written. Explain every change from `docs/proposal_v2.md`.

The table columns are fixed:

| Proposal item | Architecture decision | Technical artifact | Change |
|---|---|---|---|

One row for each item below.

- Users and the browser workflow (proposal Section 4).
- FR1 to FR9.
- NFR1 to NFR7 and the EC1 to EC10 targets.
- Django application. Record Django REST Framework as a change: the proposal names Django only.
- PostgreSQL for cases, versions, and approvals.
- Celery with Redis for background drafting.
- Local Ollama. Candidates stay Mistral-7B-Instruct-v0.3 and Qwen3-8B, 4-bit, until one champion is frozen.
- WeasyPrint PDF export. Model text is plain text only.
- `POST /api/v1/generation-jobs` and `GET /api/v1/generation-jobs/{id}`.
- Report states, including requested changes and a new draft after an edit to an approved version.
- One Linux workstation, one GPU, Docker Compose. Components: `proxy`, `web`, `worker`, `redis`, `postgres`, `ollama`, `mlflow`, `prometheus`, `grafana`.
- MLflow Tracking for comparisons. Prometheus and Grafana for monitoring. GitLab CI, pytest, pytest-cov, and Ruff for tests.
- Quality gates, release manifest, champion version, and one rollback that keeps case and audit history.
- English only. Fingerprint reports are fully evaluated. Digital evidence, questioned documents, and forensic engineering are templates.
- Mandatory template-only baseline comparison.
- No case data leaves the workstation network. Evaluation data is fictional.
- Out of scope stays out: examination, AI conclusions, training, live system links, mobile, scanning, digital signatures, Arabic, accreditation, Seldon, Airflow, and a second model replica.
