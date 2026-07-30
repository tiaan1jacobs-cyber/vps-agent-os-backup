from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_daily import build_dave_daily_plan, write_dave_daily_run


def _load_json(path: str | None, default):
    if not path:
        return default
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave's daily autonomous marketing plan.")
    parser.add_argument("--market-research", required=True, help="Path to market_research.json")
    parser.add_argument("--drive-research", required=True, help="Path to research_brief.json")
    parser.add_argument("--analytics", help="Optional JSON list of previous post analytics")
    parser.add_argument("--remaining-usable-assets", type=int, help="Override count of strong unused assets")
    parser.add_argument("--recent-performance", default="unknown", choices=["unknown", "strong", "weak", "declining"])
    parser.add_argument("--output", default="reports/dave/daily/latest")
    parser.add_argument("--workflow-db", default="data/trulyblue.sqlite", help="SQLite file to persist approval workflow records")
    args = parser.parse_args()

    market = _load_json(args.market_research, {})
    drive = _load_json(args.drive_research, {})
    analytics = _load_json(args.analytics, [])
    plan = build_dave_daily_plan(
        market,
        drive,
        analytics=analytics,
        remaining_usable_assets=args.remaining_usable_assets,
        recent_performance=args.recent_performance,
    )
    written = write_dave_daily_run(plan, args.output, workflow_db_path=args.workflow_db)
    print(json.dumps({"status": "dave_daily_plan_created", **written}, indent=2))


if __name__ == "__main__":
    main()
