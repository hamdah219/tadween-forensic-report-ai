# Deviations

The architecture documents stay the design. This file records where the code differs, and why.

| Date | What changed | Reason |
|---|---|---|
| 2026-11-11 | `.env.example` has placeholder values. Section F says the example has names only, with no values. | The skeleton needs a file that can be copied to `.env` and start Compose. Secrets are `change-me`. They are not real credentials. |
| 2026-11-11 | pytest runs in the Compose `test` service against PostgreSQL. The redis ping in `app/tests/test_health.py` stays SIMULATED. | Section E integrity tests need real CHECK constraints and the self-approval trigger. `postgres` stays on the internal `backend` network, so host pytest cannot reach it. |
| 2026-11-11 | `kombu` is pinned to 5.6.2 in `pyproject.toml`. | `kombu` 5.7.0 imports `packaging` but does not declare that dependency, so the worker image crashed. Experiment 02 installed `kombu` 5.6.2, which declares `packaging`. Celery stays 5.6.3. |
| 2026-11-11 | Terraform added for infrastructure provisioning (networks and volumes), following instructor guidance; Compose still runs the application services. | Terraform creates the three Docker networks and six named volumes. Compose attaches services to those external resources. This avoids two definitions of the same containers. Terraform is v1.17.1 (HashiCorp Homebrew tap). The `kreuzwerker/docker` provider is pinned to 4.6.0. |
| 2026-11-11 | The Docker provider host defaults to `~/.docker/run/docker.sock`. | Docker Desktop on this Mac does not expose `/var/run/docker.sock`. On Linux, set `TF_VAR_docker_host=unix:///var/run/docker.sock`. |
| 2026-11-13 | `mlflow` `mem_limit` is 1536m (not 1g) and `--workers 1`. | Measured: the `v3.16.1-full` image was OOM-killed at 1g on this Mac. 1536m holds. |
| 2026-11-13 | MLflow healthcheck uses Python `urllib`, not `curl`. | The image has no `curl` binary. |
| 2026-11-13 | `ALLOWED_HOSTS` includes `web`. | Prometheus scrapes `http://web:8000/metrics` with Host `web:8000`; without it Django returns 400. |
| 2026-11-13 | nginx login `limit_req` uses `burst=4` with `rate=5r/m`. | `burst=0` is invalid in nginx; `burst=4` allows five requests then 429, matching the Section H intent. |
| 2026-11-13 | nginx resolves `web` through Docker DNS (`resolver 127.0.0.11`) instead of a static upstream block. | A fixed upstream IP goes stale when Compose recreates `web`, which caused 502s. |
| 2026-11-14 | Examination system sentence is `Examined by {examiner} on {date}. Verified by {verifier}.` (period, capital Verified), defined in `templates/fingerprint/v1.json`. | One wording for software and evaluation references. Older docs used a semicolon and lowercase “verified”. |
| 2026-11-14 | `mlflow` uses `--default-artifact-root mlflow-artifacts:/` and `--artifacts-destination /mlflow/artifacts` with `--serve-artifacts`. | Host `evaluator` cannot write to the container path `/mlflow/artifacts`. Proxied roots let the tracking server store artifacts in the volume. |
| 2026-11-14 | Docker image also copies `data/`, `scripts/`, and `templates/` to `/data`, `/scripts`, and `/templates`. | Compose `test` runs from `/srv` (app only). Eval-case tests resolve the repo root as `/`, so those paths must exist for schema checks. |
| 2026-11-14 | Implementation realigned with the template responsibility map: suitability sentences are software-built. | Template field "Suitability: of value / of no value for comparison" is `ai_may_draft: No`. The pipeline inserts the exact template sentences into Results. |
| 2026-11-14 | V5 is a consistency rule (Results may describe the examiner outcome; Items/Examination ban conclusion terms only with R-xx or "source"; Limitations allow terms only in the examiner case-specific text). | Matches laboratory practice and removes false positives such as "latents were identified". |
| 2026-11-14 | Default `OLLAMA_MODEL` is `qwen3:8b` (was `mistral:7b-instruct-v0.3-q4_K_M`). | Development comparison: Qwen 100% case-level pass rate vs Mistral 25%. Champion frozen before held-out. |
| 2026-11-14 | Held-out gates: model and fairness_safety failed; recorded as future work only. | Frozen champion/prompt/validators/template/dataset must not change after seeing held-out. See `evaluator/out/heldout/heldout_report.md`. |
| 2026-12-04 | CI runs on GitHub Actions (`.github/workflows/ci.yml`: Ruff, pytest with Postgres 17.11 and Redis 7.4.11, Terraform 1.17.1). `.gitlab-ci.yml` is kept unchanged. | The public prototype repository is on GitHub (`hamdah219/tadween-forensic-report-ai`). GitLab CI remains for the earlier GitLab.com prototype history. |
