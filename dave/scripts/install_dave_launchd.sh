#!/usr/bin/env bash
set -euo pipefail

LABEL="com.trulyblue.dave-autopilot"
PLIST_SRC="$(cd "$(dirname "$0")" && pwd)/dave-autopilot.plist"
PLIST_DEST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_DIR="$HOME/.hermes/logs"

mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR"

if [ "${1:-}" = "uninstall" ]; then
    if launchctl list | grep -q "$LABEL"; then
        launchctl unload "$PLIST_DEST" 2>/dev/null || true
    fi
    rm -f "$PLIST_DEST"
    echo "Uninstalled $LABEL"
    exit 0
fi

if [ "${1:-}" = "install" ]; then
    ROOT="$(cd "$(dirname "$0")/.." && pwd)"
    sed -e "s|__DAVE_ROOT__|$ROOT|g" -e "s|__DAVE_HOME__|$HOME|g" "$PLIST_SRC" > "$PLIST_DEST"
    launchctl load "$PLIST_DEST"
    echo "Installed $LABEL — schedule is every 8 hours."
    echo "Plist: $PLIST_DEST"
    launchctl list | grep "$LABEL" || true
    exit 0
fi

cat <<'EOF'
Usage: scripts/install_dave_launchd.sh [install|uninstall]
  install   — copy plist to ~/Library/LaunchAgents and load it
  uninstall — unload and remove the plist
EOF
exit 1
