#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_autopilot import run_autopilot


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave's safe autonomous local marketing cycle.")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--research-every-hours", type=int, default=24)
    parser.add_argument("--cycle-every-hours", type=int, default=8)
    parser.add_argument("--force-research", action="store_true", help="Refresh research even when the previous snapshot is under 24 hours old.")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    result = run_autopilot(
        repo_root,
        limit=args.limit,
        research_interval_hours=args.research_every_hours,
        cycle_interval_hours=args.cycle_every_hours,
        force_research=args.force_research,
    )
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] in {"complete", "complete_with_correction"} else 1)


if __name__ == "__main__":
    main()
