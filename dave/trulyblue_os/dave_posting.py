from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_COMPOSIO_ACCOUNT_NAME = "TrulyBlueLive"


def build_publish_queue(
    approval_cards: list[dict[str, Any]],
    *,
    platform: str,
    publish_mode: str = "dry_run",
    publish_provider: str = "meta_simulator",
    composio_account_name: str = DEFAULT_COMPOSIO_ACCOUNT_NAME,
    composio_tool_slug: str = "",
    expected_instagram_username: str = "",
    expected_instagram_user_id: str = "",
) -> list[dict[str, Any]]:
    queue: list[dict[str, Any]] = []
    for card in approval_cards:
        if card.get("status") not in {"approved", "scheduled"}:
            continue
        media_path = _best_media_path(card)
        queue.append(
            {
                "asset_name": card["asset_name"],
                "workflow_id": card.get("workflow_id", ""),
                "platform": platform,
                "publish_mode": publish_mode,
                "publish_provider": publish_provider,
                "posting_window": card.get("posting_window", "unknown"),
                "post_type": card.get("post_type", "unknown"),
                "queued_at": datetime.now(timezone.utc).isoformat(),
                "scheduled_for": card.get("scheduled_for", ""),
                "media_path": media_path,
                "composio_account_name": composio_account_name if publish_provider == "composio" else "",
                "composio_tool_slug": composio_tool_slug if publish_provider == "composio" else "",
                "expected_instagram_username": expected_instagram_username if publish_provider == "composio" else "",
                "expected_instagram_user_id": expected_instagram_user_id if publish_provider == "composio" else "",
                "payload": {
                    "caption": _build_caption(card),
                    "cover_text": card.get("cover_text", ""),
                    "generation_mode": card.get("generation_mode", "unknown"),
                    "media_path": media_path,
                    "source_image_path": card.get("preview_image_path") or card.get("local_asset_path", ""),
                    "source_video_path": card.get("preview_video_path", ""),
                },
            }
        )
    return queue


def build_publish_queue_from_db(
    db_path: Path | str,
    *,
    platform: str,
    publish_mode: str = "dry_run",
    as_of: str | None = None,
    include_future: bool = True,
    publish_provider: str = "meta_simulator",
    composio_account_name: str = DEFAULT_COMPOSIO_ACCOUNT_NAME,
    composio_tool_slug: str = "",
    expected_instagram_username: str = "",
    expected_instagram_user_id: str = "",
) -> list[dict[str, Any]]:
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "select workflow_id, payload_json, scheduled_for from approval_records where status = 'scheduled' order by scheduled_for, asset_name"
        ).fetchall()
    finally:
        conn.close()
    cards = []
    cutoff = _coerce_datetime(as_of)
    for workflow_id, payload_json, scheduled_for in rows:
        payload = json.loads(payload_json)
        payload["workflow_id"] = workflow_id
        payload["status"] = "scheduled"
        if scheduled_for:
            payload["scheduled_for"] = scheduled_for
        if not include_future and _is_future_scheduled(payload.get("scheduled_for"), cutoff):
            continue
        cards.append(payload)
    return build_publish_queue(
        cards,
        platform=platform,
        publish_mode=publish_mode,
        publish_provider=publish_provider,
        composio_account_name=composio_account_name,
        composio_tool_slug=composio_tool_slug,
        expected_instagram_username=expected_instagram_username,
        expected_instagram_user_id=expected_instagram_user_id,
    )


def render_publish_queue_markdown(queue: list[dict[str, Any]]) -> str:
    lines = ["# Dave Publish Queue", ""]
    if not queue:
        lines.append("No approved posts are queued yet.")
        return "\n".join(lines)
    for index, item in enumerate(queue, start=1):
        lines.append(f"## {index}. {item['asset_name']}")
        lines.append(f"- Platform: {item['platform']}")
        lines.append(f"- Mode: {item['publish_mode']}")
        lines.append(f"- Provider: {item.get('publish_provider', 'meta_simulator')}")
        lines.append(f"- Window: {item['posting_window']}")
        if item.get("scheduled_for"):
            lines.append(f"- Scheduled for: {item['scheduled_for']}")
        if item.get("workflow_id"):
            lines.append(f"- Workflow ID: {item['workflow_id']}")
        if item.get("media_path"):
            lines.append(f"- Media path: {item['media_path']}")
        lines.append(f"- Type: {item['post_type']}")
        lines.append(f"- Caption: {item['payload']['caption']}")
        lines.append("")
    return "\n".join(lines)


def write_publish_queue(queue: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_publish_queue.json"
    markdown_path = output / "dave_publish_queue.md"
    json_path.write_text(json.dumps(queue, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_publish_queue_markdown(queue), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _build_caption(card: dict[str, Any]) -> str:
    hashtags = " ".join(card.get("hashtags", []))
    parts = [card.get("hook", "").strip(), card.get("caption", "").strip(), card.get("cta", "").strip(), hashtags.strip()]
    return "\n\n".join(part for part in parts if part)


def _best_media_path(card: dict[str, Any]) -> str:
    return str(card.get("preview_video_path") or card.get("preview_image_path") or card.get("local_asset_path") or "")


def _coerce_datetime(value: str | None) -> datetime:
    if value:
        return datetime.fromisoformat(value)
    return datetime.now(timezone.utc)


def _is_future_scheduled(scheduled_for: str | None, cutoff: datetime) -> bool:
    if not scheduled_for:
        return False
    return datetime.fromisoformat(scheduled_for) > cutoff
