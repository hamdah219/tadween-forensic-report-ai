# Code map

This file explains the implementation skeleton. Each entry is one or two plain sentences.

## Project root

`pyproject.toml` lists the Python packages and their locked versions. It also configures Ruff and pytest.

`uv.lock` pins every installed package, including the libraries those packages need. Docker installs from this file so the image matches the lock.

`.python-version` tells uv to use Python 3.12.14.

`Dockerfile` builds one image for `web`, `worker`, and `migrate`. It installs Pango, HarfBuzz, and the Liberation fonts, then checks that WeasyPrint can import.

`docker-compose.yml` starts the development stack: `postgres`, `redis`, `migrate`, `web`, and `worker`. Networks and volumes are `external: true` and come from Terraform. `web` is not published on the host. `worker` is the only service on `host_access`.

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

`app/tadween/urls.py` routes `GET /health` to the health view. API routes are not here yet.

`app/tadween/health.py` checks the database and redis. It returns JSON. A failure is logged and the response is HTTP 503.

`app/tadween/settings/__init__.py` marks the settings folder as a Python package.

`app/tadween/settings/env.py` reads the required environment variables. It turns `DATABASE_URL` into the PostgreSQL setting, including the 10 second statement timeout.

`app/tadween/settings/base.py` holds the shared Django settings. Session cookies are Secure, HttpOnly, and SameSite=Lax, and the session ends after 30 minutes idle.

`app/tadween/settings/dev.py` is the settings module used by Docker Compose. It uses the shared settings.

`app/tadween/settings/test.py` is the settings module used by pytest. It uses SQLite in memory so the tests do not need Docker.

`app/templates/.gitkeep` keeps the empty templates folder in Git. Django will load page templates from here.

`app/static/.gitkeep` keeps the empty static folder in Git. CSS and scripts will live here.

`app/tests/__init__.py` marks the test folder as a Python package.

`app/tests/test_health.py` checks that `GET /health` returns 200 when the database answers. The redis ping in this test is marked SIMULATED.

`app/apps/__init__.py` marks the Django apps folder as a Python package.

Each app below has an empty `__init__.py` so Python can import it, and an `apps.py` that names the app. There is no other code in these apps yet.

`app/apps/accounts/apps.py` will handle login, roles, section, and case permissions.

`app/apps/cases/apps.py` will handle case records and assignment.

`app/apps/findings/apps.py` will handle structured findings, evidence IDs, conclusions, and limitations.

`app/apps/report_templates/apps.py` will handle versioned forms and templates for each report type.

`app/apps/generation/apps.py` will create and poll generation jobs.

`app/apps/review/apps.py` will show findings beside the draft, and will edit, reject, or regenerate.

`app/apps/approval/apps.py` will let a different supervisor approve one exact version.

`app/apps/export/apps.py` will build the approved PDF with WeasyPrint.

`app/apps/audit/apps.py` will keep the append-only history of inputs, edits, and approvals.

`app/apps/api/apps.py` will hold the Django REST Framework routes under `/api/v1`.
