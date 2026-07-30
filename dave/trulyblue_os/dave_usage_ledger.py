"""Deterministic asset reuse ledger for Dave's picker."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def build_usage_ledger(conn: sqlite3.Connection, *, cooldown_days: int = 3, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=cooldown_days)).isoformat()
    rows = conn.execute(
        "select asset_name, status, updated_at from approval_records where updated_at >= ? and status != 'rejected' order by updated_at desc",
        (cutoff,),
    ).fetchall()
    assets = []
    families = []
    for name, status, updated_at in rows:
        name = str(name or "")
        if not name:
            continue
        assets.append({"asset_name": name, "status": str(status), "updated_at": str(updated_at)})
        family = _family(name)
        if family:
            families.append(family)
    return {
        "status": "complete",
        "created_at": now.isoformat(),
        "cooldown_days": cooldown_days,
        "recent_assets": assets,
        "recent_families": sorted(set(families)),
        "rule": "Do not reuse a recent asset or product family while other eligible content exists.",
    }


def write_usage_ledger(ledger: dict[str, Any], output_dir: Path | str) -> str:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "asset_usage_ledger.json"
    path.write_text(json.dumps(ledger, indent=2, sort_keys=True), encoding="utf-8")
    return str(path)


def _family(asset_name: str) -> str:
    stem = Path(asset_name).stem.casefold()
    for tail in ("side", "front", "back", "left", "right", "lifestyle", "300x300"):
        if stem.endswith(tail) and len(stem) > len(tail):
            stem = stem[: -len(tail)]
            break
    return stem.replace("-", "_").strip("_")
