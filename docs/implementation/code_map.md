# Code map

This file explains the implementation skeleton. Each entry is one or two plain sentences.

## Project root

`pyproject.toml` lists the Python packages and their locked versions. It also configures Ruff and pytest.

`uv.lock` pins every installed package, including the libraries those packages need. Docker installs from this file so the image matches the lock.

`.python-version` tells uv to use Python 3.12.14.

`Dockerfile` builds one image for `web`, `worker`, and `migrate`. It installs Pango, HarfBuzz, and the Liberation fonts, then checks that WeasyPrint can import. A build arg `INSTALL_DEV=true` adds pytest for the Compose `test` service. It copies `data/`, `scripts/`, and `templates/` so eval-case tests can resolve paths from `/srv`.

`docker-compose.yml` starts the full Section F stack: `postgres`, `redis`, `migrate`, `web`, `worker`, `proxy`, `mlflow`, `prometheus`, and `grafana`. The `test` service is under Compose profile `test`. Networks and volumes are `external: true` and come from Terraform. `web` is not published on the host. `proxy` publishes 80 and 443. `mlflow` and `grafana` bind to 127.0.0.1 only. `worker`, `mlflow`, and `grafana` use `host_access`.

`.env.example` lists the settings with placeholder values. Copy it to `.env`. The real `.env` is not committed.

`.dockerignore` keeps `.env`, `.venv`, and Python cache files out of the image.

`.gitignore` ignores `.env`, the virtual environment, pytest coverage files, and Terraform state under `infra/terraform`.

`.gitlab-ci.yml` runs `terraform fmt -check` and `terraform validate` on GitLab CI.

## Infrastructure

`infra/terraform/versions.tf` pins Terraform and the `kreuzwerker/docker` provider to 4.6.0. It picks the Docker Desktop socket on macOS when present. State is local. There are no credentials in this folder.

`infra/terraform/variables.tf` defines `project_name`, default `tadween`, and optional `docker_host`. Every network and volume name uses the project prefix.

`infra/terraform/main.tf` creates the three Docker networks (`frontend`, internal `backend`, `host_access`) and the six named volumes from Section F. `postgres_data`, `pdf_exports`, and `mlflow_artifacts` use `lifecycle.prevent_destroy` so Terraform will not remove them; that protects case data from accidental terraform destroy.

`infra/terraform/outputs.tf` prints the created network and volume names so Compose can be checked against them.

## Application

`app/manage.py` is the Django command line. `migrate` runs from here.

`app/tadween/__init__.py` loads the Celery application when Python imports `tadween`. That is how `celery -A tadween` finds the worker.

`app/tadween/celery.py` creates the Celery app. It reads the broker and the time limits from Django settings. There is no result backend.

`app/tadween/wsgi.py` is the entry Gunicorn loads for `web`.

`app/tadween/urls.py` routes `GET /health`, login and logout, the case list and detail pages, and the Django admin. API routes are not here yet.

`app/tadween/health.py` checks the database and redis. It returns JSON. A failure is logged and the response is HTTP 503.

`app/tadween/settings/__init__.py` marks the settings folder as a Python package.

`app/tadween/settings/env.py` reads the required environment variables. It turns `DATABASE_URL` into the PostgreSQL setting, including the 10 second statement timeout.

`app/tadween/settings/base.py` holds the shared Django settings. Session cookies are Secure, HttpOnly, and SameSite=Lax, and the session ends after 30 minutes idle.

`app/tadween/settings/dev.py` is the settings module used by Docker Compose. It uses the shared settings.

`app/tadween/settings/test.py` is the settings module used by pytest. It uses PostgreSQL in Docker through `DATABASE_URL`.

`app/templates/base.html` is the shared page chrome. `app/templates/registration/login.html` is the login form. `app/templates/cases/case_list.html` and `case_detail.html` show the cases the signed-in user may view.

`app/static/.gitkeep` keeps the empty static folder in Git. CSS and scripts will live here.

