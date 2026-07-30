from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_content_picker_worker import build_content_picker_summary, write_content_picker_files


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave content picker worker")
    parser.add_argument("--market-research", required=True, help="Path to market_research.json")
    parser.add_argument("--drive-research", required=True, help="Path to research_brief.json")
    parser.add_argument("--output-dir", default="reports/content_picker/latest")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    summary = build_content_picker_summary(
        _load_json(args.market_research),
        _load_json(args.drive_research),
        limit=args.limit,
    )
    written = write_content_picker_files(summary, Path(args.output_dir))
    print(f"content_picker_json={written['json_path']}")
    print(f"content_picker_markdown={written['markdown_path']}")


if __name__ == "__main__":
    main()
