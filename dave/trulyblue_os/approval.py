from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def _post_path(pack_dir: Path | str) -> Path:
    return Path(pack_dir) / "post.json"


def _load(pack_dir: Path | str) -> dict[str, Any]:
    return json.loads(_post_path(pack_dir).read_text(encoding="utf-8"))


def _save(pack_dir: Path | str, payload: dict[str, Any]) -> dict[str, Any]:
    _post_path(pack_dir).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return payload


def approve_pack(pack_dir: Path | str, approver: str) -> dict[str, Any]:
    """Move a review pack to approved after quality passed."""
    payload = _load(pack_dir)
    if payload.get("status") != "review":
        raise ValueError("only review packs can be approved")
    if not payload.get("quality_report", {}).get("passed"):
        raise ValueError("cannot approve pack that failed quality")
    payload["status"] = "approved"
    payload["approved_by"] = approver
    payload["approved_at"] = datetime.now(timezone.utc).isoformat()
    return _save(pack_dir, payload)


def schedule_pack(pack_dir: Path | str, scheduled_for: str) -> dict[str, Any]:
    """Move an approved pack into the schedule."""
    payload = _load(pack_dir)
    if payload.get("status") != "approved":
        raise ValueError("only approved packs can be scheduled")
    payload["status"] = "scheduled"
    payload["scheduled_for"] = scheduled_for
    return _save(pack_dir, payload)


def dry_run_publish_payload(pack_dir: Path | str) -> dict[str, Any]:
    """Build the future publishing payload without posting anything."""
    payload = _load(pack_dir)
    if payload.get("status") != "scheduled":
        raise ValueError("only scheduled packs can be dry-run published")
    if not payload.get("quality_report", {}).get("passed"):
        raise ValueError("cannot dry-run pack that failed quality")

    post = payload["post"]
    asset = payload["asset"]
    return {
        "mode": "dry_run",
        "would_publish": True,
        "post_id": payload["post_id"],
        "platform": "instagram_or_facebook_later",
        "content_format": payload.get("decision", {}).get("content_format", "feed_post"),
        "caption": post["caption"],
        "hashtags": post["hashtags"],
        "media_source": asset.get("drive_url", asset.get("webViewLink", "")),
        "scheduled_for": payload.get("scheduled_for"),
    }


def sync_approval_cards(conn: sqlite3.Connection, cards: list[dict[str, Any]], run_id: str) -> list[dict[str, Any]]:
    synced = []
    for card in cards:
        row = conn.execute(
            "select workflow_id, status, scheduled_for, updated_by from approval_records where run_id = ? and asset_name = ?",
            (run_id, card["asset_name"]),
        ).fetchone()
        workflow_id = row[0] if row else str(uuid4())
        status = row[1] if row else card.get("status", "needs_approval")
        scheduled_for = row[2] if row else card.get("scheduled_for")
        updated_by = row[3] if row else card.get("updated_by")
        enriched = {
            **card,
            "workflow_id": workflow_id,
            "status": status,
        }
        if scheduled_for:
            enriched["scheduled_for"] = scheduled_for
        if updated_by:
            enriched["updated_by"] = updated_by
        conn.execute(
            """
            insert into approval_records (workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by)
            values (?, ?, ?, ?, ?, ?, ?)
            on conflict(workflow_id) do update set
                status=excluded.status,
                payload_json=excluded.payload_json,
                scheduled_for=excluded.scheduled_for,
                updated_by=excluded.updated_by,
                updated_at=current_timestamp
            """,
            (
                workflow_id,
                run_id,
                card["asset_name"],
                enriched["status"],
                json.dumps(enriched, sort_keys=True),
                enriched.get("scheduled_for"),
                enriched.get("updated_by"),
            ),
        )
        synced.append(enriched)
    conn.commit()
    return synced


def list_approval_records(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "select workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by from approval_records order by created_at, asset_name"
    ).fetchall()
    records = []
    for workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by in rows:
        payload = json.loads(payload_json)
        payload.update(
            {
                "workflow_id": workflow_id,
                "run_id": run_id,
                "asset_name": asset_name,
                "status": status,
            }
        )
        if scheduled_for:
            payload["scheduled_for"] = scheduled_for
        if updated_by:
            payload["updated_by"] = updated_by
        records.append(payload)
    return records