`app/tests/__init__.py` marks the test folder as a Python package.

`app/tests/conftest.py` builds shared fixtures for Section E model tests.

`app/tests/test_health.py` checks that `GET /health` returns 200 when the database answers. The redis ping in this test is marked SIMULATED.

`app/tests/test_models.py` checks unique constraints, CHECK constraints, immutability rules, the self-approval trigger, the examiner_notes limit, and database triggers that block queryset.update and raw SQL on append-only tables.

`app/tests/test_auth_permissions.py` checks login redirects, case visibility for experts and supervisors, `can_approve` rules, `load_templates` validation and idempotency, and a clear failure when `SEED_PASSWORD` is missing.

## Auth, permissions, and templates

`app/apps/accounts/permissions.py` holds `can_view_case`, `can_edit_findings`, and `can_approve`. Views and the API use these functions only.

`app/apps/accounts/views.py` wraps Django's session login and logout pages.

`app/apps/accounts/management/commands/seed_fictional.py` creates one fictional section, five users with roles, and two test cases. Passwords come from `SEED_PASSWORD`.

`app/apps/api/errors.py` builds the Section C error body `{"error": {"code", "message", "fields"}}` for `forbidden` and `not_found`.

`app/apps/cases/views.py` serves the case list and read-only case detail. Access uses `can_view_case`.

`templates/schema.json` is the JSON Schema for report template files under `templates/<report_type>/vN.json`.

`templates/fingerprint/v1.json` is the fingerprint template from `docs/reference/fingerprint_template_v1.md` (sections, form fields, suitability phrases, conclusion categories, inconclusive reasons, prohibited phrases).

`app/apps/report_templates/validation.py` checks a template file against that schema.

`app/apps/report_templates/management/commands/load_templates.py` validates each Git template and creates or updates the read-only `TemplateVersion` copy. A second run does not create duplicates.

The Dockerfile copies `templates/` to `/report_templates` and sets `REPORT_TEMPLATES_DIR`.

`app/apps/__init__.py` marks the Django apps folder as a Python package.

## Models (Section E)

`app/apps/accounts/models.py` defines `Section` and `UserRole` (expert, supervisor, or admin; unique user + section).

`app/apps/cases/models.py` defines `Case` with a UUID primary key, unique case number, and status open, report_submitted, approved, or closed.

`app/apps/report_templates/models.py` defines `TemplateVersion` with JSON form fields and unique report_type + version_no.

`app/apps/findings/models.py` defines immutable `InputRevision` rows and rejects examiner_notes over INPUT_CHAR_LIMIT.

`app/apps/generation/models.py` defines `GenerationJob` with idempotency keys and a partial index on queued created_at.

`app/apps/review/models.py` defines `ReportVersion` (approved rows cannot be updated) and `DraftingSession` for the baseline comparison.

`app/apps/approval/models.py` defines `Approval` and rejects self-approval in `clean()`; a database trigger also blocks it.

`app/apps/export/models.py` defines `PdfExport` with file path and sha256 for an approved version.

`app/apps/audit/models.py` defines append-only `AuditEvent` rows that cannot be updated or deleted.

Each app also has `admin.py` so the models appear in Django admin. `AuditEvent` is read-only there.

`app/apps/approval/migrations/0002_self_approval_trigger.py` installs the PostgreSQL trigger that rejects self-approval.

`app/apps/audit/migrations/0002_db_append_only_triggers.py` installs triggers that reject UPDATE and DELETE on `audit_event`, and UPDATE on `input_revision`, including queryset.update() and raw SQL.

## Findings and generation API

`app/apps/findings/validation.py` validates structured evidence items, latents (suitability and conclusion rules), limitations, and the examiner_notes character limit.

`app/apps/findings/forms.py` parses the HTML findings form POST into a findings dict for validation.

`app/apps/findings/services.py` loads the active template and inserts a new InputRevision (revision_no + 1). Old revisions stay.

