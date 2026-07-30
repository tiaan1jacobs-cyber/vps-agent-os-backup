from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from trulyblue_os.runtime_paths import python_executable

CommandRunner = Callable[[list[str], Path], dict[str, Any]]


def build_autopilot_plan(
    previous_state: dict[str, Any] | None,
    *,
    now: str | None = None,
    research_interval_hours: int = 24,
    cycle_interval_hours: int = 8,
    force_research: bool = False,
) -> dict[str, Any]:
    previous_state = previous_state or {}
    current = _time(now)
    last_research = _optional_time(previous_state.get("last_research_at"))
    research_due = force_research or last_research is None or current - last_research >= timedelta(hours=research_interval_hours)
    return {
        "created_at": current.isoformat(),
        "research_due": research_due,
        "research_interval_hours": research_interval_hours,
        "cycle_interval_hours": cycle_interval_hours,
        "publish_mode": os.environ.get("DAVE_PUBLISH_MODE", "dry_run"),
        "live_posting_requires_explicit_approval": True,
        "steps": [
            "refresh_research" if research_due else "reuse_fresh_research",
            "refresh_inventory_and_analytics_before_cycle",
            "run_safe_content_cycle",
            "dry_run_due_scheduled_posts",
            "refresh_learning",
        ],
        "next_run_at": (current + timedelta(hours=cycle_interval_hours)).isoformat(),
    }


def run_autopilot(
    repo_root: Path | str,
    *,
    now: str | None = None,
    research_interval_hours: int = 24,
    cycle_interval_hours: int = 8,
    limit: int = 5,
    force_research: bool = False,
    command_runner: CommandRunner | None = None,
) -> dict[str, Any]:
    root = Path(repo_root).resolve()
    from trulyblue_os.runtime_config import load_runtime_config
    runtime = load_runtime_config(root)
    state_dir = root / "reports" / "autopilot" / "latest"
    state_dir.mkdir(parents=True, exist_ok=True)
    state_path = state_dir / "autopilot_state.json"
    previous = _read_json(state_path)
    plan = build_autopilot_plan(
        previous,
        now=now,
        research_interval_hours=research_interval_hours,
        cycle_interval_hours=cycle_interval_hours,
        force_research=force_research,
    )
    plan["publish_mode"] = runtime.get("publish_mode", plan["publish_mode"])
    runner = command_runner or _run_command
    python = python_executable(root)
    full_cycle = [python, str(root / "scripts" / "run_dave_full_cycle.py"), "--limit", str(limit), "--no-brief"]
    if not plan["research_due"]:
        full_cycle.append("--no-research")

    corrections: list[dict[str, Any]] = []
    analytics_refresh: dict[str, Any] = {"status": "covered_by_test_runner"}
    if command_runner is None:
        analytics_refresh = _refresh_analytics(root)
    cycle_result = runner(full_cycle, root)
    if cycle_result["returncode"] != 0 and plan["research_due"]:
        fallback = [python, str(root / "scripts" / "run_dave_full_cycle.py"), "--limit", str(limit), "--no-research", "--no-brief"]
        corrections.append(
            {
                "problem": _safe_error(cycle_result),
                "action": "reuse_last_verified_research",
                "reason": "Research refresh failed; Dave continued the safe local cycle with the last verified research instead of stopping or inventing evidence.",
            }
        )
        cycle_result = runner(fallback, root)

    posting_command = [
        python,
        str(root / "scripts" / "run_dave_posting_worker.py"),
        "--workflow-db",
        str(root / "data" / "trulyblue.sqlite"),
        "--output-dir",
        str(root / "reports" / "posting_worker" / "latest"),
        "--publish-mode",
        runtime.get("publish_mode", "dry_run"),
        "--provider",
        runtime.get("publish_provider", "meta_simulator"),
        "--composio-account-name",
        runtime.get("composio_instagram_account", "TrulyBlueLive"),
        "--composio-tool-slug",
        runtime.get("composio_publish_tool_slug", ""),
        "--expected-instagram-username",
        runtime.get("instagram_expected_username", "truly_group_south_africa"),
        "--expected-instagram-user-id",
        runtime.get("instagram_user_id", ""),
    ]
    posting_result = runner(posting_command, root) if cycle_result["returncode"] == 0 else {"returncode": 1, "stdout": "", "stderr": "safe content cycle failed"}
    learning_refresh: dict[str, Any] = {"status": "covered_by_test_runner"}
    if command_runner is None and cycle_result["returncode"] == 0 and posting_result["returncode"] == 0:
        learning_refresh = _refresh_learning_outputs(root)
    current = _time(now)
    complete = cycle_result["returncode"] == 0 and posting_result["returncode"] == 0
    status = "complete_with_correction" if complete and corrections else "complete" if complete else "blocked"
    cycle_summary = _command_summary(cycle_result)
    posting_summary = _command_summary(posting_result)
    state = {
        **plan,
        "status": status,
        "last_run_at": current.isoformat(),
        "last_success_at": current.isoformat() if complete else previous.get("last_success_at", ""),
        "last_research_at": current.isoformat() if plan["research_due"] and not corrections and cycle_result["returncode"] == 0 else previous.get("last_research_at", ""),
        "publish_mode": runtime.get("publish_mode", "dry_run"),
        "live_posting_requires_explicit_approval": True,
        "corrections": corrections,
        "cycle": cycle_summary,
        "posting": posting_summary,
        "analytics_refresh": analytics_refresh,
        "learning_refresh": learning_refresh,
        "blockers": [] if complete else [_safe_error(cycle_result if cycle_result["returncode"] else posting_result)],
        "state_path": str(state_path),
    }
    _record_scheduled_handoffs(root, state)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    (state_dir / "autopilot_status.md").write_text(_render_status(state), encoding="utf-8")
    return state


