# Deviations

The architecture documents stay the design. This file records where the code differs, and why.

| Date | What changed | Reason |
|---|---|---|
| 2026-11-11 | `.env.example` has placeholder values. Section F says the example has names only, with no values. | The skeleton needs a file that can be copied to `.env` and start Compose. Secrets are `change-me`. They are not real credentials. |
| 2026-11-11 | pytest uses SQLite in memory. The running application uses PostgreSQL through `DATABASE_URL`. | pytest runs before Docker. It must pass without `postgres` and `redis`. The redis ping in `app/tests/test_health.py` is marked SIMULATED. |
| 2026-11-11 | `kombu` is pinned to 5.6.2 in `pyproject.toml`. | `kombu` 5.7.0 imports `packaging` but does not declare that dependency, so the worker image crashed. Experiment 02 installed `kombu` 5.6.2, which declares `packaging`. Celery stays 5.6.3. |
