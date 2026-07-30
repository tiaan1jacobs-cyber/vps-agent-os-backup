#!/usr/bin/env bash
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HERMES_ROOT="${HERMES_HOME:-$HOME/.hermes}"
HERMES_SCRIPTS="$HERMES_ROOT/scripts"
DAILY_CRON="${DAVE_DAILY_CRON:-0 5 * * *}"
DAILY_LABEL="${DAVE_DAILY_LABEL:-07:00 South Africa time (server UTC)}"
mkdir -p "$HERMES_SCRIPTS" "$HERMES_ROOT/logs"

if ! command -v hermes >/dev/null 2>&1; then
  echo "Hermes CLI is required. Install/open Hermes, then rerun this script." >&2
  exit 1
fi

cat > "$HERMES_SCRIPTS/dave-autopilot.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$ROOT"
export PYTHONPATH="$ROOT"
"$ROOT/scripts/dave-autopilot.sh"
EOF
cat > "$HERMES_SCRIPTS/dave-publisher.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$ROOT"
export PYTHONPATH="$ROOT"
"$ROOT/scripts/dave-publisher.sh"
EOF
chmod +x "$HERMES_SCRIPTS/dave-autopilot.sh" "$HERMES_SCRIPTS/dave-publisher.sh"

remove_named_job() {
  local name="$1" id
  id="$(hermes cron list --all 2>/dev/null | awk -v wanted="$name" '/^  [0-9a-f]+ / {id=$1} index($0, "Name:      " wanted) {print id; exit}')"
  [ -z "$id" ] || hermes cron remove "$id" >/dev/null
}

remove_named_job "Dave Autopilot — safe marketing cycle"
remove_named_job "Dave daily research and content cycle"
remove_named_job "Dave approved post queue"

hermes cron create "$DAILY_CRON" "Run Dave's deterministic daily research and full content worker chain. The script itself performs the work; do not schedule another job." \
  --name "Dave daily research and content cycle" --script dave-autopilot.sh --no-agent --deliver local --workdir "$ROOT" >/dev/null
hermes cron create "every 15m" "Check Dave's approved, scheduled and due Instagram queue. The script itself performs the approval-gated action; do not schedule another job." \
  --name "Dave approved post queue" --script dave-publisher.sh --no-agent --deliver local --workdir "$ROOT" >/dev/null

hermes gateway install >/dev/null 2>&1 || true
hermes gateway start >/dev/null 2>&1 || true

echo "Dave scheduler installed:"
echo "  Daily fresh research + full chain: $DAILY_LABEL"
echo "  Approved due-post check: every 15 minutes"