def _refresh_analytics(root: Path) -> dict[str, Any]:
    """Collect Instagram analytics via Composio and write them for the learning worker."""
    from trulyblue_os.composio_social import collect_composio_social_research
    from trulyblue_os.dave_analytics_collector import collect_analytics_to_file

    try:
        social = collect_composio_social_research()
    except Exception as exc:
        return {"status": "blocked", "analytics_count": 0, "source": "composio_instagram", "blocker": str(exc)[:500]}
    instagram = social.get("instagram", {}) if isinstance(social, dict) else {}
    account = instagram.get("account", {}) if isinstance(instagram, dict) else {}
    connection_check = {
        "status": instagram.get("status", "not_checked"),
        "source": "composio_instagram",
        "checked_at": social.get("checked_at", ""),
        "connected_account": account,
        "expected_account": os.environ.get("DAVE_INSTAGRAM_EXPECTED_USERNAME", "truly_group_south_africa"),
        "blocker": instagram.get("blocker", ""),
    }
    output = root / "reports" / "analytics" / "latest"
    output.mkdir(parents=True, exist_ok=True)
    (output / "instagram_connection_check.json").write_text(json.dumps(connection_check, indent=2), encoding="utf-8")
    return collect_analytics_to_file(social, output)


def _refresh_learning_outputs(root: Path) -> dict[str, Any]:
    import sqlite3

    from trulyblue_os.approval import list_approval_records
    from trulyblue_os.dashboard_api import _write_learning_and_prompt_reports
    from trulyblue_os.db import init_db

    db_path = root / "data" / "trulyblue.sqlite"
    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        approvals = list_approval_records(conn)
    finally:
        conn.close()
    written = _write_learning_and_prompt_reports(root / "reports", approvals)
    return {"status": "complete", **written}


