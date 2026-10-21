# G. DevOps, MLOps, and lifecycle

This section follows `docs/architecture/decisions_locked.md` and Sections A–F. The software release path is separate from the model path.

## Part 1 — DevOps: software release

### 1. Source control

The prototype remote is a private project on GitLab.com. The production target uses an internal GitLab server.

The branch flow is GitHub flow, using GitLab merge requests.

One branch per feature or fix → a merge request → one review → green CI → merge.

`main` is protected. Direct pushes to `main` are rejected. Releases are Git tags. The first release tag is `v1.0.0`.

Development uses Cursor. AI-generated code is reviewed, linted, and tested like any other code before merge.

### 2. CI pipeline

The file is `.gitlab-ci.yml`. Prototype CI runs on GitLab.com. The runner cannot reach `ollama` on the Mac. Tests use simulated AI responses. A real-model run is done on the Mac and logged to `mlflow`.

| Stage | Tool | What it checks | Fails when |
|---|---|---|---|
| lint | Ruff | Python style and common errors. | Ruff reports a problem. |
| test | pytest, pytest-cov | Unit tests, with simulated AI responses. Simulated cases include timeout and invalid output. | Coverage is below 80%, or any critical test fails. |
| security | pip-audit, gitleaks | Known vulnerable packages, and secrets committed by mistake. | pip-audit finds a vulnerable package, or gitleaks finds a secret. |
| config check | JSON Schema validation | `prompts/*/schema.json`, template files, and the release manifest. | A file does not match its schema. |
| evaluation evidence | Merge-request check | A change under `prompts/`, `templates/`, `OLLAMA_MODEL`, or `data/eval_cases/`. | The change has no evaluation evidence file (`releases/evidence-<version>.json`, defined in Part 2) showing an MLflow run ID and all quality gates passed. |
| build | Docker build | Builds the project image for `web` and `worker`. Tags it with the commit SHA. Pushes it to the GitLab Container Registry. A release tag also tags the image `v1.0.0`. | The build fails. |

Held-out cases are not used to tune the prompt or the model. The GitLab.com job does not call `ollama`.

### 3. Build artifacts

| Artifact | Produced by | Stored in | Versioned by |
|---|---|---|---|
| Project image | The build stage. | GitLab Container Registry. | The commit SHA. A release tag also applies `v1.0.0`. |
| Coverage report | pytest-cov. | The CI job artifacts. | The pipeline for that commit. |
| Test report | pytest. | The CI job artifacts. | The pipeline for that commit. |
| Release manifest | Written in the release merge request from the approved versions and the evaluation evidence file. The config check validates it. | Git. | The manifest version and the Git tag. |
| Evaluation evidence file | The local evaluation on the Mac. | Git, at `releases/evidence-<version>.json`. | The version in the file name. |

### 4. Environment management

`uv.lock` pins the Python packages. `docker-compose.yml` pins the image tags. Each environment has its own `.env`: development, testing, and the production target. `.env` is never committed. The same image runs in every environment. Only `.env` changes.

### 5. Database migrations

Every migration stays compatible with the previous release. New columns are added first. Old columns are removed only in a later release. Rolling back the application does not break the database.

## Part 2 — MLOps: AI behaviour lifecycle

### 1. Why this path is separate

DevOps releases code. MLOps here controls behaviour-changing configuration: the model, prompt, template, phrase lists, and evaluation dataset. That configuration can change draft quality even when no code changes, so every such change must be evaluated.

### 2. Versioned items

| Item | Where | Version identifier |
|---|---|---|
| Model | `ollama` on the Mac. | Ollama tag plus ID. Default: `mistral:7b-instruct-v0.3-q4_K_M`, ID `6577803aa9a0`. |
| Prompt | Git. | `prompts/fingerprint/vN`. |
| Template and phrase lists | Git, at `templates/<report_type>/vN.json`. `load_templates` loads them into `template_version` during release. Those rows are read-only copies. The app has no screen to edit them. | `report_type` plus `version_no`. |
| Evaluation dataset | Git. | `data/eval_cases/fingerprint/v1`, Git tag `dataset-v1`. |
| Ollama runtime | Native Ollama on the prototype. | `0.40.6`. |
| Release manifest | Git. | `releases/manifest-<version>.json`. |

### 3. Release manifest

This JSON is fictional. It is not a measured release.

