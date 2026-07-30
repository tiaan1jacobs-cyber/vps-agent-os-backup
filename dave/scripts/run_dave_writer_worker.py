from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_writer_worker import build_writer_drafts, write_writer_files


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave writer worker")
    parser.add_argument("--market-research", required=True, help="Path to market_research.json")
    parser.add_argument("--edit-planner", required=True, help="Path to edit_planner.json")
    parser.add_argument("--output-dir", default="reports/writer/latest")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    summary = build_writer_drafts(
        _load_json(args.edit_planner),
        _load_json(args.market_research),
        limit=args.limit,
    )
    written = write_writer_files(summary, Path(args.output_dir))
    print(f"writer_json={written['json_path']}")
    print(f"writer_markdown={written['markdown_path']}")


if __name__ == "__main__":
    main()
