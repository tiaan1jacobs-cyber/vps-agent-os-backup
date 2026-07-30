#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for file in "$ROOT/.run/api.pid" "$ROOT/.run/dashboard.pid"; do
  if [ -f "$file" ]; then
    pid="$(cat "$file")"
    kill "$pid" 2>/dev/null || true
    rm -f "$file"
  fi
done
echo "Dave OS stopped."