```json
{
  "app_version": "v1.0.0",
  "image_tag": "v1.0.0",
  "model_tag": "mistral:7b-instruct-v0.3-q4_K_M",
  "model_id": "6577803aa9a0",
  "prompt_version": "prompts/fingerprint/v1",
  "template_version": "fingerprint:1",
  "dataset_version": "dataset-v1",
  "ollama_version": "0.40.6",
  "mlflow_run_id": "run_example_001",
  "gate_results": {
    "data": "passed",
    "model": "passed",
    "fairness_safety": "passed",
    "system": "passed",
    "business": "reported"
  },
  "approved_by": "example-system-owner",
  "reviewed_by": "example-supervisor"
}
```

### 4. Experiment tracking

`evaluator` writes each comparison to `mlflow`. Seeds are 1, 2, and 3. Real case data is never logged.

| Record | What is stored |
|---|---|
| Parameters | Model, prompt, template, and dataset versions. Code commit. Temperature. Seed. Hardware. Reason for the change. |
| Metrics | Factual support, omissions, critical errors, readability, generation time, memory, case-level pass rate, and generation-level pass rate. |
| Artifacts | Fictional outputs, scores, charts, and the release manifest. |
| Decision | Accepted or rejected, with expert comments. |

### 5. Evaluation evidence

`evaluator` runs on the Mac. It logs the run to `mlflow`. It exports `releases/evidence-<version>.json`. The file contains the MLflow run ID and each gate result. The file is committed in the merge request. CI checks that file. The GitLab.com runner cannot reach `ollama` or `mlflow`.

### 6. Quality gates

The 95% support figure and the 120 s P90 figure are targets. They are not measured yet.

| Gate | Check | Blocks release if |
|---|---|---|
| Data | Required fields and valid references. | A required field is missing, or a reference is not valid. |
| Model | Claims supported, and critical content at case level. | Fewer than 95% of claims are supported, or any case has a critical error. |
| Fairness and safety | Wording, and prompt-injection tests. | The wording is biased, or a prompt injection succeeds. |
| System | Generation time and memory. | P90 generation time is over 120 s, or the run is out of memory. |
| Business | Total drafting, correction, and approval time against template-only drafting. | It does not block. The result is reported to the system owner for the decision. |

### 7. Release approval

The system owner approves the release in the merge request. GitLab CI has a manual job named `approve-release`. A supervisor reviews sample drafts before any new model, prompt, or template goes live.

### 8. Monitoring after release

| Area | What is watched | Where |
|---|---|---|
| System | Availability, errors, latency, and the queue. | `prometheus` and `grafana`. |
| AI | Expert corrections and quality flags. | Application rows. |
| Data | Drift in input length and in the report mix. | Application rows. |

The thresholds are in Section H.

### 9. Rollback

Rollback redeploys the previous release manifest. That restore uses the previous image tag, model, `prompt_version`, and `template_version`. Case rows and audit rows stay. Migrations are backward compatible, so the older application still runs on the current database. The previous model stays in `ollama` (no `ollama rm`) until the next release has been stable for one week (Estimated period). One rollback demonstration is required on the prototype. It has not been run.

### 10. Lifecycle

```mermaid
flowchart TD
  subgraph devops ["DevOps: software release"]
    branch[Feature branch]
    mr[Merge request]
    behave{Behaviour change?}
    ci["CI: lint, test, security, config, evidence, build"]
    review[Review]
    mainNode[main]
    manifest[Release manifest]
    owner["Owner approval, approve-release"]
    tag[Git tag]
    deploy[docker compose deploy]
    monitor[Monitor]
    alert{Alert?}
    rollback[Previous release manifest]
  end

  subgraph mlops ["MLOps: AI behaviour"]
    evaluator[evaluator on the Mac]
    mlflow[mlflow]
    gates[Quality gates]
    evidence[Evidence file]
  end

  branch -->|git push, HTTPS| mr
  mr -->|GitLab CI| ci
  mr -->|behaviour check| behave
  behave -->|yes, host CLI| evaluator
  behave -->|no| ci
  evaluator -->|MLflow REST 127.0.0.1:5000| mlflow
  mlflow -->|run metrics| gates
  gates -->|file write| evidence
  gates -->|fail, fix and retry| branch
  evidence -->|git commit| mr
  ci -->|merge request| review
  ci -->|fail| branch
  review -->|git merge| mainNode
  mainNode -->|git file| manifest
  manifest -->|GitLab manual job| owner
  owner -->|git tag| tag
  tag -->|docker compose| deploy
  deploy -->|Prometheus scrape| monitor
  monitor -->|Grafana alert| alert
  alert -->|yes, docker compose| rollback
  alert -->|no| monitor
  rollback -->|docker compose up previous tag| deploy
```
