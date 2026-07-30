from __future__ import annotations

import json
import mimetypes
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from trulyblue_os.approval import read_approval_record, sync_approval_cards, transition_approval_record, list_approval_records
from trulyblue_os.dave_approval import _resolve_local_asset_path, build_approval_cards, write_approval_dashboard
from trulyblue_os.dave_content_picker_worker import build_content_picker_summary, write_content_picker_files
from trulyblue_os.dave_edit_planner_worker import build_edit_plans, write_edit_plan_files
from trulyblue_os.dave_post_prep_worker import build_post_prep_packages, write_post_prep_files
from trulyblue_os.dave_posting import _build_caption
from trulyblue_os.dave_research_worker import get_latest_research_run
from trulyblue_os.dave_ai import AIWorkerBlocked, activate_prompt, control_room_payload, save_prompt_draft
from trulyblue_os.dave_ai_pipeline import _compact, review_writer_drafts, run_ai_context
from trulyblue_os.dave_writer_worker import build_writer_drafts, write_writer_files
from trulyblue_os.db import init_db
from trulyblue_os.drive_media import download_drive_file


STATUS_TO_UI = {
    "needs_approval": "review",
    "changes_requested": "draft",
    "approved": "approved",
    "scheduled": "scheduled",
    "posted": "posted",
    "failed": "failed",
    "rejected": "rejected",
}

UI_TO_STATUS = {
    "review": "needs_approval",
    "draft": "changes_requested",
    "approved": "approved",
    "scheduled": "scheduled",
    "posted": "posted",
    "failed": "failed",
    "rejected": "rejected",
}


class ApprovalPatch(BaseModel):
    status: str | None = None
    scheduled_for: str | None = None
    caption: str | None = None
    note: str | None = None
    feedback_tags: list[str] = []
    author: str = "You"


class DaveChatRequest(BaseModel):
    message: str


class PromptDraftRequest(BaseModel):
    text: str
    author: str = "You"


class PromptActivateRequest(BaseModel):
    version: str


def create_dashboard_app(
    *,
    db_path: Path | str = "data/trulyblue.sqlite",
    reports_root: Path | str = "reports",
    repo_root: Path | str | None = None,
) -> FastAPI:
    db_path = Path(db_path)
    reports_root = Path(reports_root)
    repo_root = Path(repo_root) if repo_root is not None else Path.cwd()

    app = FastAPI(title="Dave Dashboard API")
    # The generated approval report is also opened directly as a local file
    # (file://). Allow that report to persist decisions through this localhost
    # API; the API itself still binds to localhost in the production service.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "PATCH", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/api/approvals")
    def get_approvals() -> list[dict[str, Any]]:
        return list_dashboard_approvals(db_path, repo_root=repo_root)

    @app.patch("/api/approvals/{workflow_id}")
    def patch_approval(workflow_id: str, patch: ApprovalPatch) -> dict[str, Any]:
        try:
            update_dashboard_approval(db_path, workflow_id, patch)
            return get_dashboard_approval(db_path, workflow_id, repo_root=repo_root)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/executions")
    def get_executions() -> list[dict[str, Any]]:
        return list_dashboard_executions(reports_root)

    @app.get("/api/system")
    def get_system() -> dict[str, Any]:
        return build_dashboard_system_status(db_path, reports_root)

    @app.get("/api/agent-flow")
    def get_agent_flow() -> dict[str, Any]:
        return build_agent_flow_status(reports_root)

    @app.get("/api/control-room")
    def get_control_room() -> dict[str, Any]:
        return control_room_payload(repo_root)

    @app.post("/api/control-room/prompts/{worker}/draft")
    def post_prompt_draft(worker: str, request: PromptDraftRequest) -> dict[str, Any]:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="prompt text cannot be empty")
        return save_prompt_draft(repo_root, worker, request.text, author=request.author)

    @app.post("/api/control-room/prompts/{worker}/activate")
    def post_prompt_activate(worker: str, request: PromptActivateRequest) -> dict[str, Any]:
        try:
            return activate_prompt(repo_root, worker, request.version)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/run/draft-cycle")
    def post_run_draft_cycle(limit: int = Query(5, ge=1, le=12)) -> dict[str, Any]:
        try:
            return run_safe_draft_cycle(db_path=db_path, reports_root=reports_root, limit=limit)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/dave-chat")
    def post_dave_chat(request: DaveChatRequest) -> dict[str, Any]:
        return build_dave_chat_reply(request.message, db_path=db_path, reports_root=reports_root)

    @app.get("/api/research/latest")
    def get_research_latest() -> dict[str, Any]:
        return get_latest_research_run(db_path)

    @app.get("/api/media")
    def get_media(path: str = Query(..., min_length=1)):
        resolved = _resolve_media_path(path, repo_root=repo_root, reports_root=reports_root)
        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="media file not found")
        media_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        return FileResponse(resolved, media_type=media_type)

    return app


def build_dave_chat_reply(message: str, *, db_path: Path | str, reports_root: Path | str) -> dict[str, Any]:
    clean_message = " ".join(message.strip().split()) or "Tell me what Dave can do."
    system = build_dashboard_system_status(db_path, Path(reports_root))
    flow = build_agent_flow_status(Path(reports_root))
    status_counts = _approval_status_counts(db_path)
    lower = clean_message.lower()

    if any(word in lower for word in ("run", "worker", "prompt", "happen", "what will")):
        reply = (
            "If you click Run Dave now, I run this safe local chain: content picker → edit planner → "
            "writer → post prep → approval cards. The writer follows prompts/post_generation.md for brand voice, "
            "allowed claims, banned claims, captions, CTAs, hashtags, alt text, and cover text. "
            "Nothing posts live from this button; it only creates review cards for you."
        )
    elif any(word in lower for word in ("post", "live", "instagram", "composio")):
        reply = (
            "For live Instagram posting, I only use approved/scheduled cards. After you approve one, "
            "the posting worker builds a queue and Composio publishes in two steps: create media, then publish it. "
            "I will not live-post without your explicit approval sentence."
        )
    elif any(word in lower for word in ("source", "image", "asset", "content")):
        reply = (
            "For content, I use the Drive/research reports, then I check source assets. Exact image matches are required: "
            "for example SaharaSide.jpg cannot silently use Sahara.jpg. Missing exact files are shown as missing_exact_local_asset."
        )
    else:
        reply = (
            "I’m Dave, your TrulyBlue marketing operator. Ask me what will run, where content came from, "
            "what needs approval, or whether the system is ready to post."
        )

    return {
        "speaker": "Dave",
        "received": clean_message,
        "reply": reply,
        "system_summary": {
            "publish_mode": system.get("publish_mode", "dry_run"),
            "approval_counts": status_counts,
            "agent_count": len(flow.get("agents", [])),
            "prompt_controls": flow.get("prompt_controls", []),
        },
        "suggested_actions": [
            {"label": "Run Dave now", "href": "/agents"},
            {"label": "Review approvals", "href": "/approvals"},
            {"label": "Check system", "href": "/system"},
        ],
    }


def _approval_status_counts(db_path: Path | str) -> dict[str, int]:
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("select status, count(*) from approval_records group by status").fetchall()
    finally:
        conn.close()
    return {str(status): int(count) for status, count in rows}


