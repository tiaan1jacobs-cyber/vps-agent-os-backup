from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.assets import classify_asset

CONTENT_HINTS = ("poster", "lifestyle", "campaign", "background", "finale", "snip", "reel", "video", "demo", "use", "open")
PRODUCT_ONLY_HINTS = ("catalog", "swatch", "colour", "color", "front", "side", "back", "removebg", "product")


def asset_fingerprint(item: dict[str, Any]) -> str:
    stable = {
        key: item.get(key, "")
        for key in ("id", "name", "mimeType", "modifiedTime", "size", "path", "webViewLink")
    }
    return hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def classify_content_role(item: dict[str, Any], classified: dict[str, Any]) -> str:
    text = f"{item.get('path', '')} {item.get('name', '')}".lower()
    media_kind = classified.get("media_kind")
    if media_kind not in {"image", "video"}:
        return "reference_only"
    if media_kind == "video" or any(hint in text for hint in CONTENT_HINTS):
        return "instagram_content"
    if any(hint in text for hint in PRODUCT_ONLY_HINTS):
        return "product_only"
    if classified.get("category") in {"lifestyle_style", "kids_glasses"}:
        return "instagram_content"
    return "product_candidate"


def edit_capabilities(item: dict[str, Any], classified: dict[str, Any], content_role: str) -> list[str]:
    capabilities = ["exact_source_trace", "feed_crop", "story_crop", "profile_grid_cover"]
    if classified.get("media_kind") == "video":
        capabilities.extend(["reel_cover_frame", "subtitle_overlay", "story_cutdown"])
    else:
        capabilities.extend(["text_overlay", "secondary_image_overlay", "carousel_frame"])
    if content_role == "instagram_content":
        capabilities.append("content_first_composition")
    if content_role == "product_only":
        capabilities.extend(["product_detail_callout", "lifestyle_background_composite"])
    return capabilities


def build_asset_intelligence(item: dict[str, Any]) -> dict[str, Any]:
    classified = classify_asset(item)
    role = classify_content_role(item, classified)
    return {
        "asset_id": str(item.get("id") or ""),
        "asset_name": str(item.get("name") or ""),
        "fingerprint": asset_fingerprint(item),
        "drive_url": str(item.get("webViewLink") or ""),
        "drive_path": str(item.get("path") or ""),
        "mime_type": str(item.get("mimeType") or ""),
        "media_kind": classified.get("media_kind", "other"),
        "category": classified.get("category", "unknown"),
        "persona": classified.get("persona", "unknown"),
        "format_fit": classified.get("format_fit", "reference_only"),
        "content_role": role,
        "edit_capabilities": edit_capabilities(item, classified, role),
        "postable": bool(classified.get("postable")),
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    }


def refresh_asset_intelligence(conn: sqlite3.Connection, manifest: list[dict[str, Any]]) -> dict[str, Any]:
    scanned = 0
    reused = 0
    changed = 0
    for item in manifest:
        asset_id = str(item.get("id") or "")
        if not asset_id:
            continue
        scanned += 1
        fingerprint = asset_fingerprint(item)
        previous = conn.execute("select fingerprint from asset_intelligence where asset_id = ?", (asset_id,)).fetchone()
        if previous and previous[0] == fingerprint:
            reused += 1
            continue
        record = build_asset_intelligence(item)
        conn.execute(
            """
            insert into asset_intelligence (
                asset_id, asset_name, fingerprint, drive_url, drive_path, mime_type,
                media_kind, category, persona, format_fit, content_role,
                edit_capabilities_json, postable, indexed_at
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            on conflict(asset_id) do update set
                asset_name=excluded.asset_name, fingerprint=excluded.fingerprint,
                drive_url=excluded.drive_url, drive_path=excluded.drive_path,
                mime_type=excluded.mime_type, media_kind=excluded.media_kind,
                category=excluded.category, persona=excluded.persona,
                format_fit=excluded.format_fit, content_role=excluded.content_role,
                edit_capabilities_json=excluded.edit_capabilities_json,
                postable=excluded.postable, indexed_at=excluded.indexed_at
            """,
            (
                record["asset_id"], record["asset_name"], record["fingerprint"], record["drive_url"],
                record["drive_path"], record["mime_type"], record["media_kind"], record["category"],
                record["persona"], record["format_fit"], record["content_role"],
                json.dumps(record["edit_capabilities"]), int(record["postable"]), record["indexed_at"],
            ),
        )
        changed += 1
    conn.commit()
    role_counts = dict(conn.execute("select content_role, count(*) from asset_intelligence group by content_role").fetchall())
    return {"status": "complete", "scanned": scanned, "reused": reused, "changed": changed, "role_counts": role_counts}


def load_intelligence_assets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "select asset_id, asset_name, drive_url, drive_path, mime_type, media_kind, category, persona, format_fit, content_role, edit_capabilities_json, postable from asset_intelligence where postable = 1"
    ).fetchall()
    assets = []
    for row in rows:
        assets.append({
            "asset_id": row[0], "asset_name": row[1], "drive_url": row[2], "path": row[3],
            "mime_type": row[4], "media_kind": row[5], "category": row[6], "persona": row[7],
            "recommended_format": row[8], "content_role": row[9],
            "edit_capabilities": json.loads(row[10] or "[]"), "postable": bool(row[11]),
        })
    return assets
