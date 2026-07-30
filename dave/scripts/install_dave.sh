#!/usr/bin/env bash
set -euo pipefail
# Do not let the launching Hermes/Conda/Python process leak packages into Dave's venv.
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
SOURCE="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${DAVE_INSTALL_DIR:-$HOME/Applications/Dave-Marketing-OS}"
SKIP_DEPS=false
NO_SCHEDULER=false
NO_START=false

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --skip-deps) SKIP_DEPS=true; shift ;;
    --no-scheduler) NO_SCHEDULER=true; shift ;;
    --no-start) NO_START=true; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
TARGET="$(mkdir -p "$TARGET" && cd "$TARGET" && pwd)"

if [ "$SOURCE" != "$TARGET" ]; then
  if command -v rsync >/dev/null 2>&1; then
    rsync -a \
      --exclude '.git/' --exclude '.venv/' --exclude '.run/' --exclude 'dist/' \
      --exclude 'node_modules/' --exclude '.env' --exclude '.env.*' \
      --exclude '*credential*' --exclude '*token*' --exclude '*secret*' --exclude 'auth.json' \
      --exclude 'data/dave_runtime.json' \
      "$SOURCE/" "$TARGET/"
  else
    cp -R "$SOURCE/." "$TARGET/"
    rm -rf "$TARGET/.git" "$TARGET/.venv" "$TARGET/.run" "$TARGET/trulyblue-dashboard/node_modules"
    rm -f "$TARGET/.env" "$TARGET/data/dave_runtime.json"
  fi
fi

PYTHON_BOOTSTRAP="${DAVE_BOOTSTRAP_PYTHON:-}"
if [ -n "$PYTHON_BOOTSTRAP" ] && ! "$PYTHON_BOOTSTRAP" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
  echo "DAVE_BOOTSTRAP_PYTHON must point to Python 3.11 or newer." >&2
  exit 1
fi
if [ -z "$PYTHON_BOOTSTRAP" ]; then
  for candidate in python3.13 python3.12 python3.11 python3; do
    path="$(command -v "$candidate" 2>/dev/null || true)"
    if [ -n "$path" ] && "$path" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
      PYTHON_BOOTSTRAP="$path"
      break
    fi
  done
fi
[ -n "$PYTHON_BOOTSTRAP" ] || { echo "Python 3.11+ is required. Install it, then rerun Dave's installer." >&2; exit 1; }

if [ "$SKIP_DEPS" = false ]; then
  if [ ! -x "$TARGET/.venv/bin/python" ] || ! "$TARGET/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
    "$PYTHON_BOOTSTRAP" -m venv --clear "$TARGET/.venv"
  fi
  "$TARGET/.venv/bin/python" -m pip install --upgrade pip >/dev/null
  "$TARGET/.venv/bin/python" -m pip install -r "$TARGET/requirements.txt"
  command -v npm >/dev/null 2>&1 || { echo "Node.js/npm is required for the Dave dashboard." >&2; exit 1; }
  npm --prefix "$TARGET/trulyblue-dashboard" install
else
  echo "Dependency installation skipped for isolated verification."
fi

mkdir -p "$TARGET/data" "$TARGET/reports" "$TARGET/reports/runtime"
if [ ! -f "$TARGET/data/dave_runtime.json" ]; then
  cat > "$TARGET/data/dave_runtime.json" <<'JSON'
{
  "publish_mode": "dry_run",
  "publish_provider": "composio",
  "composio_drive_account": "Truly Group",
  "composio_instagram_account": "TrulyBlueLive",
  "instagram_user_id": "26926296510378454",
  "instagram_expected_username": "truly_group_south_africa"
}
JSON
fi

PYTHON_RUNTIME="$TARGET/.venv/bin/python"
[ -x "$PYTHON_RUNTIME" ] || PYTHON_RUNTIME="$PYTHON_BOOTSTRAP"
PYTHONPATH="$TARGET" "$PYTHON_RUNTIME" - <<PY
import sqlite3
from pathlib import Path
from trulyblue_os.db import init_db
path = Path(r"$TARGET") / "data" / "trulyblue.sqlite"
path.parent.mkdir(parents=True, exist_ok=True)
with sqlite3.connect(path) as conn:
    init_db(conn)
print(f"Dave database ready: {path}")
PY

chmod +x "$TARGET"/scripts/*.sh "$TARGET"/install_dave.command 2>/dev/null || true
if [ "$NO_SCHEDULER" = false ]; then
  "$TARGET/scripts/install_dave_scheduler.sh"
fi

cat <<EOF

Dave installation complete.
Location: $TARGET
Safety: dry-run until the correct Composio Instagram account is connected and verified.
Start command: $TARGET/scripts/start_dave_os.sh
OS URL: http://127.0.0.1:5173/
EOF

if [ "$NO_START" = false ]; then
  "$TARGET/scripts/start_dave_os.sh"
fi
exit 0