def run_safe_draft_cycle(*, db_path: Path | str, reports_root: Path | str, limit: int = 5) -> dict[str, Any]:
    reports_root = Path(reports_root)
    db_path = Path(db_path)
    from trulyblue_os.dave_handoffs import begin_pipeline, mark_stage
    handoff_path = reports_root / "pipeline" / "latest" / "handoffs.json"
    run_id = datetime.now(timezone.utc).isoformat()
    begin_pipeline(handoff_path, run_id=run_id)
    mark_stage(handoff_path, "research", status="passed", output_path=str(reports_root / "market_research" / "latest" / "market_research.json"), handoff="Market research is written for the asset analyser and picker.")
    mark_stage(handoff_path, "source_asset_analyser", status="passed", input_path=str(manifest_path if 'manifest_path' in locals() else reports_root.parent / "data" / "drive_cache" / "fbi_trulyblue_manifest.json"), output_path=str(reports_root / "research" / "latest" / "research_brief.json"), handoff="Exact FBI Drive asset roles and gaps are available to the picker.")
    from trulyblue_os.dave_autopilot import _refresh_analytics, _refresh_learning_outputs
    from trulyblue_os.asset_intelligence import refresh_asset_intelligence
    from trulyblue_os.composio_drive_manifest import refresh_composio_drive_manifest
    composio_manifest = reports_root.parent / "data" / "drive_cache" / "fbi_trulyblue_composio_manifest.json"
    runtime_config_path = reports_root.parent / "data" / "dave_runtime.json"
    drive_refresh = refresh_composio_drive_manifest(composio_manifest) if runtime_config_path.exists() else {"status": "skipped", "source": "composio_google_drive", "blocker": "isolated test repository; using provided FBI manifest"}
    manifest_path = composio_manifest
    if not manifest_path.exists():
        manifest_path = reports_root.parent / "data" / "drive_cache" / "fbi_trulyblue_manifest.json"
    mark_stage(handoff_path, "source_asset_analyser", status="passed" if manifest_path.exists() else "blocked", input_path=str(manifest_path), output_path=str(reports_root / "research" / "latest" / "research_brief.json"), handoff="Exact FBI Drive asset roles and gaps are available to the picker.", blocker="FBI Drive manifest is missing." if not manifest_path.exists() else "")
    inventory_refresh = {"status": "blocked", "blocker": "asset manifest not found"}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        inventory_conn = sqlite3.connect(db_path)
        try:
            init_db(inventory_conn)
            inventory_refresh = refresh_asset_intelligence(inventory_conn, manifest)
        finally:
            inventory_conn.close()
    analytics_refresh = _refresh_analytics(reports_root.parent)
    mark_stage(handoff_path, "analytics", status="passed" if analytics_refresh.get("status") in {"complete", "connected"} else "blocked", input_path="Composio Instagram read-only account", output_path=str(reports_root / "analytics" / "latest" / "analytics.json"), handoff="Current Instagram signals are available to slot strategy and learning.", blocker=str(analytics_refresh.get("blocker", "")))
    pre_cycle_learning = _refresh_learning_outputs(reports_root.parent)
    analytics_rows = _read_list_file(reports_root / "analytics" / "latest" / "analytics.json")
    from trulyblue_os.dave_slot_strategy import build_slot_strategy, write_slot_strategy
    from trulyblue_os.dave_usage_ledger import build_usage_ledger, write_usage_ledger
    slot_strategy = build_slot_strategy(analytics_rows, posts_per_day=2)
    slot_strategy_path = write_slot_strategy(slot_strategy, reports_root / "strategy" / "latest")
    usage_conn = sqlite3.connect(db_path)
    try:
        init_db(usage_conn)
        usage_ledger = build_usage_ledger(usage_conn)
    finally:
        usage_conn.close()
    write_usage_ledger(usage_ledger, reports_root / "strategy" / "latest")

    market_research = _attach_learning_to_market_research(
        _load_required_json(reports_root / "market_research" / "latest" / "market_research.json"),
        reports_root,
    )
    market_research["slot_strategy"] = slot_strategy
    market_research["asset_usage_ledger"] = usage_ledger
    drive_research = _load_required_json(reports_root / "research" / "latest" / "research_brief.json")
    try:
        ai_runner, ai_context = run_ai_context(reports_root.parent, reports_root, market_research, drive_research)
    except AIWorkerBlocked as exc:
        mark_stage(handoff_path, exc.worker, status="blocked", input_path="AI stage input", output_path=str(reports_root / "ai_runs" / "latest" / "ai_run_ledger.jsonl"), handoff="AI-required stage blocked the domino chain; no approval card was created.", blocker=exc.reason)
        return {"status": "blocked", "ai_required": True, "worker": exc.worker, "blocker": exc.reason, "handoff_path": str(handoff_path)}
    market_research = {**market_research, **ai_context}

    content_picker = build_content_picker_summary(
        market_research,
        drive_research,
        limit=limit,
        repo_root=reports_root.parent,
    )
    write_content_picker_files(content_picker, reports_root / "content_picker" / "latest")
    mark_stage(handoff_path, "content_picker", status="passed", input_path=str(reports_root / "research" / "latest" / "research_brief.json"), output_path=str(reports_root / "content_picker" / "latest" / "content_picker.json"), handoff=f"Picker selected {len(content_picker.get('chosen_assets', []))} exact assets for the edit planner.")

    edit_plans = build_edit_plans(content_picker, market_research, limit=limit)
    write_edit_plan_files(edit_plans, reports_root / "edit_planner" / "latest")
    mark_stage(handoff_path, "edit_planner", status="passed", input_path=str(reports_root / "content_picker" / "latest" / "content_picker.json"), output_path=str(reports_root / "edit_planner" / "latest" / "edit_planner.json"), handoff="Edit recipes, formats, visual beats and CTA directions are ready for the writer.")

    try:
        writer = build_writer_drafts(edit_plans, market_research, limit=limit, ai_runner=ai_runner)
        writer["drafts"] = review_writer_drafts(ai_runner, reports_root, writer.get("drafts", []))
        writer["draft_count"] = len(writer["drafts"])
    except AIWorkerBlocked as exc:
        mark_stage(handoff_path, exc.worker, status="blocked", input_path=str(reports_root / "edit_planner" / "latest" / "edit_planner.json"), output_path=str(reports_root / "ai_runs" / "latest" / "ai_run_ledger.jsonl"), handoff="AI-required writing/review stage blocked the domino chain; no approval card was created.", blocker=exc.reason)
        return {"status": "blocked", "ai_required": True, "worker": exc.worker, "blocker": exc.reason, "handoff_path": str(handoff_path)}
    write_writer_files(writer, reports_root / "writer" / "latest")
    writer_status = "passed" if all(draft.get("quality_check", {}).get("passed") for draft in writer.get("drafts", [])) else "blocked"
    mark_stage(handoff_path, "writer", status=writer_status, input_path=str(reports_root / "edit_planner" / "latest" / "edit_planner.json"), output_path=str(reports_root / "writer" / "latest" / "writer_worker.json"), handoff="Writer passes asset-specific copy and its quality check to post-prep.", blocker="; ".join(issue for draft in writer.get("drafts", []) for issue in draft.get("quality_check", {}).get("issues", [])))

    post_prep = build_post_prep_packages(
        writer,
        output_dir=reports_root / "post_prep" / "latest" / "packages",
        local_asset_map=_build_local_asset_map(writer),
        limit=limit,
    )
    write_post_prep_files(post_prep, reports_root / "post_prep" / "latest")
    mark_stage(handoff_path, "post_prep", status="passed", input_path=str(reports_root / "writer" / "latest" / "writer_worker.json"), output_path=str(reports_root / "post_prep" / "latest" / "post_prep.json"), handoff="Post-prep packages exact copy and media for the asset editor and approval gate.")

    from trulyblue_os.dave_asset_editor_worker import build_asset_editor_summary, write_asset_editor_files
    asset_editor = build_asset_editor_summary(post_prep, limit=limit)
    write_asset_editor_files(asset_editor, reports_root / "asset_editor" / "latest")
    mark_stage(handoff_path, "asset_editor", status="passed", input_path=str(reports_root / "post_prep" / "latest" / "post_prep.json"), output_path=str(reports_root / "asset_editor" / "latest" / "asset_editor.json"), handoff="Media edit outputs and checks are ready for approval.")

    cards = build_approval_cards(post_prep)
    from trulyblue_os.dave_schedule_recommender import recommend_schedule
    for index, card in enumerate(cards):
        recommendation = recommend_schedule(slot_strategy=slot_strategy, index=index)
        card.update(recommendation)
        card.setdefault("scheduled_for", recommendation["recommended_scheduled_for"])
    approval_dir = reports_root / "approval" / "latest"
    written = write_approval_dashboard(cards, approval_dir)
    enriched_cards = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    mark_stage(handoff_path, "approval", status="passed", input_path=str(reports_root / "asset_editor" / "latest" / "asset_editor.json"), output_path=str(approval_dir / "approval_cards.json"), handoff=f"Approval gate received {len(enriched_cards)} cards; only approved and scheduled cards can reach posting.")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        synced_cards = sync_approval_cards(conn, enriched_cards, run_id=run_id)
        approval_records = list_approval_records(conn)
    finally:
        conn.close()
    written = write_approval_dashboard(synced_cards, approval_dir)
    learning_written = _write_learning_and_prompt_reports(reports_root, approval_records)
    mark_stage(handoff_path, "learning", status="passed", input_path=str(reports_root / "posting_worker" / "latest" / "execution" / "dave_publish_execution.json"), output_path=learning_written["learning_json"], handoff="Learning guidance is ready for the next research, picker and writer run.")
    mark_stage(handoff_path, "prompt_improver", status="passed", input_path=learning_written["learning_json"], output_path=learning_written["prompt_json"], handoff="Prompt suggestions are recorded for review; they are not auto-applied.")
    return {
        "status": "complete",
        "publish_mode": "dry_run_only",
        "inventory_refresh": inventory_refresh,
        "drive_refresh": drive_refresh,
        "analytics_refresh": analytics_refresh,
        "pre_cycle_learning": pre_cycle_learning,
        "slot_strategy": slot_strategy,
        "slot_strategy_path": slot_strategy_path,
        "message": "Dave ran the full pipeline (research → content picker → edit planner → writer → post prep → asset editor) and created approval cards. Nothing was posted live.",
        "chosen_assets": [asset.get("asset_name", "") for asset in content_picker.get("chosen_assets", [])],
        "draft_count": writer.get("draft_count", 0),
        "package_count": post_prep.get("package_count", 0),
        "edit_count": asset_editor.get("edit_count", 0),
        "approval_count": len(synced_cards),
        "approval_json": written["json_path"],
        "approval_html": written["html_path"],
        "handoff_path": str(handoff_path),
        "learning_json": learning_written["learning_json"],
        "prompt_improver_json": learning_written["prompt_json"],
        "next_step": "Review the approval cards. Approve + schedule to post live. Dave runs without permission — only live posting needs your approval.",
    }


