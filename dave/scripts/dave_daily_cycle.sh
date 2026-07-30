#!/bin/bash
set -euo pipefail

PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHONPATH="$PROJECT"
if [ -x "$PROJECT/.venv/bin/python" ]; then
  PYTHON_BIN="$PROJECT/.venv/bin/python"
else
  PYTHON_BIN="${DAVE_PYTHON:-$(command -v python3)}"
fi
ANALYTICS_FILE="/tmp/trulyblue-dave-sample-analytics.json"

cd "$PROJECT"

"$PYTHON_BIN" scripts/run_market_research.py \
  --output reports/market_research/latest \
  --max-results-per-query 2 \
  --query "eyewear marketing examples" \
  --source-url https://www.gunnar.com/ \
  --source-url https://www.quayaustralia.com/collections/blue-light-glasses

"$PYTHON_BIN" scripts/run_research_brief.py \
  --manifest data/drive_cache/trulyblue_manifest.json \
  --output reports/research/latest \
  --limit 12

"$PYTHON_BIN" scripts/run_dave_daily.py \
  --market-research reports/market_research/latest/market_research.json \
  --drive-research reports/research/latest/research_brief.json \
  --analytics "$ANALYTICS_FILE" \
  --remaining-usable-assets 2 \
  --recent-performance weak \
  --output reports/dave/daily/latest

cat <<EOF
Dave daily cycle finished.
Dashboard: $PROJECT/reports/dave/daily/latest/approval_dashboard/approval_dashboard.html
Daily report: $PROJECT/reports/dave/daily/latest/dave_daily_run.md
JSON plan: $PROJECT/reports/dave/daily/latest/dave_daily_plan.json
EOF
