#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN_DIR="$ROOT/.run"
LOG_DIR="$ROOT/reports/runtime"
NO_OPEN=false
[ "${1:-}" = "--no-open" ] && NO_OPEN=true
mkdir -p "$RUN_DIR" "$LOG_DIR"

if [ -x "$ROOT/.venv/bin/python" ]; then PYTHON_BIN="$ROOT/.venv/bin/python"; else PYTHON_BIN="${DAVE_PYTHON:-$(command -v python3)}"; fi
export PYTHONPATH="$ROOT"

start_if_needed() {
  local name="$1" port="$2" pidfile="$3" logfile="$4"; shift 4
  if curl -fsS "http://127.0.0.1:$port" >/dev/null 2>&1; then
    echo "$name already running on port $port"
    return
  fi
  if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then kill "$(cat "$pidfile")" 2>/dev/null || true; fi
  (cd "$ROOT" && nohup "$@" >"$logfile" 2>&1 & echo $! >"$pidfile")
}

start_if_needed "Dave API" 8000 "$RUN_DIR/api.pid" "$LOG_DIR/api.log" \
  "$PYTHON_BIN" scripts/run_dave_dashboard_api.py --host 127.0.0.1 --port 8000 --repo-root "$ROOT" --db "$ROOT/data/trulyblue.sqlite" --reports "$ROOT/reports"
start_if_needed "Dave dashboard" 5173 "$RUN_DIR/dashboard.pid" "$LOG_DIR/dashboard.log" \
  npm --prefix "$ROOT/trulyblue-dashboard" run dev -- --host 127.0.0.1

ready=false
for _ in $(seq 1 40); do
  if curl -fsS http://127.0.0.1:8000/api/system >/dev/null 2>&1 && curl -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then ready=true; break; fi
  sleep 0.25
done
if [ "$ready" != true ]; then
  echo "Dave OS did not become ready. Check $LOG_DIR/api.log and $LOG_DIR/dashboard.log" >&2
  exit 1
fi

echo "Dave OS is ready: http://127.0.0.1:5173/"
if [ "$NO_OPEN" = false ]; then
  if command -v open >/dev/null 2>&1; then open http://127.0.0.1:5173/; elif command -v xdg-open >/dev/null 2>&1; then xdg-open http://127.0.0.1:5173/ >/dev/null 2>&1 || true; fi
fi
