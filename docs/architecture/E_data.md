# E. Data and storage

This section follows `docs/architecture/decisions_locked.md` and Sections A–D. The operational tables live in database `app` on `postgres`.

## Part 1 — Logical model

`auth_user` is Django's user table. Its primary key is `bigint`. This model does not redefine it. `examiner_notes` over 14,413 characters is rejected before a revision is stored.

### 1. Tables

#### section

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| name | text | | NOT NULL, UNIQUE |

#### user_role

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| user_id | bigint | FK | NOT NULL, references `auth_user` |
| section_id | bigint | FK | NOT NULL, references `section` |
| role | text | | NOT NULL, CHECK `expert`, `supervisor`, or `admin` |

One user has one role in a section. The unique key is `(user_id, section_id)`.

#### case

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | uuid | PK | |
| case_number | text | | NOT NULL, UNIQUE |
| section_id | bigint | FK | NOT NULL, references `section` |
| report_type | text | | NOT NULL |
| assigned_expert_id | bigint | FK | NOT NULL, references `auth_user` |
| status | text | | NOT NULL, CHECK `open`, `report_submitted`, `approved`, or `closed` |
| created_at | timestamptz | | NOT NULL |

#### template_version

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_type | text | | NOT NULL |
| version_no | integer | | NOT NULL |
| form_schema | jsonb | | NOT NULL |
| section_list | jsonb | | NOT NULL |
| conclusion_phrases | jsonb | | NOT NULL |
| prompt_version | text | | NOT NULL |
| status | text | | NOT NULL, CHECK `active` or `retired` |

`section_list` holds the report headings. It is not the `section` table. The unique key is `(report_type, version_no)`.

`conclusion_phrases` holds the suitability phrases, the three categories with their phrases, the inconclusive reasons, and the prohibited-phrase list. The source is `docs/reference/fingerprint_template_v1.md`.

#### input_revision

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| revision_no | integer | | NOT NULL |
| findings | jsonb | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

`findings` holds evidence items, findings, suitability, `conclusion_category` when a latent is of value, limitations, and `examiner_notes` (text). A latent of no value has no conclusion. The 14,413-character limit applies to `examiner_notes`. The unique key is `(case_id, revision_no)`. A row is never updated. A new edit inserts a new revision.

#### generation_job

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | uuid | PK | |
| case_id | uuid | FK | NOT NULL, references `case` |
| input_revision_id | bigint | FK | NOT NULL, references `input_revision` |
| template_version_id | bigint | FK | NOT NULL, references `template_version` |
| requested_by | bigint | FK | NOT NULL, references `auth_user` |
| idempotency_key | uuid | | NOT NULL |
| request_hash | text | | NOT NULL |
| idempotency_expires_at | timestamptz | | NOT NULL |
| status | text | | NOT NULL, CHECK `queued`, `processing`, `completed`, `failed`, or `superseded` |
| error_code | text | | NULL until a failure |
| model | text | | NULL until the call |
| prompt_version | text | | NULL until the call |
| seed | integer | | NULL until the call |
| prompt_eval_count | integer | | NULL until the response |
| eval_count | integer | | NULL until the response |
| total_duration_ms | integer | | NULL until the response |
| created_at | timestamptz | | NOT NULL |
| started_at | timestamptz | | NULL until processing starts |
| finished_at | timestamptz | | NULL until the job ends |

The unique key is `(requested_by, idempotency_key)`. `idempotency_expires_at` is 24 hours after `created_at`. After `idempotency_expires_at`, the key is ignored. A request with a new key creates a new job. No cleanup job is needed.

#### report_version

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| version_no | integer | | NOT NULL |
| source | text | | NOT NULL, CHECK `ai_draft`, `template_only`, or `manual` |
| generation_job_id | uuid | FK | NULL, references `generation_job`, UNIQUE |
| input_revision_id | bigint | FK | NOT NULL, references `input_revision` |
| template_version_id | bigint | FK | NOT NULL, references `template_version` |
| sections | jsonb | | NOT NULL |
| state | text | | NOT NULL, CHECK `draft`, `submitted`, `approved`, or `exported` |
| content_hash | text | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

The unique key is `(case_id, version_no)`. `sections` holds heading, text, and `source_references`. One job creates at most one version. Template-only and manual versions have no job.

#### approval

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_version_id | bigint | FK | NOT NULL, UNIQUE, references `report_version` |
| approver_id | bigint | FK | NOT NULL, references `auth_user` |
| decision | text | | NOT NULL, CHECK `approved` or `changes_requested` |
| comment | text | | NULL |
| decided_at | timestamptz | | NOT NULL |

