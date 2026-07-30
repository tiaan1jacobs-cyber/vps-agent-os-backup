from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.dave_learning import build_learning_summary


def build_learning_worker_summary(
    analytics: list[dict[str, Any]] | None,
    executions: list[dict[str, Any]] | None = None,
    approvals: list[dict[str, Any]] | None = None,
    *,
    as_of: str | None = None,
    max_age_days: int = 90,
) -> dict[str, Any]:
    analytics = analytics or []
    executions = executions or []
    approvals = approvals or []
    current_approvals, expired_approvals = _current_approval_evidence(approvals, as_of=as_of, max_age_days=max_age_days)
    learning = build_learning_summary(analytics, as_of=as_of, max_age_days=max_age_days)
    execution_summary = _execution_summary(executions)
    owner_feedback = _owner_feedback_summary(current_approvals)
    return {
        "worker_name": "learning_worker",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "learning_policy": "rolling_refresh",
        "freshness": {
            "max_age_days": max_age_days,
            "active_owner_feedback_count": len(current_approvals),
            "expired_owner_feedback_count": len(expired_approvals),
            "rule": "Dave rebuilds current guidance from recent evidence; stale or superseded feedback is not a permanent rule.",
        },
        "learning_summary": learning,
        "execution_summary": execution_summary,
        "owner_feedback_summary": owner_feedback,
        "next_run_guidance": _next_run_guidance(learning, execution_summary, owner_feedback),
        "failure_lessons": _failure_lessons(executions),
    }


def write_learning_worker_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "learning_worker.json"
    markdown_path = output / "learning_worker.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_learning_worker_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_learning_worker_markdown(summary: dict[str, Any]) -> str:
    learning = summary.get("learning_summary", {})
    execution = summary.get("execution_summary", {})
    lines = [
        "# Dave Learning Worker",
        "",
        f"Generated: {summary.get('created_at', '')}",
        "",
        "## Performance winners",
        "",
        f"- Best posting window: {learning.get('best_posting_window', 'unknown')}",
        f"- Best format: {learning.get('best_format', 'unknown')}",
        f"- Best angle: {learning.get('best_angle', 'unknown')}",
        f"- Best hook family: {learning.get('best_hook_family', 'unknown')}",
        "",
        "## Posting execution",
        "",
        f"- Posted: {execution.get('posted_count', 0)}",
        f"- Failed: {execution.get('failed_count', 0)}",
        f"- Dry-run ready: {execution.get('dry_run_ready_count', 0)}",
        "",
        "## Next run guidance",
        "",
    ]
    for item in summary.get("next_run_guidance", []):
        lines.append(f"- {item}")
    lines.extend(["", "## Failure lessons", ""])
    if summary.get("failure_lessons"):
        for item in summary["failure_lessons"]:
            lines.append(f"- {item}")
    else:
        lines.append("- No failures to learn from yet.")
    feedback = summary.get("owner_feedback_summary", {})
    lines.extend(["", "## Owner approval feedback", ""])
    lines.append(f"- Approved: {feedback.get('status_counts', {}).get('approved', 0)}")
    lines.append(f"- Changes requested: {feedback.get('status_counts', {}).get('changes_requested', 0)}")
    lines.append(f"- Rejected: {feedback.get('status_counts', {}).get('rejected', 0)}")
    for item in feedback.get("change_lessons", []):
        lines.append(f"- Change lesson: {item}")
    for item in feedback.get("rejection_lessons", []):
        lines.append(f"- Rejection lesson: {item}")
    return "\n".join(lines)


def _execution_summary(executions: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "result_count": len(executions),
        "posted_count": sum(1 for item in executions if item.get("status") == "posted"),
        "failed_count": sum(1 for item in executions if item.get("status") == "failed"),
        "dry_run_ready_count": sum(1 for item in executions if item.get("status") == "dry_run_ready"),
        "not_due_count": sum(1 for item in executions if item.get("status") == "not_due"),
    }


