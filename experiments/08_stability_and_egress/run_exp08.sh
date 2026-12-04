#!/usr/bin/env bash
# Experiment 08 wrapper: enable AI drafting for the run, 30-minute stability under
# caffeinate, post checks, then restore the previous AI_DRAFTING_ENABLED value.
# Start from the repository root:
#   nohup bash experiments/08_stability_and_egress/run_exp08.sh \
#     > experiments/08_stability_and_egress/results/nohup.out 2>&1 &
set -u
cd "$(dirname "$0")/../.."
EXP=experiments/08_stability_and_egress
R=$EXP/results
mkdir -p "$R"

PREV_AI=$(grep '^AI_DRAFTING_ENABLED=' .env | cut -d= -f2- || true)
echo "previous_AI_DRAFTING_ENABLED=${PREV_AI}" | tee "$R/ai_flag_restore.txt"
: "${PREV_AI:=false}"

set_env_line() {
  local key=$1 value=$2
  python3 - "$key" "$value" <<'EOF'
import sys
from pathlib import Path
key, value = sys.argv[1], sys.argv[2]
path = Path(".env")
lines = path.read_text().splitlines()
found = False
out = []
for line in lines:
    if line.startswith(key + "="):
        out.append(f"{key}={value}")
        found = True
    else:
        out.append(line)
if not found:
    out.append(f"{key}={value}")
path.write_text("\n".join(out) + "\n")
EOF
}

restore_env() {
  set_env_line AI_DRAFTING_ENABLED "$PREV_AI"
  docker compose up -d web worker >> "$R/restore.log" 2>&1
  sleep 20
  {
    echo "restored_at $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "restored_AI_DRAFTING_ENABLED=$PREV_AI"
    for s in web worker; do
      echo "== $s"
      docker compose exec -T "$s" env | grep -E '^(OLLAMA_MODEL|AI_DRAFTING_ENABLED)='
    done
    curl -sk -o /dev/null -w "health %{http_code}\n" https://localhost/health
  } >> "$R/restore.log" 2>&1
  echo "done $(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$R/DONE"
}
trap restore_env EXIT

echo "start $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee "$R/run_meta.txt"
set_env_line AI_DRAFTING_ENABLED true
docker compose up -d web worker >> "$R/restore.log" 2>&1
sleep 20
{
  echo "enabled_at $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  for s in web worker; do
    echo "== $s"
    docker compose exec -T "$s" env | grep -E '^(OLLAMA_MODEL|AI_DRAFTING_ENABLED)='
  done
} | tee -a "$R/run_meta.txt" >> "$R/restore.log"

PYTHON=python3
if [[ -x .venv/bin/python ]]; then
  PYTHON=.venv/bin/python
elif command -v python3.12 >/dev/null 2>&1; then
  PYTHON=python3.12
fi
echo "python=$PYTHON $($PYTHON -V)" | tee -a "$R/run_meta.txt"
caffeinate -dimsu "$PYTHON" "$EXP/run_stability.py"
echo "run_stability exit $?" | tee -a "$R/run_meta.txt"
"$PYTHON" "$EXP/post_checks.py"
echo "post_checks exit $?" | tee -a "$R/run_meta.txt"
