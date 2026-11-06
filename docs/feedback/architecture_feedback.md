# Architecture feedback

Project: Tadween — AI-Assisted Forensic Report Generation and Review System.

Mark: 94/100.

The summary mark on the cover was 9.5/10. The rubric below sums to 94/100.

## Summary

The architecture is implementation-ready and follows Sections A–I. AI use is limited to narrative wording, with template-fixed conclusions, schema-constrained output, and a template-only fallback. The main gaps are load, recovery, and lifecycle evidence that is not yet measured.

## Rubric

| Criterion | Points | Mark |
|---|---|---|
| Requirements and architecture decisions | 10 | 9 |
| System architecture and component design | 15 | 15 |
| Interfaces, protocols and integration | 15 | 15 |
| AI/ML technical architecture | 15 | 14 |
| Data architecture and persistence | 10 | 10 |
| Deployment, infrastructure and scalability | 10 | 9 |
| DevOps/MLOps and lifecycle | 10 | 9 |
| Security, reliability and observability | 5 | 5 |
| Technical validation and feasibility evidence | 5 | 4 |
| Documentation, diagrams and consistency | 5 | 4 |
| Total | 100 | 94 |

## Action plan

| Feedback item | Planned action | Experiment or task | Status |
|---|---|---|---|
| Concurrency untested | Load test with 5 and 10 users (Locust). Record queue wait and the 11th-job 503. | Experiment 03 | Planned |
| Rollback and restore not exercised | Run one restore and one rollback. Time both. Turn RPO and RTO into measured values. | Experiment 04 | Planned |
| proxy, mlflow, prometheus, and grafana untested | Full Compose stack test with one alert firing (stop ollama, `ollama_up` = 0). | Experiment 05 | Planned |
| Validators without accuracy evidence and no prompt-injection cases | Measure false positives and false negatives on existing drafts. Add malicious `examiner_notes` cases to the evaluation set. | Experiment 06 | Planned |
| Validator count inconsistent | Number the checks V1–V9 in one table in Section D. Cite the nine validators V1–V9 (Section D) in every section. Failure codes stay the same. | V1–V9 numbering | Done |
| Presentation | One canonical PDF. Landscape or split diagrams. Diagram sources included. | Next submission | Next submission |