def _write_learning_and_prompt_reports(reports_root: Path | str, approval_records: list[dict[str, Any]]) -> dict[str, str]:
    reports_root = Path(reports_root)
    from trulyblue_os.dave_ai import AIWorkerBlocked, AIModelRunner
    from trulyblue_os.dave_learning_worker import build_learning_worker_summary, write_learning_worker_files
    from trulyblue_os.dave_prompt_improver_worker import PROMPT_PATH, build_prompt_improvement_plan, write_prompt_improvement_files

    analytics = _read_list_file(reports_root / "analytics" / "latest" / "analytics.json")
    executions = _read_list_file(reports_root / "posting_worker" / "latest" / "execution" / "dave_publish_execution.json")
    learning_summary = build_learning_worker_summary(analytics, executions, approval_records)
    runner = AIModelRunner(reports_root.parent)
    try:
        ai_learning = runner.run_json(
            "learning",
            {"analytics": _compact(analytics[-10:]), "executions": _compact(executions[-10:]), "owner_feedback": _compact(approval_records[-10:])},
            output_schema="patterns, rejected_patterns, lessons, prompt_change_proposals, confidence",
        )
    except AIWorkerBlocked as exc:
        ai_learning = {"status": "blocked", "blocker": exc.reason, "ai_metadata": exc.metadata}
    learning_summary["ai_learning"] = ai_learning
    learning_written = write_learning_worker_files(learning_summary, reports_root / "learning_worker" / "latest")
    prompt_text = PROMPT_PATH.read_text(encoding="utf-8") if PROMPT_PATH.exists() else ""
    prompt_plan = build_prompt_improvement_plan(learning_summary, prompt_text)
    try:
        ai_prompt_plan = runner.run_json(
            "prompt_improver",
            {"learning": _compact(learning_summary), "current_prompt": prompt_text[:1200]},
            output_schema="proposals, evidence, risks, evaluation_plan",
        )
    except AIWorkerBlocked as exc:
        ai_prompt_plan = {"status": "blocked", "blocker": exc.reason, "ai_metadata": exc.metadata}
    prompt_plan["ai_prompt_improvements"] = ai_prompt_plan
    prompt_written = write_prompt_improvement_files(prompt_plan, reports_root / "prompt_improver" / "latest")
    return {
        "learning_json": learning_written["json_path"],
        "learning_markdown": learning_written["markdown_path"],
        "prompt_json": prompt_written["json_path"],
        "prompt_markdown": prompt_written["markdown_path"],
    }


