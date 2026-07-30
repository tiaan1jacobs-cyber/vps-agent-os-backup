from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.approval import apply_approval_action
from trulyblue_os.dave_composio import build_composio_publish_request, execute_composio_publish
from trulyblue_os.dave_meta import build_meta_publish_payloads, simulate_meta_publish


DEFAULT_IG_USER_ID = "dry-run-ig-user"


def execute_publish_queue(
    queue: list[dict[str, Any]],
    *,
    workflow_db_path: Path | str | None = None,
    ig_user_id: str = DEFAULT_IG_USER_ID,
    as_of: str | None = None,
) -> list[dict[str, Any]]:
    results = []
    cutoff = _coerce_datetime(as_of)
    for item in queue:
        if _is_future_scheduled(item.get("scheduled_for"), cutoff):
            results.append(
                {
                    "asset_name": item.get("asset_name", "unknown"),
                    "workflow_id": item.get("workflow_id", ""),
                    "platform": item.get("platform", "unknown"),
                    "publish_mode": item.get("publish_mode", "dry_run"),
                    "publish_provider": item.get("publish_provider", "meta_simulator"),
                    "scheduled_for": item.get("scheduled_for", ""),
                    "executed_at": cutoff.isoformat(),
                    "caption": item.get("payload", {}).get("caption", ""),
                    "status": "not_due",
                    "error": "Scheduled publish time has not arrived yet.",
                }
            )
            continue
        meta_payload = build_meta_publish_payloads([item], ig_user_id=ig_user_id)[0]
        publish_result = _execute_item_publish(item, meta_payload)
        result = {
            "asset_name": item.get("asset_name", "unknown"),
            "workflow_id": item.get("workflow_id", ""),
            "platform": item.get("platform", "unknown"),
            "publish_mode": item.get("publish_mode", "dry_run"),
            "publish_provider": item.get("publish_provider", "meta_simulator"),
            "scheduled_for": item.get("scheduled_for", ""),
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "caption": item.get("payload", {}).get("caption", ""),
            **publish_result,
        }
        if workflow_db_path and item.get("workflow_id"):
            if result["status"] == "posted":
                apply_approval_action(workflow_db_path, item["workflow_id"], action="mark_posted", actor="Dave")
            elif result["status"] == "failed" and not result.get("external_blocker"):
                apply_approval_action(workflow_db_path, item["workflow_id"], action="mark_failed", actor="Dave")
        results.append(result)
    return results


def render_publish_execution_markdown(results: list[dict[str, Any]]) -> str:
    lines = ["# Dave Publish Execution", ""]
    if not results:
        lines.append("No publish execution results yet.")
        return "\n".join(lines)
    for index, item in enumerate(results, start=1):
        lines.append(f"## {index}. {item['asset_name']}")
        lines.append(f"- Status: {item['status']}")
        lines.append(f"- Platform: {item['platform']}")
        lines.append(f"- Mode: {item['publish_mode']}")
        lines.append(f"- Provider: {item.get('publish_provider', 'meta_simulator')}")
        if item.get("workflow_id"):
            lines.append(f"- Workflow ID: {item['workflow_id']}")
        if item.get("remote_post_id"):
            lines.append(f"- Remote Post ID: {item['remote_post_id']}")
        if item.get("tool_slug"):
            lines.append(f"- Tool slug: {item['tool_slug']}")
        if item.get("error"):
            lines.append(f"- Error: {item['error']}")
        if item.get("scheduled_for"):
            lines.append(f"- Scheduled for: {item['scheduled_for']}")
        lines.append(f"- Executed at: {item['executed_at']}")
        lines.append("")
    return "\n".join(lines)


def write_publish_execution_report(results: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_publish_execution.json"
    markdown_path = output / "dave_publish_execution.md"
    json_path.write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_publish_execution_markdown(results), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _execute_item_publish(item: dict[str, Any], meta_payload: dict[str, Any]) -> dict[str, Any]:
    provider = item.get("publish_provider", "meta_simulator")
    if provider == "composio" and item.get("publish_mode") == "live":
        request = build_composio_publish_request(
            meta_payload,
            account_name=item.get("composio_account_name", "TrulyBlueLive") or "TrulyBlueLive",
            tool_slug=item.get("composio_tool_slug", ""),
        )
        request.update(
            {
                "expected_instagram_username": item.get("expected_instagram_username", ""),
                "expected_instagram_user_id": item.get("expected_instagram_user_id", ""),
            }
        )
        return execute_composio_publish(request)
    return simulate_meta_publish(meta_payload)


def _coerce_datetime(value: str | None) -> datetime:
    if value:
        return datetime.fromisoformat(value)
    return datetime.now(timezone.utc)


def _is_future_scheduled(scheduled_for: str | None, cutoff: datetime) -> bool:
    if not scheduled_for:
        return False
    return datetime.fromisoformat(scheduled_for) > cutoff