`app/apps/findings/views.py` serves the findings page. Only the assigned expert can save. Field errors are shown on the form.

`app/templates/findings/edit.html` is the findings entry form built from the active template conclusion phrases.

`app/apps/generation/services.py` implements I1: idempotency, revision checks, input size, advisory lock, queue limit, redis check, and send-after-commit.

`app/apps/generation/tasks.py` defines `generation.run_job.v1`. It runs the Section D pipeline (template-only or AI) and saves through `result_writer`.

`app/apps/generation/result_writer.py` applies the I7 save rule: write a ReportVersion only while the job is processing and its revision is still latest; otherwise mark superseded.

`app/apps/generation/metrics.py` serves worker Prometheus metrics on port 9808 (dedicated registry) and writes the redis `ollama_status` key every 30 s.

`app/apps/generation/web_metrics.py` registers the `generation_queue_length` gauge on the web Prometheus registry.

`app/apps/generation/limitations.py` assembles Limitations in software: template standard statements plus the examiner's case-specific limitation once (model paraphrases and duplicates are discarded).

`app/apps/generation/system_fields.py` keeps examiner name, verifier name, and examination date out of the model prompt and inserts the fixed Examination sentence in software.

`app/apps/generation/references.py` drops model `source_references` that are not evidence, latent, or reference IDs (for example `examiner_notes`).

`app/apps/generation/output_validator.py` runs V1–V9. V5 also rejects conclusion terms in narrative sections. V9 also rejects person names that are not placeholders and not in the findings.

`experiments/06_validator_accuracy/first_false_negative.md` stores the first real AI draft that passed validation incorrectly, and the three problems it exposed.

## Review, approval, and PDF export

`app/apps/review/services.py` and `views.py` implement the review page: draft beside findings, expert edits (new ReportVersion), submit, and DraftingSession timing fields.

`app/apps/approval/services.py` implements I3: approve or request changes in one transaction with Approval, state, DraftingSession, and AuditEvent. HTML buttons use `approve_action`.

`app/apps/export/services.py` implements I4: WeasyPrint PDF to a temp file, rename into `pdf_exports`, then PdfExport (sha256) and AuditEvent; state becomes exported.

`app/apps/audit/services.py` inserts append-only audit rows. Findings save, job create, draft save, edit, submit, approve, changes requested, and export all record events.

`app/templates/review/review.html` and `app/templates/export/report_pdf.html` are the review screen and the PDF HTML.

`app/tests/test_review_approval_export.py` covers the end-to-end flow and the I3/I4 error codes.

`app/apps/api/urls.py` and `app/apps/api/views.py` expose `POST /api/v1/generation-jobs` and `GET /api/v1/generation-jobs/{id}`.

`app/apps/api/exception_handler.py` maps DRF 401/403 to the Section C error body.

`app/tests/test_findings.py` checks expert-only save and new revisions.

`app/tests/test_generation_api.py` checks each I1 error code, the advisory lock race, send-after-commit, and that AI-off still queues.

`app/tests/test_pipeline_task.py` mocks Ollama for success, failure codes, supersede, and template-only when AI is off.

`app/tests/test_fallback_draft.py` checks the findings-page template-only fallback button.

`app/tests/test_ollama_integration.py` hits real Ollama; marked `@pytest.mark.ollama` and skipped by default.

## AI pipeline modules (Section D)

`prompts/fingerprint/v1/` holds `system.txt`, `user_template.txt`, and `schema.json` for the fingerprint prompt version.

`app/apps/generation/placeholders.py` replaces names, case numbers, and dates with placeholders and restores them after drafting; evidence and latent IDs stay unchanged.

`app/apps/generation/prompt_builder.py` builds the system and user prompts and keeps findings only inside the marked data block.

`app/apps/generation/ollama_client.py` calls Ollama `/api/generate` with the locked options, one connection retry, and mapped error codes.

`app/apps/generation/conclusions.py` builds the Conclusions section from template phrases only and discards any model Conclusions text.

