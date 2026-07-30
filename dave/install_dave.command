#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
"$HERE/scripts/install_dave.sh"
echo
echo "Installation finished. You can close this window."
read -r -p "Press Enter to close..." _
