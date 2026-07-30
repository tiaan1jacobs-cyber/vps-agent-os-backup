#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from trulyblue_os.asset_intelligence import refresh_asset_intelligence
from trulyblue_os.db import init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh Dave's cached asset intelligence from a Drive manifest.")
    parser.add_argument("--manifest", default="data/drive_cache/fbi_trulyblue_manifest.json")
    parser.add_argument("--db", default="data/trulyblue.sqlite")
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    conn = sqlite3.connect(args.db)
    try:
        init_db(conn)
        result = refresh_asset_intelligence(conn, manifest)
    finally:
        conn.close()
    print(json.dumps({"manifest": str(Path(args.manifest).resolve()), "db": str(Path(args.db).resolve()), **result}, indent=2))


if __name__ == "__main__":
    main()
