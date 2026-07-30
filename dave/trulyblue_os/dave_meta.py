from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def build_meta_publish_payloads(publish_queue: list[dict[str, Any]], *, ig_user_id: str) -> list[dict[str, Any]]:
    payloads = []
    for item in publish_queue:
        payloads.append(
            {
                "asset_name": item["asset_name"],
                "workflow_id": item.get("workflow_id", ""),
                "scheduled_for": item.get("scheduled_for", ""),
                "ig_user_id": ig_user_id,
                "publish_state": item.get("publish_mode", "dry_run"),
                "endpoint": f"/{ig_user_id}/media",
                "publish_endpoint": f"/{ig_user_id}/media_publish",
                "body": {
                    "caption": item.get("payload", {}).get("caption", ""),
                    "media_type": _media_type(item.get("post_type", "feed_post")),
                    "cover_text": item.get("payload", {}).get("cover_text", ""),
                    "media_path": item.get("payload", {}).get("media_path") or item.get("media_path", ""),
                    "source_image_path": item.get("payload", {}).get("source_image_path", ""),
                    "source_video_path": item.get("payload", {}).get("source_video_path", ""),
                },
            }
        )
    return payloads


def simulate_meta_publish(payload: dict[str, Any]) -> dict[str, Any]:
    caption = payload.get("body", {}).get("caption", "").strip()
    state = payload.get("publish_state", "dry_run")
    result = {
        "asset_name": payload.get("asset_name", "unknown"),
        "workflow_id": payload.get("workflow_id", ""),
        "publish_state": state,
        "endpoint": payload.get("endpoint", ""),
        "publish_endpoint": payload.get("publish_endpoint", ""),
    }
    if state == "dry_run":
        return {**result, "status": "dry_run_ready", "would_publish": True}
    if not caption:
        return {**result, "status": "failed", "would_publish": False, "error": "Caption is required for live Meta publishing."}
    token = hashlib.sha1(f"{payload.get('workflow_id', '')}:{payload.get('asset_name', '')}".encode("utf-8")).hexdigest()[:12]
    return {**result, "status": "posted", "would_publish": True, "remote_post_id": f"meta-sim-{token}"}


def render_meta_publish_markdown(payloads: list[dict[str, Any]]) -> str:
    lines = ["# Dave Meta Publish Payloads", ""]
    if not payloads:
        lines.append("No Meta publish payloads exist yet.")
        return "\n".join(lines)
    for index, item in enumerate(payloads, start=1):
        lines.append(f"## {index}. {item['asset_name']}")
        lines.append(f"- Endpoint: {item['endpoint']}")
        lines.append(f"- State: {item['publish_state']}")
        lines.append(f"- Media type: {item['body']['media_type']}")
        lines.append(f"- Caption: {item['body']['caption']}")
        if item['body'].get("media_path"):
            lines.append(f"- Media path: {item['body']['media_path']}")
        if item.get("workflow_id"):
            lines.append(f"- Workflow ID: {item['workflow_id']}")
        lines.append("")
    return "\n".join(lines)


def write_meta_publish_payloads(payloads: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_meta_publish_payloads.json"
    markdown_path = output / "dave_meta_publish_payloads.md"
    json_path.write_text(json.dumps(payloads, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_meta_publish_markdown(payloads), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _media_type(post_type: str) -> str:
    if "reel" in post_type:
        return "REELS"
    if "story" in post_type:
        return "STORIES"
    return "IMAGE"