def read_approval_record(db_path: Path | str, workflow_id: str) -> dict[str, Any]:
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "select workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by from approval_records where workflow_id = ?",
            (workflow_id,),
        ).fetchone()
        if not row:
            raise ValueError("approval record not found")
        payload = json.loads(row[4])
        payload.update({"workflow_id": row[0], "run_id": row[1], "asset_name": row[2], "status": row[3]})
        if row[5]:
            payload["scheduled_for"] = row[5]
        if row[6]:
            payload["updated_by"] = row[6]
        return payload
    finally:
        conn.close()


def apply_approval_action(
    db_path: Path | str,
    workflow_id: str,
    *,
    action: str,
    actor: str,
    scheduled_for: str | None = None,
    approval_dir: Path | str | None = None,
) -> dict[str, Any]:
    status_map = {
        "approve": "approved",
        "reject": "rejected",
        "request_change": "changes_requested",
        "send_back": "needs_approval",
        "schedule": "scheduled",
        "mark_posted": "posted",
        "mark_failed": "failed",
    }
    next_status = status_map.get(action)
    if not next_status:
        raise ValueError(f"unknown approval action: {action}")
    conn = sqlite3.connect(db_path)
    try:
        payload = transition_approval_record(conn, workflow_id, status=next_status, actor=actor, scheduled_for=scheduled_for)
    finally:
        conn.close()
    if approval_dir is not None:
        _rewrite_approval_dashboard_state(approval_dir, payload)
    return payload


def _rewrite_approval_dashboard_state(approval_dir: Path | str, updated_payload: dict[str, Any]) -> None:
    approval_path = Path(approval_dir) / "approval_cards.json"
    if not approval_path.exists():
        return
    cards = json.loads(approval_path.read_text(encoding="utf-8"))
    rewritten = []
    for card in cards:
        if card.get("workflow_id") == updated_payload.get("workflow_id"):
            merged = {**card, **updated_payload}
            rewritten.append(merged)
        else:
            rewritten.append(card)
    approval_path.write_text(json.dumps(rewritten, indent=2, sort_keys=True), encoding="utf-8")
    html_path = Path(approval_dir) / "approval_dashboard.html"
    if html_path.exists():
        from trulyblue_os.dave_approval import write_approval_dashboard

        write_approval_dashboard(rewritten, approval_dir)


def transition_approval_record(
    conn: sqlite3.Connection,
    workflow_id: str,
    *,
    status: str,
    actor: str,
    scheduled_for: str | None = None,
) -> dict[str, Any]:
    row = conn.execute(
        "select run_id, asset_name, status, payload_json from approval_records where workflow_id = ?",
        (workflow_id,),
    ).fetchone()
    if not row:
        raise ValueError("approval record not found")
    run_id, asset_name, current_status, payload_json = row
    _ensure_allowed_transition(current_status, status, scheduled_for)
    payload = json.loads(payload_json)
    payload["workflow_id"] = workflow_id
    payload["run_id"] = run_id
    payload["asset_name"] = asset_name
    payload["status"] = status
    payload["updated_by"] = actor
    if scheduled_for:
        payload["scheduled_for"] = scheduled_for
    elif status != "scheduled":
        payload.pop("scheduled_for", None)
    conn.execute(
        """
        update approval_records
        set status = ?, payload_json = ?, scheduled_for = ?, updated_by = ?, updated_at = current_timestamp
        where workflow_id = ?
        """,
        (status, json.dumps(payload, sort_keys=True), payload.get("scheduled_for"), actor, workflow_id),
    )
    conn.commit()
    return payload


def _ensure_allowed_transition(current_status: str, next_status: str, scheduled_for: str | None) -> None:
    allowed = {
        "needs_approval": {"approved", "rejected", "changes_requested"},
        "changes_requested": {"needs_approval", "rejected", "approved"},
        "approved": {"scheduled", "rejected"},
        "scheduled": {"posted", "failed"},
        "posted": set(),
        "failed": set(),
        "rejected": set(),
    }
    if next_status not in allowed.get(current_status, set()):
        raise ValueError(f"cannot move approval record from {current_status} to {next_status}")
    if next_status == "scheduled" and not scheduled_for:
        raise ValueError("scheduled records require scheduled_for")
