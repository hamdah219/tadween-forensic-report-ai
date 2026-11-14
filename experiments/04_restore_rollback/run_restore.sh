#!/usr/bin/env bash
# Experiment 04 — backup, restore proof, measured RTO.
# Does not change application code. Run from repository root.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
EXP="$(cd "$(dirname "$0")" && pwd)"
RESULTS="$EXP/results"
mkdir -p "$RESULTS"

set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a

export RESTIC_REPOSITORY="${BACKUP_ROOT:-$ROOT/backup_repo}"
export RESTIC_PASSWORD="${RESTIC_PASSWORD:-$DJANGO_SECRET_KEY}"
STAGING="${BACKUP_STAGING:-$ROOT/backup_staging}"
RESTORE_STAGING="$RESULTS/restore_staging"
MARKER_CASE="FP-EXP04-RESTORE-MARKER"

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$RESULTS/restore.log"; }

log "=== 1) Run backup ==="
/usr/bin/time -p bash "$ROOT/scripts/backup.sh" | tee "$RESULTS/backup_run.txt"
restic snapshots --json >"$RESULTS/restic_snapshots.json"

log "=== 2) Create post-backup marker record ==="
docker compose exec -T web python manage.py shell <<'PY' | tee "$RESULTS/marker_create.txt"
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.accounts.models import Section
from apps.cases.models import Case
User = get_user_model()
section, _ = Section.objects.get_or_create(name="Fingerprints")
expert = User.objects.filter(username="expert1").first()
case, created = Case.objects.get_or_create(
    case_number="FP-EXP04-RESTORE-MARKER",
    defaults={
        "section": section,
        "report_type": "fingerprint",
        "assigned_expert": expert,
        "status": Case.Status.OPEN,
        "created_at": timezone.now(),
    },
)
print("marker", case.case_number, case.id, "created" if created else "exists")
PY

log "Confirm marker exists before restore"
docker compose exec -T web python manage.py shell -c \
  "from apps.cases.models import Case; print(Case.objects.filter(case_number='$MARKER_CASE').exists())" \
  | tee "$RESULTS/marker_before_restore.txt"

log "=== 3) Stop web and worker; restore DB + volumes ==="
RESTORE_START=$(python3 -c 'import time; print(time.time())')

docker compose stop web worker

# Restore database dumps from staging (written by backup.sh).
log "pg_restore app"
docker compose exec -T postgres \
  pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  <"$STAGING/pg_dumps/app_latest.dump" \
  >"$RESULTS/pg_restore_app.txt" 2>&1 || true

log "pg_restore mlflow"
docker compose exec -T postgres \
  pg_restore --clean --if-exists --no-owner -U "$MLFLOW_DB_USER" -d "$MLFLOW_DB_NAME" \
  <"$STAGING/pg_dumps/mlflow_latest.dump" \
  >"$RESULTS/pg_restore_mlflow.txt" 2>&1 || true

# Restore volume files via restic → staging → docker volumes.
rm -rf "$RESTORE_STAGING"
mkdir -p "$RESTORE_STAGING"
log "restic restore latest"
restic restore latest --target "$RESTORE_STAGING" >"$RESULTS/restic_restore.txt" 2>&1

# Locate restored volume trees (path depends on absolute staging path in snapshot).
PDF_SRC=$(find "$RESTORE_STAGING" -type d -path '*/volumes/pdf_exports' | head -1)
ART_SRC=$(find "$RESTORE_STAGING" -type d -path '*/volumes/mlflow_artifacts' | head -1)
log "pdf_src=$PDF_SRC art_src=$ART_SRC"

if [[ -n "$PDF_SRC" ]]; then
  docker run --rm \
    -v tadween_pdf_exports:/to \
    -v "$PDF_SRC":/from:ro \
    alpine:3.20 sh -c 'rm -rf /to/* /to/.[!.]* 2>/dev/null; cp -a /from/. /to/ 2>/dev/null || true'
fi
if [[ -n "$ART_SRC" ]]; then
  docker run --rm \
    -v tadween_mlflow_artifacts:/to \
    -v "$ART_SRC":/from:ro \
    alpine:3.20 sh -c 'rm -rf /to/* /to/.[!.]* 2>/dev/null; cp -a /from/. /to/ 2>/dev/null || true'
fi

log "Start web and worker"
docker compose start web worker
# Wait for healthy
for i in $(seq 1 60); do
  code=$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/health || true)
  if [[ "$code" == "200" ]]; then
    break
  fi
  sleep 2
done
curl -sk -o /dev/null -w 'health %{http_code}\n' https://localhost/health | tee "$RESULTS/health_after_restore.txt"

RESTORE_END=$(python3 -c 'import time; print(time.time())')
python3 - <<PY | tee "$RESULTS/rto_seconds.txt"
start = float("$RESTORE_START")
end = float("$RESTORE_END")
print(round(end - start, 3))
PY

log "=== 4) Confirm marker is gone ==="
docker compose exec -T web python manage.py shell -c \
  "from apps.cases.models import Case; print(Case.objects.filter(case_number='$MARKER_CASE').exists())" \
  | tee "$RESULTS/marker_after_restore.txt"

log "Restore experiment finished"