`app/apps/generation/output_validator.py` runs validators V1–V9 in order and returns the first failure code.

`app/apps/generation/template_only.py` builds a full draft from structured fields with no AI call, for fallback and baseline.

`app/tests/test_placeholders.py`, `test_prompt_builder.py`, `test_ollama_client.py`, `test_conclusions.py`, `test_output_validator.py`, and `test_template_only.py` cover each module.

## Deploy and Experiment 05

`deploy/nginx/nginx.conf` terminates TLS, redirects HTTP to HTTPS, blocks `/metrics`, and rate-limits `/login/` to 5 requests per minute per IP.

`deploy/prometheus/prometheus.yml` scrapes `web:8000` and `worker:9808` every 15 s with a 10 s timeout.

`deploy/grafana/` provisions the Prometheus data source, the Tadween overview dashboard, and Section H alert rules (including `ollama_up` for 1 minute).

`scripts/generate_dev_certs.sh` writes a self-signed certificate into `deploy/certs/` (not committed).

`scripts/init_mlflow_db.sh` creates the `mlflow` database and user on `postgres`.

`experiments/05_full_stack/` holds the full-stack experiment README and measured results, including Grafana alert and MLflow screenshots.

## Evaluation dataset v1

`data/eval_cases/fingerprint/v1/` holds 4 development and 10 held-out fictional fingerprint cases (including 2 prompt-injection cases), plus `schema.json` and a README. Current tag `dataset-v1.1` (`dataset-v1` kept).

`scripts/validate_eval_cases.py` checks every case against the schema and content rules (exact conclusion phrases, limitations, checklists).

`scripts/_build_eval_cases_v1.py` can regenerate the case JSON files. Prefer editing individual files after the first release.

`app/tests/test_eval_cases_v1.py` runs the schema and content checks in CI.

## Evaluator (development comparison)

`app/apps/generation/eval_pipeline.py` runs the same AI and template-only draft path as the worker, so the host evaluator and production share one implementation.

`app/apps/generation/results.py` inserts software-built suitability sentences into Results and builds detailed comparison-outcome wording for template-only drafts and references.

`app/apps/generation/checklist_scoring.py` scores critical-checklist coverage for each draft (items, latents, locations, suitabilities, conclusions, limitations). Locations allow small punctuation/case variants; other checklist fields stay exact.

`prompts/fingerprint/v2/` is prompt version 2 (prefer developed/located; Results outcomes must match the examiner category). `v1/` is unchanged.

`templates/fingerprint/v2.json` is template version 2 with the Results comparison-outcome field and `prompt_version` fingerprint/v2.

`app/tadween/settings/eval_cli.py` is a sqlite Django settings module for the host evaluator. It does not use PostgreSQL.

`app/tests/test_eval_pipeline_checklist.py` covers checklist coverage and a mocked AI pipeline pass.

`evaluator/run_eval.py` is the host CLI: development cases only, two models, seeds 1–3, template-only baseline, MLflow experiment `tadween-dev-comparison`, champion rule, and expert scoring CSV.

`evaluator/out/` holds comparison outputs (`summary_dev.csv`, `expert_scoring_dev.csv`, `champion.md`). Draft JSON under `out/drafts/` is gitignored.

`evaluator/out/expert_check_sample.csv` is the sentence-level expert review sheet. Columns starting with `expert_` stay empty until a human reviewer fills them.

`evaluator/compute_scorer_agreement.py` compares auto labels to the human reviewer on that sample, writes `evaluator/out/scorer_agreement.md`, and logs `agreement_` metrics to MLflow. The reviewer is a forensic expert (not a fingerprint specialist).

`evaluator/run_heldout.py` runs the frozen champion (`qwen3:8b`) on FP-H01–FP-H10 with seeds 1–3 plus template-only, logs MLflow experiment `tadween-heldout`, automatic scores, failure classification, and writes `releases/evidence-v1.0.0.json`.