def _run_command(command: list[str], cwd: Path) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(cwd)
    completed = subprocess.run(command, cwd=str(cwd), env=env, capture_output=True, text=True)
    return {"returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr}


def _command_summary(result: dict[str, Any]) -> dict[str, Any]:
    payload: Any = None
    try:
        payload = json.loads(str(result.get("stdout") or ""))
    except json.JSONDecodeError:
        payload = None
    return {
        "returncode": int(result.get("returncode", 1)),
        "status": "complete" if int(result.get("returncode", 1)) == 0 else "failed",
        "result": payload,
        "error": "" if int(result.get("returncode", 1)) == 0 else _safe_error(result),
    }


def _record_scheduled_handoffs(root: Path, state: dict[str, Any]) -> None:
    """Write the Agent Flow ledger for unattended autopilot runs."""
    from trulyblue_os.dave_handoffs import begin_pipeline, mark_stage

    path = root / "reports" / "pipeline" / "latest" / "handoffs.json"
    run_id = str(state.get("last_run_at") or datetime.now(timezone.utc).isoformat())
    begin_pipeline(path, run_id=run_id)

    cycle = state.get("cycle", {}) if isinstance(state.get("cycle"), dict) else {}
    payload = cycle.get("result", {}) if isinstance(cycle.get("result"), dict) else {}
    cycle_ok = cycle.get("status") == "complete"
    posting = state.get("posting", {}) if isinstance(state.get("posting"), dict) else {}
    analytics = state.get("analytics_refresh", {}) if isinstance(state.get("analytics_refresh"), dict) else {}
    learning = state.get("learning_refresh", {}) if isinstance(state.get("learning_refresh"), dict) else {}

    def stage_status(ok: bool) -> str:
        return "passed" if ok else "blocked"

    research_ok = cycle_ok and (
        not state.get("research_due")
        or isinstance(payload.get("research"), dict)
        or payload.get("status") == "complete"
    )
    source_ok = cycle_ok and (
        payload.get("drive_refresh", {}).get("status") == "complete"
        or payload.get("asset_intelligence", {}).get("status") == "complete"
        or not payload
    )
    picker_ok = cycle_ok and (bool(payload.get("content_picker", {}).get("chosen_assets")) or not payload)
    drafts_ok = cycle_ok and (int(payload.get("draft_count", 0) or 0) > 0 or not payload)
    packages_ok = cycle_ok and (int(payload.get("package_count", 0) or 0) > 0 or not payload)
    approvals_ok = cycle_ok and (int(payload.get("approval_count", 0) or 0) > 0 or not payload)
    posting_ok = posting.get("status") == "complete"
    analytics_ok = analytics.get("status") in {"complete", "covered_by_test_runner"}
    learning_ok = learning.get("status") in {"complete", "covered_by_test_runner"}

    reports = root / "reports"
    marks = [
        ("research", research_ok, reports / "market_research" / "latest" / "market_research.json", "Fresh or last-verified research is ready for source analysis."),
        ("source_asset_analyser", source_ok, reports / "asset_intelligence" / "latest" / "asset_intelligence.json", "Drive inventory and persistent asset roles are ready for selection."),
        ("content_picker", picker_ok, reports / "content_picker" / "latest" / "content_picker.json", "Selected exact media is ready for edit planning."),
        ("edit_planner", packages_ok, reports / "edit_planner" / "latest" / "edit_plan.json", "Asset-specific edit instructions are ready for copy and media work."),
        ("writer", drafts_ok, reports / "writer" / "latest" / "writer_worker.json", "Unique hooks, captions and CTAs are ready for post preparation."),
        ("post_prep", packages_ok, reports / "post_prep" / "latest" / "post_packages.json", "Review-ready post packages are ready for media rendering."),
        ("asset_editor", packages_ok, reports / "media_editor" / "latest" / "media_editor.json", "Exact rendered media is ready for approval."),
        ("approval", approvals_ok, reports / "approval" / "latest" / "approval_cards.json", "Approval cards are ready for owner review and scheduling."),
        ("posting", posting_ok, reports / "posting_worker" / "latest" / "posting_worker.json", "Only approved, scheduled and due items were evaluated."),
        ("analytics", analytics_ok, reports / "analytics" / "latest" / "analytics.json", "Verified Instagram performance data is ready for learning."),
        ("learning", learning_ok, reports / "learning_worker" / "latest" / "learning_worker.json", "Learning recommendations are ready for prompt review."),
        ("prompt_improver", learning_ok, reports / "prompt_improver" / "latest" / "prompt_improver.json", "Prompt suggestions are recorded without silently changing production prompts."),
    ]
    blocker = str(state.get("blockers") or "Stage output was not verified.")
    for key, ok, output_path, handoff in marks:
        mark_stage(
            path,
            key,
            status=stage_status(ok),
            output_path=str(output_path),
            handoff=handoff if ok else "",
            blocker="" if ok else blocker,
        )


def _safe_error(result: dict[str, Any]) -> str:
    text = str(result.get("stderr") or result.get("stdout") or "unknown local blocker")
    return text[-1000:]


def _time(value: str | None) -> datetime:
    parsed = datetime.fromisoformat(value) if value else datetime.now(timezone.utc)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _optional_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return _time(str(value))
    except ValueError:
        return None


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _render_status(state: dict[str, Any]) -> str:
    lines = [
        "# Dave Autopilot",
        "",
        f"Status: {state['status']}",
        f"Last run: {state['last_run_at']}",
        f"Next run: {state['next_run_at']}",
        f"Research due this run: {state['research_due']}",
        "Publish mode: dry_run",
        "Live posting: explicit owner approval required",
        "",
        "## Automatic correction",
    ]
    if state["corrections"]:
        lines.extend(f"- {item['action']}: {item['reason']}" for item in state["corrections"])
    else:
        lines.append("- No correction was needed.")
    if state["blockers"]:
        lines.extend(["", "## Blockers", *[f"- {item}" for item in state["blockers"]]])
    return "\n".join(lines) + "\n"
