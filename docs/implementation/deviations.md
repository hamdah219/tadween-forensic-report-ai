# Deviations

The architecture documents stay the design. This file records where the code differs, and why.

| Date | What changed | Reason |
|---|---|---|
| 2026-11-11 | `.env.example` has placeholder values. Section F says the example has names only, with no values. | The skeleton needs a file that can be copied to `.env` and start Compose. Secrets are `change-me`. They are not real credentials. |
| 2026-11-11 | pytest runs in the Compose `test` service against PostgreSQL. The redis ping in `app/tests/test_health.py` stays SIMULATED. | Section E integrity tests need real CHECK constraints and the self-approval trigger. `postgres` stays on the internal `backend` network, so host pytest cannot reach it. |
| 2026-11-11 | `kombu` is pinned to 5.6.2 in `pyproject.toml`. | `kombu` 5.7.0 imports `packaging` but does not declare that dependency, so the worker image crashed. Experiment 02 installed `kombu` 5.6.2, which declares `packaging`. Celery stays 5.6.3. |
| 2026-11-11 | Terraform added for infrastructure provisioning (networks and volumes), following instructor guidance; Compose still runs the application services. | Terraform creates the three Docker networks and six named volumes. Compose attaches services to those external resources. This avoids two definitions of the same containers. Terraform is v1.17.1 (HashiCorp Homebrew tap). The `kreuzwerker/docker` provider is pinned to 4.6.0. |
| 2026-11-11 | The Docker provider host defaults to `~/.docker/run/docker.sock`. | Docker Desktop on this Mac does not expose `/var/run/docker.sock`. On Linux, set `TF_VAR_docker_host=unix:///var/run/docker.sock`. |
| 2026-11-11 | When `AI_DRAFTING_ENABLED` is false, `POST /api/v1/generation-jobs` returns HTTP 409 with code `validation_error` and a message that AI drafting is disabled. Section D says the worker should save a template-only draft instead. | Template-only drafting is the next implementation step. Until then the API refuses AI jobs and the case page tells the expert to use template-only drafting. |
| 2026-11-11 | `generation.run_job.v1` writes a fixed placeholder draft labelled SIMULATED. | The full Ollama pipeline (prompt build, validators, result writer) is the next step. |