`approver_id` must differ from `report_version.created_by`.

#### pdf_export

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| report_version_id | bigint | FK | NOT NULL, references `report_version` |
| file_path | text | | NOT NULL, path in the `pdf_exports` volume |
| sha256 | text | | NOT NULL |
| created_by | bigint | FK | NOT NULL, references `auth_user` |
| created_at | timestamptz | | NOT NULL |

#### drafting_session

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigint | PK | identity |
| case_id | uuid | FK | NOT NULL, references `case` |
| method | text | | NOT NULL, CHECK `ai` or `template_only` |
| expert_id | bigint | FK | NOT NULL, references `auth_user` |
| opened_at | timestamptz | | NOT NULL |
| submitted_at | timestamptz | | NULL until submit |
| approved_at | timestamptz | | NULL until approval |
| edit_count | integer | | NOT NULL, default 0 |
| change_request_count | integer | | NOT NULL, default 0 |

This table supports the baseline comparison.

#### audit_event

| Column | Type | Key | Constraints |
|---|---|---|---|
| id | bigserial | PK | |
| case_id | uuid | FK | NOT NULL, references `case` |
| actor_id | bigint | FK | NOT NULL, references `auth_user` |
| action | text | | NOT NULL |
| object_type | text | | NOT NULL |
| object_id | text | | NOT NULL |
| details | jsonb | | NOT NULL |
| created_at | timestamptz | | NOT NULL |

Rows are append-only.

### 2. Indexes

| Index | Columns | Purpose |
|---|---|---|
| `generation_job` `(created_at)` WHERE `status` = `'queued'` | created_at | Partial index used for the queue limit of 10. |
| `generation_job` `(case_id)` | case_id | List jobs for one case. |
| `report_version` `(case_id, version_no)` | case_id, version_no | Supplied by the unique constraint. |
| `audit_event` `(case_id, created_at)` | case_id, created_at | Read one case history in time order. |
| `input_revision` `(case_id, revision_no)` | case_id, revision_no | Supplied by the unique constraint. |

### 3. Integrity rules

An approved `report_version` row is never updated. In the prototype it is also never deleted.

`audit_event` allows INSERT only. The application database user has no UPDATE or DELETE on it.

The self-approval rule is checked in `web`. A database trigger rejects an `approval` whose `approver_id` equals `report_version.created_by`. A CHECK on `approval` alone cannot see `created_by`.

### 4. Transaction boundaries

- Create job: `web` takes an advisory lock, counts waiting jobs, and inserts the job in one transaction. The Celery task is sent only after commit.
- Save result: `worker` writes the draft only while the job is `processing` and the revision is still latest. Otherwise it sets `superseded` and overwrites nothing.
- Approve: `web` writes the approval, the state change, and the audit row in one transaction.
- Export: `web` writes the PDF to a temporary file, renames it into `pdf_exports`, then inserts the `pdf_export` row and the audit row in one transaction.

### 5. Logical data model

```mermaid
erDiagram
  auth_user ||--o{ user_role : "user FK, SQL"
  section ||--o{ user_role : "section FK, SQL"
  section ||--o{ case : "section FK, SQL"
  auth_user ||--o{ case : "assigned expert FK, SQL"
  case ||--o{ input_revision : "case FK, SQL"
  auth_user ||--o{ input_revision : "created_by FK, SQL"
  case ||--o{ generation_job : "case FK, SQL"
  input_revision ||--o{ generation_job : "revision FK, SQL"
  template_version ||--o{ generation_job : "template FK, SQL"
  auth_user ||--o{ generation_job : "requested_by FK, SQL"
  case ||--o{ report_version : "case FK, SQL"
  generation_job |o--o| report_version : "job FK, SQL"
  input_revision ||--o{ report_version : "revision FK, SQL"
  template_version ||--o{ report_version : "template FK, SQL"
  auth_user ||--o{ report_version : "created_by FK, SQL"
  report_version ||--o| approval : "version FK, SQL"
  auth_user ||--o{ approval : "approver FK, SQL"
  report_version ||--o{ pdf_export : "version FK, SQL"
  auth_user ||--o{ pdf_export : "created_by FK, SQL"
  case ||--o{ drafting_session : "case FK, SQL"
  auth_user ||--o{ drafting_session : "expert FK, SQL"
  case ||--o{ audit_event : "case FK, SQL"
  auth_user ||--o{ audit_event : "actor FK, SQL"
```

## Part 2 — Flow, artifacts, and retention

### 1. Data flow

