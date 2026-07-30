from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.assets import build_assets_from_manifest
from trulyblue_os.research import build_research_brief, write_research_brief_files


def _load_manifest(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a TrulyBlue marketing research brief from the Drive asset manifest.")
    parser.add_argument("--manifest", default="data/drive_cache/fbi_trulyblue_manifest.json")
    parser.add_argument("--output", default="reports/research/latest")
    parser.add_argument("--limit", type=int, default=12, help="Number of top content opportunities to include.")
    args = parser.parse_args()

    manifest = _load_manifest(Path(args.manifest))
    assets = build_assets_from_manifest(manifest)
    brief = build_research_brief(assets, limit=args.limit)
    written = write_research_brief_files(brief, Path(args.output))
    print(
        json.dumps(
            {
                "status": "research_brief_created",
                "assets_seen": brief["asset_summary"]["total_assets_seen"],
                "opportunities": len(brief["best_opportunities"]),
                **written,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
