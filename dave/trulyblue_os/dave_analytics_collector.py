"""Dave Analytics Collector.

Closes the self-learning loop:
    Composio Instagram media + insights  ->  analytics.json  ->  learning worker

The collector reads the output of ``composio_social.collect_composio_social_research``
(read-only, never posts), normalises the Instagram items + insights into the analytics
schema the learning worker expects, and writes ``analytics.json`` + ``analytics.md``.

When the Instagram account is not connected yet, the collector reports the blocker
honestly and writes an empty list so downstream learning can degrade gracefully.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# -- Public API ----------------------------------------------------------------

def collect_analytics_to_file(
    social: dict[str, Any],
    output_dir: Path | str,
) -> dict[str, Any]:
    """Normalise Composio social research into analytics files.

    ``social`` is the dict returned by
    ``trulyblue_os.composio_social.collect_composio_social_research``.
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    instagram_blocker = str(social.get("instagram", {}).get("blocker") or "")
    instagram_items = social.get("instagram", {}).get("items", []) or []

    if not instagram_items:
        blocker = instagram_blocker or "No Instagram media returned."
        _write_files(output, [])
        return {
            "status": "blocked",
            "analytics_count": 0,
            "source": "composio_instagram",
            "blocker": blocker,
        }

    analytics = normalise_instagram_to_analytics(instagram_items)
    _write_files(output, analytics)
    return {
        "status": "complete",
        "analytics_count": len(analytics),
        "source": "composio_instagram",
        "blocker": "",
    }


def normalise_instagram_to_analytics(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert raw Composio Instagram media items into learning-worker analytics rows."""
    analytics: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        post_id = str(item.get("id") or item.get("post_id") or "")
        if not post_id:
            continue

        likes = _to_int(item.get("like_count"))
        comments = _to_int(item.get("comments_count"))
        insights = item.get("insights") or {}
        if not isinstance(insights, dict):
            insights = {}
        saves = _to_int(insights.get("saved"))
        shares = _to_int(insights.get("shares"))
        reach = _to_int(insights.get("reach"))
        total_inter = _to_int(insights.get("total_interactions"))

        # engagement_rate = (likes + comments + saves + shares) / max(1, reach)
        raw_inter = likes + comments + saves + shares
        if total_inter and total_inter > raw_inter:
            raw_inter = total_inter
        rate = raw_inter / max(1, reach) if reach else raw_inter

        caption = str(item.get("caption") or "")
        media_type = str(item.get("media_type") or "").upper()
        product_type = str(item.get("media_product_type") or "").upper()

        analytics.append({
            "post_id": post_id,
            "posted_at": str(item.get("timestamp") or ""),
            "engagement_rate": round(rate, 6),
            "saves": saves,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "reach": reach,
            "post_type": _post_type(media_type, product_type),
            "content_angle": _infer_angle(caption),
            "hook_family": _infer_hook(caption),
            "caption": caption,
            "permalink": str(item.get("permalink") or ""),
            "username": str(item.get("username") or item.get("source_account") or ""),
            "source": "composio_instagram",
        })
    return analytics


# -- File writing --------------------------------------------------------------

def _write_files(output_dir: Path, analytics: list[dict[str, Any]]) -> None:
    json_path = output_dir / "analytics.json"
    json_path.write_text(json.dumps(analytics, indent=2, sort_keys=True), encoding="utf-8")
    md_path = output_dir / "analytics.md"
    md_path.write_text(_render_markdown(analytics), encoding="utf-8")


def _render_markdown(analytics: list[dict[str, Any]]) -> str:
    lines = ["# Dave Analytics Report", ""]
    if not analytics:
        lines.append("No analytics collected yet. Connect the Instagram account to close the self-learning loop.")
        return "\n".join(lines) + "\n"
    lines.append(f"Posts collected: {len(analytics)}")
    lines.append("")
    lines.append("| Post | Posted | Type | Angle | Rate | Saves | Reach |")
    lines.append("|------|--------|------|-------|------|-------|-------|")
    for row in analytics:
        lines.append(
            f"| {row['post_id']} | {row['posted_at'][:16]} | {row['post_type']} | "
            f"{row['content_angle']} | {row['engagement_rate']:.4f} | {row['saves']} | {row['reach']} |"
        )
    return "\n".join(lines) + "\n"


# -- Helpers -------------------------------------------------------------------

def _to_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _post_type(media_type: str, product_type: str) -> str:
    if "REEL" in product_type or "REEL" in media_type:
        return "reel"
    if "STORY" in product_type or "STORY" in media_type:
        return "story"
    if "CAROUSEL" in media_type:
        return "carousel"
    return "feed_post"


# Angle keywords matched against caption text.
_ANGLE_PATTERNS: list[tuple[str, list[str]]] = [
    ("outdoor_glare", ["glare", "squint", "sun", "bright", "outdoor"]),
    ("visual_comfort", ["comfort", "easy on", "relax", "strain", "soothe"]),
    ("eyewear_care", ["care", "clean", "wipe", "protect", "maintain"]),
    ("style_lifestyle", ["style", "look", "aesthetic", "vibe", "outfit"]),
    ("product_detail", ["polarised", "uv", "lens", "frame", "hinge", "material"]),
    ("problem_solution", ["problem", "solution", "fix", "solve", "never again"]),
]


def _infer_angle(caption: str) -> str:
    lower = caption.lower()
    for angle, keywords in _ANGLE_PATTERNS:
        if any(kw in lower for kw in keywords):
            return angle
    return "general"


# Hook family keywords matched against caption style.
_HOOK_PATTERNS: list[tuple[str, list[str]]] = [
    ("pov", ["pov:"]),
    ("question", ["?", "did you", "have you", "what if", "ever"]),
    ("before_after", ["before", "after", "used to", "now "]),
    ("bold_claim", ["never", "always", "ruins", "game-changer", "stop"]),
    ("lifestyle", ["morning", "golden hour", "summer", "weekend", "everyday"]),
    ("problem_solution", ["problem", "solution", "fix", "solve"]),
    ("benefit", ["reduce", "improve", "increase", "protect", "enhance"]),
    ("curiosity", ["secret", "nobody", "wrong", "actually"]),
]


def _infer_hook(caption: str) -> str:
    lower = caption.lower()
    for family, keywords in _HOOK_PATTERNS:
        if any(kw in lower for kw in keywords):
            return family
    return "statement"
