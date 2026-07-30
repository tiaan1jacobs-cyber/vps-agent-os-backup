from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_edit_planner_worker import build_edit_plans, write_edit_plan_files


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave edit planner worker")
    parser.add_argument("--market-research", required=True, help="Path to market_research.json")
    parser.add_argument("--content-picker", required=True, help="Path to content_picker.json")
    parser.add_argument("--output-dir", default="reports/edit_planner/latest")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    summary = build_edit_plans(
        _load_json(args.content_picker),
        _load_json(args.market_research),
        limit=args.limit,
    )
    written = write_edit_plan_files(summary, Path(args.output_dir))
    print(f"edit_planner_json={written['json_path']}")
    print(f"edit_planner_markdown={written['markdown_path']}")


if __name__ == "__main__":
    main()
