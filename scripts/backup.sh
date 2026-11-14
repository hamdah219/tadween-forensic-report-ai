#!/usr/bin/env bash
# Host backup component: pg_dump -Fc for app + mlflow, restic for volume files.
# Does not change application code. Run from the repository root.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# Load secrets for restic / postgres user names without printing them.
set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a

BACKUP_ROOT="${BACKUP_ROOT:-$ROOT/backup_repo}"
STAGING="${BACKUP_STAGING:-$ROOT/backup_staging}"
DUMP_DIR="$STAGING/pg_dumps"
VOL_DIR="$STAGING/volumes"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG_DIR="$ROOT/logs"
mkdir -p "$DUMP_DIR" "$VOL_DIR/pdf_exports" "$VOL_DIR/mlflow_artifacts" "$LOG_DIR" "$BACKUP_ROOT"

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$LOG_DIR/backup.log"; }

export RESTIC_REPOSITORY="$BACKUP_ROOT"
export RESTIC_PASSWORD="${RESTIC_PASSWORD:-$DJANGO_SECRET_KEY}"

if ! restic snapshots >/dev/null 2>&1; then
  log "Initializing restic repository at $BACKUP_ROOT"
  restic init
fi

log "pg_dump app"
docker compose exec -T postgres pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB" >"$DUMP_DIR/app_${STAMP}.dump"
# Keep a stable name for the latest dump used by restore tests.
cp "$DUMP_DIR/app_${STAMP}.dump" "$DUMP_DIR/app_latest.dump"

log "pg_dump mlflow"
docker compose exec -T postgres pg_dump -Fc -U "$MLFLOW_DB_USER" "$MLFLOW_DB_NAME" >"$DUMP_DIR/mlflow_${STAMP}.dump"
cp "$DUMP_DIR/mlflow_${STAMP}.dump" "$DUMP_DIR/mlflow_latest.dump"

log "Copy pdf_exports volume"
docker run --rm \
  -v tadween_pdf_exports:/from:ro \
  -v "$VOL_DIR/pdf_exports":/to \
  alpine:3.20 sh -c 'rm -rf /to/* /to/.[!.]* 2>/dev/null; cp -a /from/. /to/ 2>/dev/null || true'

log "Copy mlflow_artifacts volume"
docker run --rm \
  -v tadween_mlflow_artifacts:/from:ro \
  -v "$VOL_DIR/mlflow_artifacts":/to \
  alpine:3.20 sh -c 'rm -rf /to/* /to/.[!.]* 2>/dev/null; cp -a /from/. /to/ 2>/dev/null || true'

log "restic backup"
restic backup "$DUMP_DIR" "$VOL_DIR" --tag "tadween-backup" --tag "$STAMP"
restic snapshots --json >"$LOG_DIR/backup_snapshots_${STAMP}.json"
log "Backup finished stamp=$STAMP"
echo "$STAMP"