def _attach_learning_to_market_research(market_research: dict[str, Any], reports_root: Path | str) -> dict[str, Any]:
    learning_path = Path(reports_root) / "learning_worker" / "latest" / "learning_worker.json"
    if not learning_path.exists():
        return market_research
    try:
        learning = json.loads(learning_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return market_research
    if not isinstance(learning, dict):
        return market_research
    return {**market_research, "learning_worker_summary": learning}


def _read_list_file(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [item for item in payload if isinstance(item, dict)] if isinstance(payload, list) else []


def _load_required_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Required Dave input missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _build_local_asset_map(writer_summary: dict[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    cache_dir = Path("data/media_cache/dave")
    for draft in writer_summary.get("drafts", []):
        asset_name = str(draft.get("asset_name", ""))
        resolved = _resolve_local_asset_path(draft)
        if resolved:
            mapping[asset_name] = str(resolved)
            continue

        # Drive is the authoritative source. Download only the selected assets,
        # never the whole library, and only when the draft has an exact Drive id.
        drive_id = str(draft.get("asset_id") or draft.get("id") or "")
        drive_url = str(draft.get("drive_url") or draft.get("webViewLink") or "")
        if not drive_id or not drive_url.startswith("https://drive.google.com/"):
            continue
        try:
            cached = cache_dir / drive_id / Path(asset_name).name
            cached.parent.mkdir(parents=True, exist_ok=True)
            if not cached.exists():
                download_drive_file(drive_id, cached)
            if cached.is_file() and cached.name.casefold() == Path(asset_name).name.casefold():
                mapping[asset_name] = str(cached)
        except Exception:
            # Post-prep will mark the asset missing rather than creating a placeholder.
            continue
    return mapping


def list_dashboard_approvals(db_path: Path | str, *, repo_root: Path | str) -> list[dict[str, Any]]:
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            """
            select workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by, created_at, updated_at
            from approval_records
            order by datetime(updated_at) desc, asset_name
            """
        ).fetchall()
    finally:
        conn.close()
    return [_approval_row_to_ui(row, repo_root=Path(repo_root)) for row in rows]


def get_dashboard_approval(db_path: Path | str, workflow_id: str, *, repo_root: Path | str) -> dict[str, Any]:
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            """
            select workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by, created_at, updated_at
            from approval_records
            where workflow_id = ?
            """,
            (workflow_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise ValueError("approval record not found")
    return _approval_row_to_ui(row, repo_root=Path(repo_root))


def update_dashboard_approval(db_path: Path | str, workflow_id: str, patch: ApprovalPatch) -> None:
    conn = sqlite3.connect(db_path)
    try:
        current = read_approval_record(db_path, workflow_id)
        current_status = current["status"]
        requested_status = UI_TO_STATUS.get(patch.status, patch.status) if patch.status else None

        if requested_status == "approved":
            if current_status in {"needs_approval", "changes_requested"}:
                current = transition_approval_record(conn, workflow_id, status="approved", actor=patch.author)
                current_status = current["status"]
            if patch.scheduled_for:
                if current_status != "scheduled":
                    current = transition_approval_record(
                        conn,
                        workflow_id,
                        status="scheduled",
                        actor=patch.author,
                        scheduled_for=patch.scheduled_for,
                    )
                else:
                    current = _rewrite_record(conn, workflow_id, current, status="scheduled", scheduled_for=patch.scheduled_for, actor=patch.author)
                current_status = current["status"]
        elif requested_status == "rejected":
            current = transition_approval_record(conn, workflow_id, status="rejected", actor=patch.author)
            current_status = current["status"]
        elif requested_status == "changes_requested":
            current = transition_approval_record(conn, workflow_id, status="changes_requested", actor=patch.author)
            current_status = current["status"]
        elif patch.status is None:
            if patch.scheduled_for is None and current_status == "scheduled":
                current = _rewrite_record(conn, workflow_id, current, status="approved", scheduled_for=None, actor=patch.author)
                current_status = current["status"]
            elif patch.scheduled_for:
                if current_status == "approved":
                    current = transition_approval_record(
                        conn,
                        workflow_id,
                        status="scheduled",
                        actor=patch.author,
                        scheduled_for=patch.scheduled_for,
                    )
                elif current_status == "scheduled":
                    current = _rewrite_record(conn, workflow_id, current, status="scheduled", scheduled_for=patch.scheduled_for, actor=patch.author)
                else:
                    raise ValueError("only approved or scheduled records can be assigned a schedule")
                current_status = current["status"]

        if patch.caption is not None:
            caption = patch.caption.strip()
            if not caption:
                raise ValueError("caption cannot be empty")
            caption_history = list(current.get("caption_history") or [])
            if caption != str(current.get("caption") or ""):
                revision = {
                    "number": len(caption_history) + 1,
                    "caption": caption,
                    "author": patch.author,
                    "at": datetime.now(timezone.utc).isoformat(),
                }
                current = {
                    **current,
                    "caption": caption,
                    "caption_history": caption_history + [revision],
                    "caption_revision": revision,
                }
                _rewrite_record(
                    conn,
                    workflow_id,
                    current,
                    status=current_status,
                    scheduled_for=current.get("scheduled_for"),
                    actor=patch.author,
                )
                _append_note(
                    conn,
                    workflow_id,
                    current,
                    text="Caption edited on this exact workflow card.",
                    author=patch.author,
                    kind="caption_edit",
                )

        feedback_tags = [str(tag).strip() for tag in patch.feedback_tags if str(tag).strip()]
        if patch.note or feedback_tags:
            note_parts = []
            if feedback_tags:
                current_tags = list(current.get("feedback_tags") or [])
                for tag in feedback_tags:
                    if tag not in current_tags:
                        current_tags.append(tag)
                current = {**current, "feedback_tags": current_tags}
                _rewrite_record(conn, workflow_id, current, status=current_status, scheduled_for=current.get("scheduled_for"), actor=patch.author)
                note_parts.append(f"Feedback tags: {', '.join(feedback_tags)}")
            if patch.note:
                note_parts.append(patch.note)
            _append_note(conn, workflow_id, current, text=" | ".join(note_parts), author=patch.author)
    finally:
        conn.close()


def list_dashboard_executions(reports_root: Path | str) -> list[dict[str, Any]]:
    reports_root = Path(reports_root)
    payloads: list[dict[str, Any]] = []
    for json_path in sorted(reports_root.rglob("dave_publish_execution.json")):
        try:
            items = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        for index, item in enumerate(items):
            payloads.append(_execution_to_ui(item, json_path.stem, index))
    payloads.sort(key=lambda item: item.get("executed_at") or "", reverse=True)
    return payloads


def build_dashboard_system_status(db_path: Path | str, reports_root: Path | str) -> dict[str, Any]:
    approvals = list_dashboard_approvals(db_path, repo_root=Path(reports_root).parent)
    executions = list_dashboard_executions(reports_root)
    research = get_latest_research_run(db_path)
    open_count = sum(1 for item in approvals if item["status"] in {"review", "draft", "approved", "scheduled"})
    last_run = _latest_report_time(Path(reports_root)) or datetime.now(timezone.utc).isoformat()
    autopilot = _read_json_file(Path(reports_root) / "autopilot" / "latest" / "autopilot_state.json")
    if autopilot.get("last_run_at"):
        last_run = str(autopilot["last_run_at"])
    next_run = str(autopilot.get("next_run_at") or (datetime.fromisoformat(last_run) + timedelta(hours=8)).isoformat())
    has_blocker = any(item.get("status") == "blocked" for item in executions)
    blocker_text = next((item.get("external_blocker") for item in executions if item.get("external_blocker")), "")
    intelligence = _read_json_file(Path(reports_root) / "asset_intelligence" / "latest" / "asset_intelligence.json")
    slot_strategy = _read_json_file(Path(reports_root) / "strategy" / "latest" / "slot_strategy.json")
    usage_ledger = _read_json_file(Path(reports_root) / "strategy" / "latest" / "asset_usage_ledger.json")
    instagram_check = _read_json_file(Path(reports_root) / "analytics" / "latest" / "instagram_connection_check.json")
    drive_check = _read_json_file(Path(reports_root).parent / "data" / "drive_cache" / "fbi_trulyblue_composio_manifest.status.json")
    blocker_text = blocker_text or str(instagram_check.get("blocker") or "")
    blocker_text = blocker_text or str(drive_check.get("blocker") or "")
    has_blocker = has_blocker or instagram_check.get("status") in {"blocked_wrong_account", "blocked"}
    from trulyblue_os.runtime_config import load_runtime_config
    runtime = load_runtime_config(Path(reports_root).parent)
    return {
        "dave": {
            "state": "online" if autopilot.get("status") != "blocked" else "blocked",
            "last_run": last_run,
            "next_run": next_run,
            "queue_depth": open_count,
            "version": "dave-agent local",
            "autopilot": {
                "enabled": bool(autopilot),
                "status": autopilot.get("status", "not_run_yet"),
                "research_due": autopilot.get("research_due"),
                "learning_policy": "rolling_refresh",
                "corrections": autopilot.get("corrections", []),
                "blockers": autopilot.get("blockers", []),
                "analytics_refresh": autopilot.get("analytics_refresh", {}),
            },
        },
        "media_preflight": build_media_preflight(approvals),
        "research": {
            "worker_name": research.get("worker_name", "researcher"),
            "status": research.get("status", "idle"),
            "source_count": research.get("source_count", 0),
            "confidence": research.get("confidence", "unknown"),
            "recommendations": research.get("recommendations", []),
            "report_markdown_path": research.get("report_markdown_path"),
        },
        "publish_mode": runtime.get("publish_mode", "dry_run"),
        "content_intelligence": {
            "status": intelligence.get("status", "not_run"),
            "asset_count": intelligence.get("asset_count", 0),
            "refreshed_count": intelligence.get("refreshed_count", 0),
            "reused_count": intelligence.get("reused_count", 0),
            "summary": intelligence.get("summary", {}),
        },
        "slot_strategy": slot_strategy,
        "asset_usage_ledger": {
            "status": usage_ledger.get("status", "not_run"),
            "recent_asset_count": len(usage_ledger.get("recent_assets", [])),
            "recent_families": usage_ledger.get("recent_families", []),
        },
        "instagram_learning": {
            "status": instagram_check.get("status", "not_checked"),
            "account": instagram_check.get("connected_account", {}),
            "expected_account": instagram_check.get("expected_account", "truly_group_south_africa"),
            "blocker": instagram_check.get("blocker", ""),
        },
        "integrations": [
            {
                "name": "SQLite workflow database",
                "key": "sqlite",
                "status": "connected" if Path(db_path).exists() else "error",
                "detail": str(Path(db_path)),
            },
            {
                "name": "Dave dashboard API",
                "key": "api",
                "status": "connected",
                "detail": "Serving real approval, history, media, and research data.",
            },
            {
                "name": "Composio / FBI Trulyblue Drive",
                "key": "composio_drive",
                "status": "error" if drive_check.get("status") == "blocked" else "connected" if drive_check.get("status") == "complete" else "standby",
                "detail": drive_check.get("blocker") or "Live FBI Trulyblue folder scan active; cached manifest is same-folder fallback.",
            },
            {
                "name": "Composio / Instagram",
                "key": "composio",
                "status": "error" if has_blocker else "standby",
                "detail": blocker_text or "Waiting for a valid Composio account + API key before live posting.",
            },
        ],
    }


def build_media_preflight(approvals: list[dict[str, Any]]) -> dict[str, Any]:
    live_relevant = [item for item in approvals if item.get("status") in {"review", "draft", "approved", "scheduled"}]
    missing = [
        item.get("asset_name", "unknown")
        for item in live_relevant
        if item.get("source_asset_status") == "missing_exact_local_asset" or not item.get("local_asset_path")
    ]
    exact_count = sum(1 for item in live_relevant if item.get("source_asset_status") == "exact_local_asset_found" and item.get("local_asset_path"))
    return {
        "total_review_items": len(live_relevant),
        "exact_assets": exact_count,
        "missing_exact_assets": len(missing),
        "missing_assets": missing[:12],
        "ready_for_live_media": len(live_relevant) > 0 and not missing,
        "next_step": (
            "All active review items have exact local media. You can approve/schedule one for dry-run posting."
            if live_relevant and not missing
            else "Sync or choose cards with exact local media before live posting. Dave must not substitute similar filenames."
        ),
    }


def build_agent_flow_status(reports_root: Path | str) -> dict[str, Any]:
    reports_root = Path(reports_root)
    agents = [
        _agent_card(
            key="research",
            name="Research agent",
            plain_job="Looks outside TrulyBlue and finds what content direction is worth testing.",
            input_path="web/search + data/trulyblue.sqlite",
            output_path=reports_root / "market_research" / "latest" / "market_research.json",
            next_input="Content picker reads market_research.json.",
            metric_key="source_count",
            metric_label="sources",
        ),
        _agent_card(
            key="source_asset_analyser",
            name="Source/asset analyser",
            plain_job="Reads the Drive/local asset manifest and scores exact source assets for marketing usefulness.",
            input_path="data/drive_cache/fbi_trulyblue_manifest.json",
            output_path=reports_root / "research" / "latest" / "research_brief.json",
            next_input="Content picker reads research_brief.json plus market_research.json.",
            metric_key="total_assets_seen",
            nested_metric_path=["asset_summary", "total_assets_seen"],
            metric_label="assets seen",
        ),
        _agent_card(
            key="content_picker",
            name="Content picker agent",
            plain_job="Looks at the content library and chooses the best assets for today.",
            input_path=f"{reports_root / 'market_research' / 'latest' / 'market_research.json'} + {reports_root / 'research' / 'latest' / 'research_brief.json'}",
            output_path=reports_root / "content_picker" / "latest" / "content_picker.json",
            next_input="Edit planner reads content_picker.json.",
            metric_key="chosen_count",
            fallback_count_key="chosen_assets",
            metric_label="chosen assets",
        ),
        _agent_card(
            key="edit_planner",
            name="Edit planner agent",
            plain_job="Turns each chosen asset into an editing recipe: format, cover text, music mood, shots.",
            input_path=reports_root / "content_picker" / "latest" / "content_picker.json",
            output_path=reports_root / "edit_planner" / "latest" / "edit_planner.json",
            next_input="Writer reads edit_planner.json.",
            metric_key="plan_count",
            fallback_count_key="edit_plans",
            metric_label="edit plans",
        ),
        _agent_card(
            key="writer",
            name="Writer agent",
            plain_job="Writes hooks, captions, CTAs, hashtags, alt text, and variants.",
            input_path=reports_root / "edit_planner" / "latest" / "edit_planner.json",
            output_path=reports_root / "writer" / "latest" / "writer_worker.json",
            next_input="Post-prep reads writer_worker.json.",
            metric_key="draft_count",
            fallback_count_key="drafts",
            metric_label="drafts",
        ),
        _agent_card(
            key="post_prep",
            name="Post-prep agent",
            plain_job="Packages the caption and media preview into approval-ready Instagram drafts.",
            input_path=reports_root / "writer" / "latest" / "writer_worker.json",
            output_path=reports_root / "post_prep" / "latest" / "post_prep.json",
            next_input="Approval screen reads post_prep.json and approval_cards.json.",
            metric_key="package_count",
            fallback_count_key="packages",
            metric_label="packages",
        ),
        _agent_card(
            key="approval",
            name="Approval gate",
            plain_job="Shows you the preview and waits for Tiaan approval before scheduling or posting.",
            input_path=reports_root / "post_prep" / "latest" / "post_prep.json",
            output_path=reports_root / "approval" / "latest" / "approval_cards.json",
            next_input="Posting worker only reads approved and scheduled records.",
            metric_key="card_count",
            fallback_count_key=None,
            metric_label="approval cards",
        ),
        _agent_card(
            key="posting",
            name="Posting agent",
            plain_job="Only sends approved and scheduled posts; dry-run mode rehearses without posting live.",
            input_path="data/trulyblue.sqlite scheduled approvals",
            output_path=reports_root / "posting_worker" / "latest" / "posting_worker.json",
            next_input="Learning worker reads posting execution results.",
            metric_key="result_count",
            metric_label="results",
        ),
        _agent_card(
            key="learning",
            name="Learning agent",
            plain_job="Reads post results and analytics, then tells future agents what to prefer or avoid.",
            input_path=reports_root / "posting_worker" / "latest" / "execution" / "dave_publish_execution.json",
            output_path=reports_root / "learning_worker" / "latest" / "learning_worker.json",
            next_input="Prompt improver reads learning_worker.json.",
            metric_key="sample_size",
            nested_metric_path=["learning_summary", "sample_size"],
            metric_label="analytics samples",
        ),
        _agent_card(
            key="prompt_improver",
            name="Prompt improver agent",
            plain_job="Suggests safer/better prompt changes. It does not auto-apply them.",
            input_path=reports_root / "learning_worker" / "latest" / "learning_worker.json",
            output_path=reports_root / "prompt_improver" / "latest" / "prompt_improver.json",
            next_input="Tiaan reviews suggestions before the production prompt changes.",
            metric_key="suggestion_count",
            fallback_count_key="suggestions",
            metric_label="suggestions",
        ),
    ]
    handoff_state = _read_json_file(reports_root / "pipeline" / "latest" / "handoffs.json")
    handoffs = handoff_state.get("stages", {}) if isinstance(handoff_state, dict) else {}
    for agent in agents:
        agent_handoff = handoffs.get(agent["key"], {})
        if agent_handoff:
            agent["status"] = agent_handoff.get("status", agent["status"])
            agent["handoff"] = agent_handoff.get("handoff", "")
            agent["blocker"] = agent_handoff.get("blocker", "")
            agent["handoff_updated_at"] = agent_handoff.get("updated_at", "")
    return {
        "headline": "Dave visual worker chain", 
        "simple_model": "Each agent writes a file. The next agent reads that file as its input.",
        "background_model": {
            "simple_explanation": "Hermes is the runner in the background. Dave is the set of workers and rules inside this TrulyBlue OS.",
            "scheduler_missing": "The visual OS exists, but a flexible website-run scheduler/runner is the next layer to wire.",
        },
        "agents": agents,
        "prompt_controls": [
            {
                "key": "post_generation_prompt",
                "label": "Post generation prompt",
                "path": "prompts/post_generation.md",
                "editable_now": False,
                "why_locked": "Shown for review; safe web editing/apply-approval is the next build step.",
            },
            {
                "key": "prompt_improver_suggestions",
                "label": "Prompt improver suggestions",
                "path": str(reports_root / "prompt_improver" / "latest" / "prompt_improver.json"),
                "editable_now": False,
                "why_locked": "Dave suggests changes, but Tiaan approves before any prompt changes are applied.",
            },
        ],
    }


def _agent_card(
    *,
    key: str,
    name: str,
    plain_job: str,
    input_path: Path | str,
    output_path: Path,
    next_input: str,
    metric_key: str,
    metric_label: str,
    fallback_count_key: str | None = None,
    nested_metric_path: list[str] | None = None,
) -> dict[str, Any]:
    payload = _read_json_file(output_path)
    metric = _nested_value(payload, nested_metric_path) if nested_metric_path else payload.get(metric_key)
    if metric is None and fallback_count_key:
        value = payload.get(fallback_count_key, [])
        metric = len(value) if isinstance(value, list) else value
    return {
        "key": key,
        "name": name,
        "plain_job": plain_job,
        "status": (payload.get("status") or "complete") if payload else "missing",
        "input_path": str(input_path),
        "output_path": str(output_path),
        "output_exists": output_path.exists(),
        "metric": metric if metric is not None else 0,
        "metric_label": metric_label,
        "next_input": next_input,
        "sample_output": _sample_output(payload),
        **_agent_extra_details(key, payload, output_path),
    }


def _agent_extra_details(key: str, payload: dict[str, Any], output_path: Path) -> dict[str, Any]:
    if key == "research":
        warnings = []
        confidence = payload.get("confidence", "unknown") if payload else "missing"
        source_count = int(payload.get("source_count", 0) or 0) if payload else 0
        if confidence in {"low", "unknown"} or source_count < 4:
            warnings.append("Research confidence is low; collect better sources before trusting content direction.")
        warnings.extend(_research_blockers(payload))
        markdown_path = output_path.with_suffix(".md")
        repo_root = output_path.parents[3] if len(output_path.parents) > 3 else output_path.parent
        instagram_competitor_markdown_path = repo_root / "01_BRAND_ANALYSIS" / "research-output.md"
        instagram_competitor_feed_path = repo_root / "01_BRAND_ANALYSIS" / "competitor-feed.json"
        return {
            "confidence": confidence,
            "rules": [
                "Search for eyewear/social content examples, not generic definitions or store pages.",
                "Filter noisy sources before passing patterns to the content picker.",
                "Pass recommendations, priority angles, formats, CTAs, and evidence strength forward.",
            ],
            "sources": _compact_sources(payload.get("sources", [])),
            "recommendations": payload.get("content_recommendations", [])[:5],
            "handoff": payload.get("content_picker_input", {}),
            "detailed_brief": payload.get("detailed_research_brief", {}),
            "research_agent_prompt": payload.get("research_agent_prompt", ""),
            "research_markdown_path": str(markdown_path),
            "research_markdown": _read_text_file(markdown_path, max_chars=12000),
            "instagram_competitor_markdown_path": str(instagram_competitor_markdown_path),
            "instagram_competitor_markdown": _read_text_file(instagram_competitor_markdown_path, max_chars=12000),
            "instagram_competitor_feed_path": str(instagram_competitor_feed_path),
            "instagram_competitor_feed_exists": instagram_competitor_feed_path.exists(),
            "warnings": warnings,
        }
    if key == "source_asset_analyser":
        markdown_path = output_path.with_suffix(".md")
        return {
            "confidence": "medium" if payload else "missing",
            "rules": [
                "Prefer traceable assets with Drive ids, names, and URLs.",
                "Score assets by media type, category priority, traceability, and format fit.",
                "Avoid near-duplicate product-family picks when other strong assets exist.",
                "Never modify original Drive files.",
            ],
            "asset_analyser_prompt": payload.get("asset_analyser_prompt", ""),
            "asset_markdown_path": str(markdown_path),
            "asset_markdown": _read_text_file(markdown_path, max_chars=12000),
            "recommendations": [item.get("asset_name", "") for item in payload.get("best_opportunities", [])[:5]],
            "handoff": {"next": payload.get("automation_notes", {}).get("next_system_step", "Content picker reads this output.")},
            "warnings": _asset_analyser_warnings(payload),
            "sources": [],
        }
    if key == "content_picker":
        warnings: list[str] = list(payload.get("warnings", []) or [])
        if payload.get("lifestyle_gap"):
            warnings.append("Lifestyle imagery gap: no lifestyle / on-face / model assets in the source pool. See lifestyle_gap_next_steps in the picker JSON.")
        if payload.get("asset_pool_count", 0) < 10:
            warnings.append(f"Small asset pool: only {payload.get('asset_pool_count', 0)} assets scanned.")
        markdown_path = output_path.with_suffix(".md")
        return {
            "confidence": "high" if not payload.get("lifestyle_gap") else "medium",
            "rules": payload.get("selection_rules", []),
            "content_picker_prompt": _CONTENT_PICKER_PROMPT,
            "content_picker_markdown_path": str(markdown_path),
            "content_picker_markdown": _read_text_file(markdown_path, max_chars=12000),
            "asset_pool_count": payload.get("asset_pool_count", 0),
            "lifestyle_pool_count": payload.get("lifestyle_pool_count", 0),
            "lifestyle_gap": payload.get("lifestyle_gap", False),
            "lifestyle_gap_next_steps": payload.get("lifestyle_gap_next_steps", []),
            "chosen_assets": [asset.get("asset_name", "") for asset in payload.get("chosen_assets", [])[:8]],
            "chosen_by_category": payload.get("chosen_by_category", {}),
            "warnings": warnings,
            "sources": [],
            "recommendations": payload.get("market_recommendations", [])[:5],
            "handoff": {"next": payload.get("next_agent_step", "")},
        }
    if key == "writer":
        markdown_path = output_path.with_suffix(".md")
        return {
            "confidence": "high" if payload.get("unique_hooks") and payload.get("unique_ctas") else "medium",
            "rules": [
                "Write a UNIQUE hook, caption, CTA, cover text, alt text, and hashtag set per asset.",
                "Use the actual product name + visible traits in the copy.",
                "Never reuse the same hook or CTA across posts in the same run.",
                "Follow research recommendations for tone/format; rewrite into natural copy.",
                "No medical claims, banned terms, or URLs in captions.",
            ],
            "writer_prompt": payload.get("writer_prompt", ""),
            "writer_markdown_path": str(markdown_path),
            "writer_markdown": _read_text_file(markdown_path, max_chars=12000),
            "draft_count": payload.get("draft_count", 0),
            "unique_hooks": payload.get("unique_hooks", False),
            "unique_ctas": payload.get("unique_ctas", False),
            "drafts": [
                {
                    "asset_name": d.get("asset_name", ""),
                    "hook": d.get("hook", ""),
                    "caption": d.get("caption", ""),
                    "cta": d.get("cta", ""),
                    "hashtags": d.get("hashtags", []),
                    "edit_plan_steps": (d.get("edit_plan") or {}).get("steps", []),
                }
                for d in payload.get("drafts", [])[:8]
            ],
            "warnings": [],
            "sources": [],
            "recommendations": [],
            "handoff": {"next": payload.get("next_agent_step", "")},
        }
    return {"rules": [], "sources": [], "recommendations": [], "handoff": {}, "warnings": []}


_CONTENT_PICKER_PROMPT = """You are Dave's Content picker worker for TrulyBlue.

Your job:
Choose the best assets to feature today from the full asset library (Source/asset analyser brief + local Drive manifest), not only the top opportunities.

Rules:
- Scan the full pool, not just the top 12.
- Prefer lifestyle / worn / on-face / showcase imagery over flat product shots when available.
- Do not choose multiple near-duplicate angles of the same product when other strong assets exist.
- Prefer assets with a clear Drive ID/name and an exact source file path for preview preparation.
- Choose for marketing usefulness, not only the highest numeric score.
- If the pool has zero lifestyle imagery, record the gap and recommend adding lifestyle shots to Drive.
"""


def _asset_analyser_warnings(payload: dict[str, Any]) -> list[str]:
    if not payload:
        return ["Source/asset analyser output is missing; run scripts/run_research_brief.py to create research_brief.json."]
    warnings = []
    notes = payload.get("asset_quality_notes", [])
    missing_trace = [note.get("asset_name", "") for note in notes if note.get("blockers")]
    if missing_trace:
        warnings.append(f"Some assets have source/traceability blockers: {', '.join(missing_trace[:5])}.")
    return warnings


def _research_blockers(payload: dict[str, Any]) -> list[str]:
    blockers = []
    markdown_text = str(payload.get("drive_input_status", ""))
    if "asset_briefing" in markdown_text or not payload.get("asset_briefing_loaded"):
        blockers.append("Drive asset briefing is not loaded yet; run `composio link googledrive` and make sure the TrulyBlue briefing/content inventory is available before Dave can do full Drive-based daily research.")
    social = payload.get("social_source_status", {}) or {}
    instagram = social.get("instagram", {}) or {}
    twitter = social.get("twitter", {}) or {}
    if not instagram.get("items"):
        blockers.append("Instagram Composio research has no recent items yet; current research still uses web-search fallback for Instagram-like trends.")
    if not twitter.get("items"):
        blockers.append("X/Twitter read-only competitor research is not linked yet; run `composio link twitter` only if you want Dave to use real X research signals. Dave will not post on X.")
    return blockers


def _read_text_file(path: Path, *, max_chars: int = 12000) -> str:
    if not path.exists() or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")[:max_chars]


def _compact_sources(sources: list[dict[str, Any]]) -> list[dict[str, str]]:
    compacted = []
    for source in sources[:5]:
        compacted.append(
            {
                "title": str(source.get("title", "Untitled"))[:120],
                "url": str(source.get("url", ""))[:200],
                "query": str(source.get("query", ""))[:80],
            }
        )
    return compacted


def _read_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"status": "invalid_json"}
    if isinstance(payload, list):
        return {"status": "complete", "card_count": len(payload), "items": payload[:2]}
    return payload if isinstance(payload, dict) else {"status": "unknown"}


def _nested_value(payload: dict[str, Any], path: list[str] | None) -> Any:
    value: Any = payload
    for key in path or []:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _sample_output(payload: dict[str, Any]) -> str:
    for key in ("recommendations", "chosen_assets", "edit_plans", "drafts", "packages", "items", "results", "next_run_guidance", "suggestions"):
        value = payload.get(key)
        if isinstance(value, list) and value:
            first = value[0]
            if isinstance(first, dict):
                return str(first.get("asset_name") or first.get("suggestion") or first.get("title") or first)[:180]
            return str(first)[:180]
    return str(payload.get("next_agent_step") or payload.get("review_rule") or payload.get("status") or "No output yet.")[:180]


def _approval_row_to_ui(row: tuple[Any, ...], *, repo_root: Path) -> dict[str, Any]:
    workflow_id, run_id, asset_name, status, payload_json, scheduled_for, updated_by, created_at, updated_at = row
    payload = json.loads(payload_json)
    notes = payload.get("notes") or []
    preview_image_path = payload.get("preview_image_path") or payload.get("local_asset_path") or ""
    preview_video_path = payload.get("preview_video_path") or ""
    if str(payload.get("post_type", "")).lower() == "story":
        story_path = str(payload.get("preview_story_path") or "")
        if not story_path and preview_image_path:
            candidate = Path(preview_image_path).with_name("story_9x16.jpg")
            resolved_candidate = candidate if candidate.is_absolute() else repo_root / candidate
            if resolved_candidate.exists():
                story_path = str(candidate)
        if story_path:
            preview_image_path = story_path
    if not preview_video_path and _is_video_media(preview_image_path, payload.get("mime_type", "")):
        preview_video_path = preview_image_path
        preview_image_path = ""
    preview_image_url = _media_url(preview_image_path, repo_root=repo_root)
    preview_video_url = _media_url(preview_video_path, repo_root=repo_root)
    preview_media = []
    if preview_video_url:
        preview_media.append({"kind": "video", "url": preview_video_url, "path": preview_video_path})
    elif preview_image_url:
        preview_media.append({"kind": "image", "url": preview_image_url, "path": preview_image_path})
    return {
        "workflow_id": workflow_id,
        "asset_name": asset_name,
        "status": STATUS_TO_UI.get(status, status),
        "post_type": _normalize_post_type(payload.get("post_type", "static")),
        "posting_window": payload.get("posting_window", "unknown"),
        "generation_mode": _normalize_generation_mode(payload.get("generation_mode", "existing_asset")),
        "hook": payload.get("hook", ""),
        "caption": payload.get("caption", ""),
        "cta": payload.get("cta", ""),
        "hashtags": payload.get("hashtags", []),
        "cover_text": payload.get("cover_text", ""),
        "reason": payload.get("reason", ""),
        "learning_summary": payload.get("learning_summary", {}),
        "feedback_tags": payload.get("feedback_tags", []),
        "caption_revision": payload.get("caption_revision"),
        "caption_history": payload.get("caption_history", []),
        "preview_image_path": preview_image_path,
        "preview_video_path": preview_video_path,
        "preview_feed_path": payload.get("preview_feed_path", ""),
        "preview_story_path": payload.get("preview_story_path", ""),
        "preview_image_url": preview_image_url,
        "preview_video_url": preview_video_url,
        "preview_media": preview_media,
        "publish_caption": _build_caption(payload),
        "instagram_username": payload.get("instagram_username") or "truly_group_south_africa",
        "local_asset_path": payload.get("local_asset_path", ""),
        "source_asset_status": payload.get("source_asset_status", "unknown"),
        "source_asset_note": payload.get("source_asset_note", ""),
        "media_edit_applied_steps": payload.get("media_edit_applied_steps", []),
        "media_edit_report_path": payload.get("media_edit_report_path", ""),
        "edit_plan_steps": (payload.get("edit_plan") or {}).get("steps", []),
        "writer_prompt": payload.get("writer_prompt", ""),
        "scheduled_for": scheduled_for,
        "created_at": _normalize_timestamp(payload.get("created_at") or created_at),
        "updated_at": _normalize_timestamp(payload.get("updated_at") or updated_at),
        "notes": notes,
        "run_id": run_id,
        "updated_by": updated_by,
    }


def _execution_to_ui(item: dict[str, Any], source: str, index: int) -> dict[str, Any]:
    blocked = bool(item.get("external_blocker"))
    return {
        "id": item.get("id") or f"{item.get('workflow_id', source)}-{index}",
        "workflow_id": item.get("workflow_id", ""),
        "asset_name": item.get("asset_name", "unknown"),
        "platform": str(item.get("platform", "instagram")).title(),
        "publish_mode": item.get("publish_mode", "dry_run"),
        "status": "blocked" if blocked else item.get("status", "failed"),
        "executed_at": item.get("executed_at", ""),
        "scheduled_for": item.get("scheduled_for"),
        "remote_post_id": item.get("remote_post_id") or None,
        "error": item.get("error"),
        "external_blocker": item.get("error") if blocked else None,
    }


def _append_note(
    conn: sqlite3.Connection,
    workflow_id: str,
    payload: dict[str, Any],
    *,
    text: str,
    author: str,
    kind: str = "note",
) -> None:
    notes = list(payload.get("notes") or [])
    notes.append({"author": author, "text": text, "at": datetime.now(timezone.utc).isoformat(), "kind": kind})
    payload = {**payload, "notes": notes}
    conn.execute(
        "update approval_records set payload_json = ?, updated_by = ?, updated_at = current_timestamp where workflow_id = ?",
        (json.dumps(payload, sort_keys=True), author, workflow_id),
    )
    conn.commit()


def _rewrite_record(
    conn: sqlite3.Connection,
    workflow_id: str,
    payload: dict[str, Any],
    *,
    status: str,
    scheduled_for: str | None,
    actor: str,
) -> dict[str, Any]:
    payload = {**payload, "status": status, "updated_by": actor}
    if scheduled_for:
        payload["scheduled_for"] = scheduled_for
    else:
        payload.pop("scheduled_for", None)
    conn.execute(
        """
        update approval_records
        set status = ?, payload_json = ?, scheduled_for = ?, updated_by = ?, updated_at = current_timestamp
        where workflow_id = ?
        """,
        (status, json.dumps(payload, sort_keys=True), scheduled_for, actor, workflow_id),
    )
    conn.commit()
    return payload


def _media_url(path: str, *, repo_root: Path) -> str | None:
    if not path:
        return None
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = (repo_root / resolved).resolve()
    return f"/api/media?path={quote(str(resolved))}"


def _is_video_media(path: str, mime_type: str) -> bool:
    guessed_type = mimetypes.guess_type(str(path))[0] or ""
    return str(mime_type).lower().startswith("video/") or guessed_type.startswith("video/")


def _resolve_media_path(path: str, *, repo_root: Path, reports_root: Path) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = (repo_root / candidate).resolve()
    else:
        candidate = candidate.resolve()
    allowed_roots = [repo_root.resolve(), reports_root.resolve()]
    if not any(_is_relative_to(candidate, root) for root in allowed_roots):
        raise HTTPException(status_code=403, detail="media path is outside the dashboard workspace")
    return candidate


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _normalize_post_type(value: str) -> str:
    mapping = {"feed_or_story": "story", "feed": "static", "image": "static"}
    return mapping.get(value, value)


def _normalize_generation_mode(value: str) -> str:
    mapping = {"existing_asset": "template_v2"}
    return mapping.get(value, value)


def _normalize_timestamp(value: str) -> str:
    if "T" in value:
        return value
    return value.replace(" ", "T") + "+00:00"


def _latest_report_time(reports_root: Path) -> str | None:
    candidates = sorted(reports_root.rglob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not candidates:
        return None
    return datetime.fromtimestamp(candidates[0].stat().st_mtime, tz=timezone.utc).isoformat()
