from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_post_prep_worker import build_post_prep_packages, write_post_prep_files
from trulyblue_os.dave_approval import _resolve_local_asset_path


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _build_local_asset_map(writer_summary: dict) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for draft in writer_summary.get("drafts", []):
        resolved = _resolve_local_asset_path(draft)
        if resolved:
            mapping[str(draft.get("asset_name", ""))] = str(resolved)
    return mapping


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave post-prep worker")
    parser.add_argument("--writer-json", required=True, help="Path to writer_worker.json")
    parser.add_argument("--output-dir", default="reports/post_prep/latest")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    writer_summary = _load_json(args.writer_json)
    packages = build_post_prep_packages(
        writer_summary,
        output_dir=Path(args.output_dir) / "packages",
        local_asset_map=_build_local_asset_map(writer_summary),
        limit=args.limit,
    )
    written = write_post_prep_files(packages, Path(args.output_dir))
    print(f"post_prep_json={written['json_path']}")
    print(f"post_prep_markdown={written['markdown_path']}")


if __name__ == "__main__":
    main()
