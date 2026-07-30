from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from trulyblue_os.assets import build_assets_from_manifest, summarize_assets
from trulyblue_os.db import get_asset_counts, init_db, upsert_assets
from trulyblue_os.drive_scan import load_drive_service, save_manifest, scan_folder

DEFAULT_FOLDERS = {
    "trulyblue": ("1rQWJGtAh_4HbYXmfpd1GMl5VWrnJ4yaj", "TrulyBlue"),
    "fbi_trulyblue": ("1nMFco9orZxYrRJ-pwJluZUVUnnP4ror4", "FBI Trulyblue"),
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan TrulyBlue Drive folders into a local manifest and SQLite asset index.")
    parser.add_argument("--folder", choices=DEFAULT_FOLDERS.keys(), default="fbi_trulyblue")
    parser.add_argument("--max-items", type=int, default=5000)
    parser.add_argument("--output-dir", default="data/drive_cache")
    parser.add_argument("--db", default="data/trulyblue.sqlite")
    args = parser.parse_args()

    folder_id, folder_name = DEFAULT_FOLDERS[args.folder]
    service = load_drive_service()
    manifest = scan_folder(service, folder_id, folder_name, max_items=args.max_items)

    output_dir = Path(args.output_dir)
    manifest_path = output_dir / f"{args.folder}_manifest.json"
    save_manifest(manifest_path, manifest)

    assets = build_assets_from_manifest(manifest)
    summary = summarize_assets(assets)

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    init_db(conn)
    upsert_assets(conn, assets)
    db_counts = get_asset_counts(conn)

    print(json.dumps({
        "folder": args.folder,
        "manifest_path": str(manifest_path.resolve()),
        "db_path": str(db_path.resolve()),
        "drive_items_scanned": len(manifest),
        "asset_summary": summary,
        "db_counts": db_counts,
    }, indent=2))


if __name__ == "__main__":
    main()
