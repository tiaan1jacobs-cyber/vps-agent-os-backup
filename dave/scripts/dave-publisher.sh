#!/usr/bin/env bash
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON_BIN="${DAVE_PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then
  if [ -x "$ROOT/.venv/bin/python" ]; then PYTHON_BIN="$ROOT/.venv/bin/python"; else PYTHON_BIN="$(command -v python3)"; fi
fi
LOG_ROOT="${HERMES_HOME:-$HOME/.hermes}"
mkdir -p "$ROOT/reports/posting_worker/latest" "$LOG_ROOT/logs"
export PYTHONPATH="$ROOT"
cd "$ROOT"
exec 9>"$ROOT/data/.dave-publishing.lock"
if ! flock -n 9; then
  printf '%s\n' "Dave publisher skipped: another Dave run is already active." >> "$LOG_ROOT/logs/dave-publisher.log"
  exit 0
fi
"$PYTHON_BIN" scripts/run_dave_posting_worker.py \
  --workflow-db "$ROOT/data/trulyblue.sqlite" \
  --output-dir "$ROOT/reports/posting_worker/latest" \
  --publish-mode "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("publish_mode", "dry_run"))')" \
  --provider "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("publish_provider", "meta_simulator"))')" \
  --composio-account-name "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("composio_instagram_account", "TrulyBlueLive"))')" \
  --composio-tool-slug "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("composio_publish_tool_slug", ""))')" \
  --expected-instagram-username "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("instagram_expected_username", "truly_group_south_africa"))')" \
  --expected-instagram-user-id "$("$PYTHON_BIN" -c 'from pathlib import Path; from trulyblue_os.runtime_config import load_runtime_config; print(load_runtime_config(Path.cwd()).get("instagram_user_id", ""))')" \
  >> "$LOG_ROOT/logs/dave-publisher.log" 2>&1