Casework stays in database `app`. Evaluation stays in Git and in database `mlflow`. Backup copies both. CID does not log in. The approved PDF is handed over outside the system.

```mermaid
flowchart TD
  expert[Expert]
  web[web]
  revision["input_revision in database app"]
  worker[worker]
  pseudo[Pseudonymize]
  ollama[ollama]
  validate[Validate]
  restore[Restore placeholders]
  version[report_version]
  review["Expert review and edit"]
  approval[approval]
  exportNode[export]
  pdf[pdf_exports]
  cid[CID investigator]
  gitCases["Git data/eval_cases"]
  evaluator[evaluator]
  mlflow[mlflow]
  mlflowDb["database mlflow"]
  artifacts[mlflow_artifacts]
  pg[postgres]
  backup[backup]
  backupRepo[backup_repo]

  expert -->|HTTPS| web
  web -->|SQL| revision
  revision -->|SQL| worker
  worker -->|function call| pseudo
  pseudo -->|HTTP REST| ollama
  ollama -->|HTTP REST response| worker
  worker -->|function call| validate
  validate -->|function call| restore
  restore -->|SQL| version
  version -->|SQL| review
  review -->|SQL| approval
  approval -->|SQL| exportNode
  exportNode -->|file| pdf
  pdf -.->|file, authorized delivery| cid

  gitCases -->|file| evaluator
  evaluator -->|HTTP REST| ollama
  ollama -->|HTTP REST| evaluator
  evaluator -->|MLflow REST| mlflow
  mlflow -->|SQL| mlflowDb
  mlflow -->|file| artifacts

  pg -->|"pg_dump -Fc, SQL"| backup
  pdf -->|restic, file read| backup
  artifacts -->|restic, file read| backup
  backup -->|restic, encrypted file write| backupRepo
```

### 2. Artifact separation

| Artifact type | What it is | Where stored | Versioned how |
|---|---|---|---|
| Raw | Expert-entered findings. | `input_revision` in database `app`. | New edits insert a new `revision_no`. Rows are not updated. |
| Processed | Pseudonymized prompt. | Not stored in `app`. The draft stores `prompt_version` and token counts only. | `prompt_version` points at the Git prompt. |
| Training | None. The project does not train or fine-tune a model. | None. | None. |
| Evaluation | Fictional cases and comparison runs. | Git at `data/eval_cases/fingerprint/v1/`, with `dev/` and `heldout/`. Each case is one JSON file: category, findings, reference report, and critical checklist. Runs and charts are in `mlflow` and `mlflow_artifacts`. | Git history for the case files. MLflow run id for each comparison. |
| Output | Draft and approved report text, and the PDF. | `report_version` in database `app`. PDF files in `pdf_exports`. | `version_no` on `report_version`. A new edit is a new version. |

There are 4 development cases and 8 held-out cases. Held-out cases are not used during prompt or model tuning.

### 3. Data sources and validation

| Source | Where it comes from | Check |
|---|---|---|
| Findings | The expert form in `web`. | Field validation. `examiner_notes` over 14,413 characters is rejected. It is not cut. |
| Templates | `template_version` rows. | `report_type` plus `version_no` is unique. Only `active` versions are used for new drafts. |
| Evaluation cases | Git, under `data/eval_cases/fingerprint/v1/`. | `evaluator` reads the JSON files. It does not read casework rows. |

### 4. Retention and deletion

| Item | Rule | Status |
|---|---|---|
| Prototype case data | Fictional data only. | Locked. |
| Application logs | Kept 30 days. | Locked rule. Enforcement is to be measured. |
| Idempotency keys | Expire after 24 hours. | Locked. `idempotency_expires_at` stores the time. |
| Temporary export files | Deleted after export. | Locked. |
| Audit history and approved versions | Never deleted in the prototype. | Locked. |
| Restic snapshots | 7 daily and 4 weekly. | Estimated. To be confirmed. |
| Production records | Set by records policy. | Not set in this project. |

Any deletion is done by an administrator script. The script inserts an `audit_event` row.

### 5. Sensitive data handling

| Control | Rule |
|---|---|
| Before the model | Names, case numbers, and dates are replaced with placeholders. Evidence IDs stay. |
| Placeholder map (`[PERSON_1]` → real value) | Held only in `worker` memory during the job. Never stored in `postgres`, `redis`, logs, or MLflow. |
| `redis` | The Celery payload is `job_id` only. |
| Logs | Report contents are excluded. |
| `mlflow` | Fictional evaluation data only. |
| Disk | FileVault on the prototype. LUKS on the production target. |
| Network | TLS in transit. |
| Databases | Database `app` and database `mlflow` have separate users. |