def _next_run_guidance(learning: dict[str, Any], execution: dict[str, Any], owner_feedback: dict[str, Any] | None = None) -> list[str]:
    owner_feedback = owner_feedback or {}
    guidance = list(learning.get("next_changes", []))
    best_angle = learning.get("best_angle", "unknown")
    best_format = learning.get("best_format", "unknown")
    if best_angle != "unknown":
        guidance.append(f"Give the content picker a small boost for {best_angle} assets next run.")
    if best_format != "unknown":
        guidance.append(f"Ask the edit planner to favor {best_format} packages when asset quality allows.")
    if execution.get("failed_count", 0):
        guidance.append("Keep failed posts out of live publishing until the failure lesson is fixed.")
    for angle in owner_feedback.get("approved_angles", []):
        guidance.append(f"Owner approved {angle}; keep it as a supported angle but vary the asset families.")
    for lesson in owner_feedback.get("change_lessons", []):
        guidance.append(f"Fix requested change next run: {lesson}")
    for lesson in owner_feedback.get("rejection_lessons", []):
        guidance.append(f"Avoid rejected pattern next run: {lesson}")
    return guidance or ["Collect more analytics before changing Dave's choices."]


def _failure_lessons(executions: list[dict[str, Any]]) -> list[str]:
    lessons = []
    for item in executions:
        if item.get("status") != "failed":
            continue
        error = str(item.get("error", "Unknown publish failure."))
        lessons.append(f"{item.get('asset_name', 'unknown')}: {error}")
    return lessons


def _current_approval_evidence(
    approvals: list[dict[str, Any]],
    *,
    as_of: str | None,
    max_age_days: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    now = datetime.fromisoformat(as_of) if as_of else datetime.now(timezone.utc)
    now = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    cutoff = now - timedelta(days=max(1, max_age_days))
    current: list[dict[str, Any]] = []
    expired: list[dict[str, Any]] = []
    newest_by_asset: dict[str, tuple[datetime, dict[str, Any]]] = {}
    for item in approvals:
        raw = str(item.get("updated_at") or item.get("created_at") or "")
        try:
            observed = datetime.fromisoformat(raw) if raw else now
            observed = observed if observed.tzinfo else observed.replace(tzinfo=timezone.utc)
        except ValueError:
            observed = now
        if observed < cutoff:
            expired.append(item)
            continue
        asset = str(item.get("asset_name") or item.get("workflow_id") or id(item))
        previous = newest_by_asset.get(asset)
        if previous is None or observed >= previous[0]:
            if previous is not None:
                expired.append(previous[1])
            newest_by_asset[asset] = (observed, item)
        else:
            expired.append(item)
    current.extend(pair[1] for pair in newest_by_asset.values())
    return current, expired


def _owner_feedback_summary(approvals: list[dict[str, Any]]) -> dict[str, Any]:
    status_counts: dict[str, int] = {}
    approved_angles: list[str] = []
    approved_formats: list[str] = []
    rejected_assets: list[str] = []
    change_lessons: list[str] = []
    rejection_lessons: list[str] = []
    for item in approvals:
        status = str(item.get("status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        angles = _approval_angles(item)
        post_type = str(item.get("post_type") or "")
        if status in {"approved", "scheduled", "posted"}:
            for angle in angles:
                if angle and angle not in approved_angles:
                    approved_angles.append(angle)
            if post_type and post_type not in approved_formats:
                approved_formats.append(post_type)
        if status == "changes_requested":
            change_lessons.append(_feedback_lesson(item, "change_reason"))
        if status == "rejected":
            asset = str(item.get("asset_name") or "unknown")
            rejected_assets.append(asset)
            rejection_lessons.append(_feedback_lesson(item, "reject_reason"))
    return {
        "sample_size": len(approvals),
        "status_counts": status_counts,
        "approved_angles": approved_angles,
        "approved_formats": approved_formats,
        "rejected_assets": rejected_assets,
        "change_lessons": [lesson for lesson in change_lessons if lesson],
        "rejection_lessons": [lesson for lesson in rejection_lessons if lesson],
    }


def _approval_angles(item: dict[str, Any]) -> list[str]:
    direct = item.get("content_angle")
    if direct:
        return [str(direct)]
    metadata = item.get("writer_metadata", {}) or {}
    angles = metadata.get("priority_angles") or []
    if isinstance(angles, str):
        return [angles]
    return [str(angle) for angle in angles if angle]


def _feedback_lesson(item: dict[str, Any], reason_key: str) -> str:
    asset = str(item.get("asset_name") or "unknown")
    reason = str(item.get(reason_key) or item.get("feedback") or item.get("reason") or _latest_note_text(item) or "No reason captured.")
    return f"{asset}: {reason}"


def _latest_note_text(item: dict[str, Any]) -> str:
    notes = item.get("notes") or []
    if not isinstance(notes, list) or not notes:
        return ""
    latest = notes[-1]
    if isinstance(latest, dict):
        return str(latest.get("text") or "")
    return str(latest)
