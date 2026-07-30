#!/usr/bin/env bash
set -euo pipefail
umask 077

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG_ROOT="${HERMES_HOME:-$HOME/.hermes}"
LOG_DIR="$LOG_ROOT/logs"
LOG_FILE="$LOG_DIR/dave-autopilot.log"
if [ -x "$REPO_DIR/.venv/bin/python" ]; then
    PYTHON_BIN="$REPO_DIR/.venv/bin/python"
else
    PYTHON_BIN="${DAVE_PYTHON:-$(command -v python3)}"
fi
SCRIPT="$REPO_DIR/scripts/run_dave_autopilot.py"

mkdir -p "$LOG_DIR"

exec 9>"$REPO_DIR/data/.dave-publishing.lock"
if ! flock -n 9; then
    printf '%s\n' "Dave autopilot skipped: another Dave run is already active." >> "$LOG_FILE"
    exit 0
fi

echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Starting Dave autopilot cycle" >> "$LOG_FILE"

if [ ! -f "$SCRIPT" ]; then
    echo "[$(date -u)] ERROR: Script not found: $SCRIPT" >> "$LOG_FILE"
    exit 1
fi

export PYTHONPATH="$REPO_DIR"

"$PYTHON_BIN" "$SCRIPT" \
    --limit 5 \
    --research-every-hours 24 \
    --cycle-every-hours 8 \
    --force-research \
    >> "$LOG_FILE" 2>&1

RC=$?
echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] Dave autopilot cycle finished with exit code $RC" >> "$LOG_FILE"
exit $RC
