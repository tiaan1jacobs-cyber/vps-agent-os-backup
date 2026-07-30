from __future__ import annotations

from collections import Counter
from typing import Any

IMAGE_PREFIX = "image/"
VIDEO_PREFIX = "video/"


def media_kind_for_mime(mime_type: str | None) -> str:
    mime = (mime_type or "").lower()
    if mime.startswith(IMAGE_PREFIX):
        return "image"
    if mime.startswith(VIDEO_PREFIX):
        return "video"
    return "other"


def classify_asset(item: dict[str, Any]) -> dict[str, Any]:
    """Turn one Drive manifest item into a simple marketing asset record."""
    name = item.get("name", "")
    path = item.get("path") or name
    mime_type = item.get("mimeType", "")
    text = f"{path} {name}".lower()
    media_kind = media_kind_for_mime(mime_type)

    persona = "screen_heavy_pro"
    category = "reading_glasses"

    if any(word in text for word in ["kids", "kid", "child", "children"]):
        persona = "concerned_parent"
        category = "kids_glasses"
    elif any(word in text for word in ["sunglasses", "sunnies", "polar", "polaroid", "sun", "arctic", "ash", "auburn"]):
        persona = "sun_outdoor"
        category = "sunglasses"
    elif any(word in text for word in ["retro", "italian", "bellezza", "cat eye", "lifestyle", "poster", "background"]):
        persona = "style_first"
        category = "lifestyle_style"
    elif any(word in text for word in ["strap", "case", "pouch", "wipe", "cloth", "microfiber", "microfibre", "lens", "tweezer", "accessories"]):
        persona = "style_first"
        category = "accessory"

    if media_kind == "video":
        format_fit = "reel"
    elif media_kind == "image":
        format_fit = "feed_or_story"
    else:
        format_fit = "reference_only"

    return {
        "id": item.get("id", ""),
        "name": name,
        "mime_type": mime_type,
        "drive_url": item.get("webViewLink", ""),
        "local_path": item.get("local_path") or item.get("localPath") or "",
        "path": path,
        "media_kind": media_kind,
        "persona": persona,
        "category": category,
        "format_fit": format_fit,
        "postable": media_kind in {"image", "video"},
    }


def build_assets_from_manifest(manifest: list[dict[str, Any]]) -> list[dict[str, Any]]:
    assets = [classify_asset(item) for item in manifest]
    return [asset for asset in assets if asset["postable"]]


def summarize_assets(assets: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total_postable": len(assets),
        "by_media_kind": dict(Counter(asset["media_kind"] for asset in assets)),
        "by_persona": dict(Counter(asset["persona"] for asset in assets)),
        "by_category": dict(Counter(asset["category"] for asset in assets)),
    }
