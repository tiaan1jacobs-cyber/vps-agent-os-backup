from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave import build_dave_brief, write_dave_brief_files


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Dave's combined TrulyBlue marketing-agent brief.")
    parser.add_argument("--market-research", required=True, help="Path to market_research.json")
    parser.add_argument("--drive-research", required=True, help="Path to research_brief.json")
    parser.add_argument("--output", default="reports/dave/latest")
    args = parser.parse_args()

    brief = build_dave_brief(_load(Path(args.market_research)), _load(Path(args.drive_research)))
    written = write_dave_brief_files(brief, Path(args.output))
    print(json.dumps({"status": "dave_brief_created", **written}, indent=2))


if __name__ == "__main__":
    main()
