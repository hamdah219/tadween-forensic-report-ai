#!/usr/bin/env bash
# Create the mlflow database and user on postgres (idempotent).
set -euo pipefail
: "${POSTGRES_USER:?}"
: "${MLFLOW_DB_USER:?}"
: "${MLFLOW_DB_PASSWORD:?}"
: "${MLFLOW_DB_NAME:=mlflow}"

export PGPASSWORD="${POSTGRES_PASSWORD:-}"

psql -v ON_ERROR_STOP=1 -h "${POSTGRES_HOST:-postgres}" -U "$POSTGRES_USER" -d postgres <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${MLFLOW_DB_USER}') THEN
    CREATE ROLE ${MLFLOW_DB_USER} LOGIN PASSWORD '${MLFLOW_DB_PASSWORD}';
  ELSE
    ALTER ROLE ${MLFLOW_DB_USER} WITH PASSWORD '${MLFLOW_DB_PASSWORD}';
  END IF;
END
\$\$;
SELECT 'ok' WHERE EXISTS (SELECT FROM pg_database WHERE datname = '${MLFLOW_DB_NAME}')
UNION ALL
SELECT 'create';
SQL

EXISTS=$(psql -h "${POSTGRES_HOST:-postgres}" -U "$POSTGRES_USER" -d postgres -tAc \
  "SELECT 1 FROM pg_database WHERE datname='${MLFLOW_DB_NAME}'")
if [[ "$EXISTS" != "1" ]]; then
  psql -v ON_ERROR_STOP=1 -h "${POSTGRES_HOST:-postgres}" -U "$POSTGRES_USER" -d postgres \
    -c "CREATE DATABASE ${MLFLOW_DB_NAME} OWNER ${MLFLOW_DB_USER};"
fi
psql -v ON_ERROR_STOP=1 -h "${POSTGRES_HOST:-postgres}" -U "$POSTGRES_USER" -d "$MLFLOW_DB_NAME" \
  -c "GRANT ALL ON SCHEMA public TO ${MLFLOW_DB_USER};"
echo "mlflow database ready"
