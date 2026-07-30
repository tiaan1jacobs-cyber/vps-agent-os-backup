from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_video_exec import execute_reel_plan, write_reel_execution_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a short vertical Dave Reel preview from a local source image.")
    parser.add_argument("--source", required=True, help="Path to a local image source")
    parser.add_argument("--asset-name", help="Optional display name")
    parser.add_argument("--duration", type=int, default=3)
    parser.add_argument("--cover-text", default="SUN READY")
    parser.add_argument("--output", default="reports/dave/reel_preview/latest")
    args = parser.parse_args()

    plan = {
        "asset_name": args.asset_name or Path(args.source).name,
        "source_path": args.source,
        "edit_mode": "concept_reel_from_existing_asset",
        "target_aspect_ratio": "9:16",
        "target_duration_seconds": args.duration,
        "hook": "Dave Reel preview",
        "cover_text": args.cover_text,
    }
    result = execute_reel_plan(plan, Path(args.output) / "video")
    written = write_reel_execution_report([result], args.output)
    print(json.dumps({"status": "dave_reel_preview_created", **result, **written}, indent=2))


if __name__ == "__main__":
    main()
