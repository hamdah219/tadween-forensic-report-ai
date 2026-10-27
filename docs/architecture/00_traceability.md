# Proposal-to-architecture traceability

This table maps `docs/proposal_v2.md` to the locked decisions and Sections A–I.

| Proposal item | Architecture decision | Technical artifact | Change from proposal |
|---|---|---|---|
| Users and requirements (FR1–FR9, NFR1–NFR7) | Each requirement has a measurable target. | Section A tables. | Each FR and NFR now has a measurable target. |
| Hardware: a workstation with about 12 GB GPU | Prototype: MacBook Pro M4 Max, native Ollama. Production target: Ubuntu and one NVIDIA GPU. | Section F deployment diagram. ADR-04. | Changed. Docker on macOS cannot use the Apple GPU. |
| Two candidate models | Mistral and Qwen, with exact tags and IDs. Champion deferred. Mistral is the default. | Section D. Experiment 01. | Finalized. The champion is still chosen in MLflow. |
| Django backend | Django 5.2.18, Django REST Framework 3.18.3, Gunicorn 26.2.0. | ADR-01. | Versions pinned. |
| Browser interface | Django templates. No separate frontend. | ADR-08. | Decision added. |
| PostgreSQL | Database `app` schema, with transactions. | Section E ER diagram. | Tables defined. |
| Celery and Redis queue | Celery 5.6.3. Redis 7.4.11 with AOF. Job status in `postgres`. Queue limit 10. Advisory lock. Task sent on commit. | Sections C and E. ADR-06. ADR-07. | Queue limit 10, the advisory lock, and send-after-commit were added. |
| API contract for POST and GET jobs | Interfaces I1–I9, with schemas, errors, and idempotency. | Section C. | Schemas, error codes, and idempotency were added. |
| Input limit: reject oversized inputs | Reject `examiner_notes` over 14,413 characters. | ADR-10. Experiment 01. | Value set by measurement. The counted field is `examiner_notes`. |
| AI output checks | Six validators, placeholders, four conclusion review checks, and prohibited phrases. | Section D. | Expanded after Experiments 01 and 02. |
| Report types and wording | Suitability is in Results. Conclusions use source identification, source exclusion, or inconclusive. | `docs/reference/fingerprint_template_v1.md`. Sections D and E. | Changed. The proposal example used "insufficient detail for comparison" as a conclusion. The template follows DOJ ULTR categories. |
| Submitted proposal: 5 cases and 3 drafts (revised in proposal v2 after professor feedback) | 12 distinct cases. Results are reported at case level and generation level. | Sections D and G. | Changed after professor feedback. |
| Submitted proposal: optional user study | Mandatory. `drafting_session` records the times and edits. | Sections E and G. | Changed after professor feedback. |
| Docker Compose | Three networks: `frontend`, internal `backend`, and `host_access`. Pinned images, health checks, and a `migrate` service. | Section F. Experiment 02. | Network design confirmed by measurement. |
| MLflow | Self-hosted. Database `mlflow`. CI checks the evaluation evidence file. | Section G. | Database `mlflow` and the CI evidence check were added. |
| CI on GitLab | GitLab.com CI uses simulated AI responses. Real-model evaluation runs on the Mac. | Section G. | Added because the cloud runner cannot reach Ollama. |
| Monitoring with Prometheus and Grafana | Metrics and alert table. `ollama_status` and `ollama_retry_total`. | Section H. | Expanded after Experiment 02. |
| Scalability | One model instance. No parallelism. Capacity about 349 to about 1,860 jobs/hour, from measured job times. | Section F. | Calculated from measured job times. |
| Security and privacy | Session, CSRF, login rate limit, trust boundaries, placeholders, FileVault, and LUKS. | Section H. | Session, CSRF, the login rate limit, and disk encryption were specified. |
| Backup | `pg_dump -Fc` and restic into `backup_repo`, outside Docker. | Sections F and H. | `pg_dump -Fc` and restic into `backup_repo` were specified. |
| PDF export | WeasyPrint. Approved versions only. Volume `pdf_exports`. | Sections B, C (I4), and E. | WeasyPrint, approved versions only, and `pdf_exports` were specified. |
| HTTPS access | nginx `proxy`. TLS is self-signed on the prototype and the police CA in production. Ports 443 and 80. | Sections B, F, and H. | nginx, TLS, and ports 443 and 80 were specified. |
| Release and rollback | Quality gates, the `approve-release` job, a release manifest, and rollback to the previous manifest. | Section G. | Quality gates, the release manifest, and rollback were specified. |
| Justification of AI (Section 5 of the proposal) | AI limited to narrative wording, behind `AI_DRAFTING_ENABLED`, decided by the baseline comparison. | ADR-11. Section D responsibility map. | Clarified after reviewer question. |
| Architecture style | Modular monolith plus an async `worker`. | ADR-12. Section B boundaries table. | Added to align with Lecture 8. |
| English only | English only. | Section A. | No change. |
