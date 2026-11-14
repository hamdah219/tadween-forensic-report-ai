#!/usr/bin/env bash
# Experiment 04 — image rollback and roll-forward timing.
# Tags the current web/worker images, deploys HEAD~1 build, checks health + one job, then rolls forward.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
EXP="$(cd "$(dirname "$0")" && pwd)"
RESULTS="$EXP/results"
mkdir -p "$RESULTS" "$EXP/compose"

set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a

PASSWORD="$SEED_PASSWORD"
PREV_COMMIT="$(git rev-parse --short HEAD~1)"
CUR_COMMIT="$(git rev-parse --short HEAD)"

log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$RESULTS/rollback.log"; }

log "Current commit=$CUR_COMMIT previous=$PREV_COMMIT"
log "Tag current images as exp04-current"
docker tag forensic-report-ai-web:latest forensic-report-ai-web:exp04-current
docker tag forensic-report-ai-worker:latest forensic-report-ai-worker:exp04-current
docker tag forensic-report-ai-migrate:latest forensic-report-ai-migrate:exp04-current 2>/dev/null || true

log "Build previous commit images in a temporary worktree"
WT="$RESULTS/worktree_prev"
rm -rf "$WT"
git worktree add --detach "$WT" HEAD~1
(
  cd "$WT"
  docker build -t forensic-report-ai-web:exp04-prev -t forensic-report-ai-worker:exp04-prev .
) | tee "$RESULTS/build_prev.txt"
git worktree remove --force "$WT"

cat >"$EXP/compose/rollback.override.yml" <<'YAML'
services:
  web:
    image: forensic-report-ai-web:exp04-prev
    pull_policy: never
  worker:
    image: forensic-report-ai-worker:exp04-prev
    pull_policy: never
YAML

cat >"$EXP/compose/forward.override.yml" <<'YAML'
services:
  web:
    image: forensic-report-ai-web:exp04-current
    pull_policy: never
  worker:
    image: forensic-report-ai-worker:exp04-current
    pull_policy: never
YAML

log "=== Rollback deploy ==="
RB_START=$(python3 -c 'import time; print(time.time())')
docker compose -f docker-compose.yml -f "$EXP/compose/rollback.override.yml" up -d --no-deps web worker \
  | tee "$RESULTS/rollback_up.txt"
for i in $(seq 1 60); do
  code=$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/health || true)
  if [[ "$code" == "200" ]]; then break; fi
  sleep 2
done
curl -sk -o /dev/null -w 'health %{http_code}\n' https://localhost/health | tee "$RESULTS/health_after_rollback.txt"
RB_END=$(python3 -c 'import time; print(time.time())')
python3 - <<PY | tee "$RESULTS/rollback_seconds.txt"
print(round(float("$RB_END") - float("$RB_START"), 3))
PY

log "One generation job on rolled-back image"
python3 "$EXP/one_job_check.py" --password "$PASSWORD" --label rollback \
  | tee "$RESULTS/job_after_rollback.txt"

log "=== Roll forward ==="
FW_START=$(python3 -c 'import time; print(time.time())')
docker compose -f docker-compose.yml -f "$EXP/compose/forward.override.yml" up -d --no-deps web worker \
  | tee "$RESULTS/forward_up.txt"
for i in $(seq 1 60); do
  code=$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/health || true)
  if [[ "$code" == "200" ]]; then break; fi
  sleep 2
done
curl -sk -o /dev/null -w 'health %{http_code}\n' https://localhost/health | tee "$RESULTS/health_after_forward.txt"
FW_END=$(python3 -c 'import time; print(time.time())')
python3 - <<PY | tee "$RESULTS/forward_seconds.txt"
print(round(float("$FW_END") - float("$FW_START"), 3))
PY

log "One generation job on forward image"
python3 "$EXP/one_job_check.py" --password "$PASSWORD" --label forward \
  | tee "$RESULTS/job_after_forward.txt"

# Leave stack on current images without override file dependency.
docker compose up -d --no-deps web worker >/dev/null

log "Rollback experiment finished"
echo "prev_commit=$PREV_COMMIT" >"$RESULTS/rollback_meta.txt"
echo "cur_commit=$CUR_COMMIT" >>"$RESULTS/rollback_meta.txt"
