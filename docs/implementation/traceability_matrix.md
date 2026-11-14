# Proposal-to-Implementation matrix

Sources: `docs/architecture/Architecture_Deliverable.md`, `docs/architecture/decisions_locked.md`, `docs/implementation/deviations.md`, `docs/implementation/code_map.md`, `experiments/*/README.md` and `results/`, `evaluator/out/`, `releases/evidence-v1.0.0.json`.

Status values: Completed / Partially completed / Modified / Not implemented.

| Proposed item | Status | Evidence | Justification |
|---|---|---|---|
| FR1 Login; check role, section, case | Completed | `app/apps/accounts/`; `app/tests/test_auth_permissions.py`; Experiment 05 login rate-limit (`experiments/05_full_stack/`) | Session login through `proxy`; permissions gate case pages and API. |
| FR2 Enter findings; flag missing inputs | Completed | `app/apps/findings/`; `app/tests/test_findings.py` | Structured findings form and validation; immutable revisions. |
| FR3 Generate labelled draft from template and findings | Completed | `app/apps/generation/`; Experiment 02; evaluator pipeline | Celery job → `worker` → native `ollama`; draft stored with labels. |
| FR4 Check structure/references; edit beside findings | Completed | `app/apps/generation/output_validator.py`; review UI; `app/tests/test_output_validator.py` | Validators V1–V9; findings beside draft; edit/reject/regenerate path. |
| FR5 Version inputs and reports; never overwrite approved | Completed | `app/tests/test_models.py`; append-only triggers | Input revisions and report versions are immutable; approved versions not overwritten. |
| FR6 Different supervisor approves; no self-approval | Completed | `app/apps/approval/`; `app/tests/test_review_approval_export.py` | Self-approval blocked in DB and services. |
| FR7 Export approved PDF only | Completed | WeasyPrint export; `app/tests/test_review_approval_export.py` | PDF only after approval into `pdf_exports`. |
| FR8 Queued/failed status; keep work; manual drafting | Completed | Job poll API; template-only path; Experiment 02 T4/T5 | Status in `postgres`; template-only and manual drafting available when AI fails. |
| FR9 Versioned forms/templates per report type | Partially completed | `templates/fingerprint/`; `load_templates`; `templates/schema.json` | Fingerprint templates v1/v2 are versioned in Git and loaded to DB. Other report types are not present under `templates/`. |
| NFR1 Privacy/security (no case data outbound) | Partially completed | Local-only Ollama; Compose networks; fictional seed data | Design and prototype keep case data local. Formal outbound-traffic capture is not recorded as a completed measurement file. |
| NFR2 Performance (5/10 users; P95; gen P90) | Partially completed | Experiment 01 (`experiments/01_ollama_smoke_test/results/`); Experiment 03 run1 (`experiments/03_load_test/results/run1_5_users.csv`); held-out P90 in `evaluator/out/heldout/` | Single-request times and held-out P90 (5.309 s) are measured. Experiment 03 has a measured 5-user run; 10-user and full summary are not finished in `results/`. |
| NFR3 Reliability (concurrency 1; queue 10; health) | Partially completed | `decisions_locked.md`; `create_generation_job` queue_full; Experiment 05 health | Worker concurrency 1 and queue limit 10 are implemented. Experiment 05 shows healthy stack. Experiment 03 queue_full run is not completed in `results/`. |
| NFR4 AI quality (support ≥95%; critical content) | Partially completed | `evaluator/out/heldout/`; `releases/evidence-v1.0.0.json`; `scorer_agreement.md` | Held-out and auto-scoring were run. Model gate failed (support 77.6% auto; case-level 20%). Expert baseline comparison not run. |
| NFR5 Traceability of drafts | Completed | Generation job fields; MLflow params; `code_commit` in evaluator | Jobs store model/seed; evaluator logs prompt, template, dataset, commit. |
| NFR6 Reproducibility from docs | Partially completed | Root `README.md`; Experiment READMEs | Setup steps are documented. Clean-machine setup by a second person is not recorded. |
| NFR7 Usability (≥80% unaided tasks) | Not implemented | — | No usability session results in the repository. |
| Retention (NFR1 related) | Partially completed | Fictional data only; audit append-only tests | Prototype uses fictional data. Formal 30-day log retention measurement is not recorded. |
| Component: proxy | Completed | `deploy/nginx/`; Experiment 05 T2 | HTTPS 443; HTTP 80→443; `/health` 200. |
| Component: web | Completed | Django/Gunicorn in Compose; Experiment 02/05 | Serves UI and API behind proxy on internal 8000. |
| Component: worker | Completed | Celery concurrency 1; metrics on 9808 | Processes jobs; exports Ollama metrics; writes `ollama_status`. |
| Component: redis | Completed | Compose `redis:7.4.11` | Broker and status key. |
| Component: postgres | Completed | Compose `postgres:17.11`; DBs `app` and `mlflow` | Application and MLflow databases. |
| Component: ollama | Completed | Native on Mac; Experiment 01 | Metal GPU; worker uses `host.docker.internal:11434`. |
| Component: mlflow | Completed | Compose service 127.0.0.1:5000; Experiment 05 T6; evaluator runs | Tracking for dev and held-out experiments. |
| Component: prometheus | Completed | Compose; Experiment 05 T3 | Scrapes web and worker. |
| Component: grafana | Completed | Compose 127.0.0.1:3000; Experiment 05 T5 | Provisioned dashboards; Ollama-down alert measured. |
| Component: evaluator | Completed | `evaluator/run_eval.py`; `evaluator/run_heldout.py`; `evaluator/out/` | Host CLI; not in casework path. |
| Component: backup | Partially completed | `scripts/backup.sh`; `decisions_locked.md` | Host backup script exists (`pg_dump -Fc` + restic). Measured restore RTO is not in `experiments/04_restore_rollback/results/`. |
| Terraform networks/volumes | Completed (Modified vs pure Compose) | `infra/terraform/`; `deviations.md` | Terraform creates networks/volumes; Compose runs services. |
| Evaluation design (dev + held-out, freeze, MLflow) | Completed | `data/eval_cases/fingerprint/v1/`; `champion.md`; `evaluator/out/heldout/`; evidence file | 4 dev + 10 held-out cases; champion frozen; held-out logged to `tadween-heldout`. |
| Baseline comparison (experts AI vs template-only time) | Not implemented | `releases/evidence-v1.0.0.json` (`business: pending`); held-out report | Designed and instrumented (template-only path, gates). Expert baseline comparison was not run. |
| Other report types (digital evidence, questioned documents, forensic engineering demos) | Not implemented | Only `templates/fingerprint/` exists | Proposal should-have. No template files or demo cases for those types in the repo. |
| Arabic / bilingual drafting | Not implemented | Proposal § English-only; architecture out-of-scope list | Out of scope for this prototype. English only. |
| Production Ubuntu + NVIDIA target | Not implemented | `decisions_locked.md` | Described; not built. Prototype is the Mac + Docker Compose stack. |