`evaluator/out/heldout/` holds held-out summaries, auto-scoring, prompt-injection checks, and `heldout_report.md`. Draft JSON under `heldout/drafts/` is gitignored.

`releases/evidence-v1.0.0.json` is the evaluation evidence file with MLflow run IDs and quality-gate results for v1.0.0.

`scripts/backup.sh` is the host backup component: `pg_dump -Fc` for app and mlflow, then restic into `backup_repo/`.

`docs/implementation/traceability_matrix.md` maps FR/NFR items and architecture components to Completed / Partially completed / Modified / Not implemented with evidence paths.

`docs/implementation/architecture_implemented.md` is the Mermaid diagram of the prototype as built, including Terraform, template-only, worker metrics, and the production target marked not built.

`docs/implementation/ai_usage_declaration.md` records Cursor/Claude use, verification steps, and the human-review column incident.

`docs/implementation/test_summary.md` records the latest Compose pytest count and coverage.

`experiments/06_validator_accuracy/README.md` summarises validator false negatives/positives, scorer agreement, the “match” gap, and held-out H10 injection from existing evidence.

`docs/implementation/Implementation_Report.md` is the end-of-project implementation report (proposal alignment, architecture, tests, evaluation tables, ADR-11 conclusion, limitations).

`VALIDATION.md` (repository root) is the measured validation summary for tests, experiments 01–07, AI evaluation, gates, and reproduce commands.

`docs/implementation/defense_demo_checklist.md` is the defense sheet: stack readiness, weak-results numbers to own, and short Q&A answers.

`experiments/07_expert_baseline/` is the ADR-11 expert baseline procedure (AI vs template-only timing). `run_baseline.py` is a SIMULATED dry-run; `export_sessions.py` dumps `DraftingSession` rows. Business gate stays pending until a human examiner fills quality notes on real AI drafts.

`experiments/03_load_test/` runs concurrent generation creates through the proxy and the queue-full 503 check. Results CSVs and `README.md` hold the measured five-user, ten-user, and eleventh-job outcomes.

`experiments/04_restore_rollback/` runs host backup, restore with marker proof and RTO, then image rollback and roll-forward timing. Results under `results/` and `README.md` record the measured times.

`docs/final_report/` holds the course template (`Final_Project_Report_Template.docx`) and the filled final report as `.docx` and LibreOffice `.pdf`. The report's main body is 8 pages. The latest rebuild folds in Experiment 03 application P95, Experiment 08 stability and egress, and the GitHub Actions CI run.

`docs/final_report/build/` rebuilds the report from repository facts. `report_content.py` holds all report text and tables. `build_report.py` fills the template in place with python-docx. `figure1_as_built.py` draws Figure 1. `measure_pdf.py` converts the report to PDF and finds the TOC page numbers. `verify_report.py` checks that no placeholder or guidance text remains and that every caption is referenced.

`experiments/03_load_test/run_per_request_timing.py` is the additional 5-user run (run 2) with the same settings as `run_load_test.py`. It times every POST and every GET poll and writes `results/run4_5_users_per_request.csv` plus a summary, without touching the run 1 files.

`experiments/08_stability_and_egress/` is the 30-minute NFR-3 stability run and NFR-1 outbound-connection check. `setup_cases.py` creates four fictional cases from development findings FP-D01..D04. `run_stability.py` logs in once as `expert1`, submits 36 jobs at 50 s intervals under caffeinate, and records docker stats, health, and `lsof` egress in parallel. `post_checks.py` exports jobs from postgres, summarises memory/restarts/remotes, and tests public HTTPS from `web` and `worker`. `run_exp08.sh` turns `AI_DRAFTING_ENABLED` on for the run and restores the previous value afterwards.

`.github/workflows/ci.yml` runs lint (Ruff), pytest against Postgres and Redis service containers with coverage fail-under 80%, and Terraform fmt/validate. `.gitlab-ci.yml` is unchanged.
