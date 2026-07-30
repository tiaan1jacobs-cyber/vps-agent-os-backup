#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
NPM="$(command -v npm || true)"

[ "$(id -u)" -eq 0 ] || { echo "Run as root to install Dave systemd services." >&2; exit 1; }
[ -x "$PYTHON" ] || { echo "Dave virtual environment is missing: $PYTHON" >&2; exit 1; }
[ -n "$NPM" ] || { echo "npm is required for the Dave dashboard." >&2; exit 1; }

cat > /etc/systemd/system/dave-api.service <<EOF
[Unit]
Description=Dave Marketing OS API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$ROOT
Environment=PYTHONPATH=$ROOT
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON $ROOT/scripts/run_dave_dashboard_api.py --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/dave-dashboard.service <<EOF
[Unit]
Description=Dave Marketing OS Dashboard
After=network-online.target dave-api.service
Wants=network-online.target
Requires=dave-api.service

[Service]
Type=simple
User=root
WorkingDirectory=$ROOT/trulyblue-dashboard
ExecStart=$NPM run preview -- --host 127.0.0.1 --port 5173
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now dave-api.service dave-dashboard.service

echo "Dave services installed and bound privately to 127.0.0.1:8000 and 127.0.0.1:5173."
