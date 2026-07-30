import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from trulyblue_os.approval import sync_approval_cards, transition_approval_record
from trulyblue_os.db import init_db
from trulyblue_os.dashboard_api import create_dashboard_app, _write_learning_and_prompt_reports, _attach_learning_to_market_research, _approval_row_to_ui


def _build_app(tmp_path: Path):
    db_path = tmp_path / "trulyblue.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    preview_dir = tmp_path / "reports" / "preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    image_path = preview_dir / "card-1.jpg"
    video_path = preview_dir / "card-1.mp4"
    image_path.write_bytes(b"fake-image-bytes")
    video_path.write_bytes(b"fake-video-bytes")
    cards = sync_approval_cards(
        conn,
        [
            {
                "asset_name": "Sahara.jpg",
                "post_type": "reel",
                "posting_window": "18:00",
                "generation_mode": "existing_asset",
                "hook": "Bright day out? Let your frames do more.",
                "caption": "Preview card.",
                "cta": "Choose your pair.",
                "hashtags": ["#TrulyBlue"],
                "cover_text": "SUN READY",
                "reason": "Picked for dashboard test.",
                "status": "needs_approval",
                "preview_image_path": str(image_path),
                "preview_video_path": str(video_path),
                "local_asset_path": str(image_path),
                "source_asset_status": "exact_local_asset_found",
                "source_asset_note": "Exact source image was used.",
                "learning_summary": {"picker_reasons": ["owner approved angle outdoor_glare"], "writer_learning_applied": False},
            }
        ],
        run_id="run-001",
    )
    conn.close()
    app = create_dashboard_app(db_path=db_path, reports_root=tmp_path / "reports", repo_root=tmp_path)
    return TestClient(app), db_path, cards[0]["workflow_id"], image_path, video_path


def test_dashboard_api_lists_approvals_with_browser_preview_urls(tmp_path):
    client, _, workflow_id, image_path, _ = _build_app(tmp_path)

    response = client.get("/api/approvals")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    item = payload[0]
    assert item["workflow_id"] == workflow_id
    assert item["status"] == "review"
    assert item["preview_image_url"].startswith("/api/media?path=")
    assert item["preview_video_url"].startswith("/api/media?path=")
    assert item["preview_image_path"] == str(image_path)
    assert item["local_asset_path"] == str(image_path)
    assert item["source_asset_status"] == "exact_local_asset_found"
    assert item["source_asset_note"] == "Exact source image was used."
    assert item["learning_summary"]["picker_reasons"] == ["owner approved angle outdoor_glare"]
    assert item["notes"] == []

    media = client.get(item["preview_image_url"])
    assert media.status_code == 200
    assert media.content == image_path.read_bytes()


def test_dashboard_api_allows_local_report_to_persist_approval(tmp_path):
    client, db_path, workflow_id, _, _ = _build_app(tmp_path)

    response = client.options(
        f"/api/approvals/{workflow_id}",
        headers={
            "Origin": "null",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"

    saved = client.patch(
        f"/api/approvals/{workflow_id}",
        json={
            "status": "approved",
            "scheduled_for": "2026-07-23T18:00:00+00:00",
            "author": "Tiaan",
        },
    )

    assert saved.status_code == 200
    assert saved.json()["status"] == "scheduled"
    conn = sqlite3.connect(db_path)
    row = conn.execute(
        "select status, scheduled_for from approval_records where workflow_id = ?",
        (workflow_id,),
    ).fetchone()
    conn.close()
    assert row == ("scheduled", "2026-07-23T18:00:00+00:00")


def test_dashboard_approval_treats_packaged_mp4_preview_as_video(tmp_path):
    video_path = tmp_path / "reports" / "post_prep" / "reel_9x16.mp4"
    video_path.parent.mkdir(parents=True)
    video_path.write_bytes(b"fake-video-bytes")
    row = (
        "wf-video",
        "run-video",
        "Snip 3.mp4",
        "needs_approval",
        json.dumps(
            {
                "post_type": "reel",
                "mime_type": "video/mp4",
                "preview_image_path": str(video_path),
                "hook": "The exact hook",
                "caption": "The exact caption",
                "cta": "The exact CTA",
                "hashtags": ["#TrulyBlue", "#ScreenComfort"],
            }
        ),
        None,
        "Dave",
        "2026-07-19 06:00:00",
        "2026-07-19 06:00:00",
    )

    item = _approval_row_to_ui(row, repo_root=tmp_path)

    assert item["preview_image_url"] is None
    assert item["preview_video_url"].startswith("/api/media?path=")
    assert item["preview_media"] == [
        {"kind": "video", "url": item["preview_video_url"], "path": str(video_path)}
    ]
    assert item["publish_caption"] == (
        "The exact hook\n\nThe exact caption\n\nThe exact CTA\n\n#TrulyBlue #ScreenComfort"
    )


def test_dashboard_story_preview_prefers_exact_story_crop(tmp_path):
    feed_path = tmp_path / "reports" / "post_prep" / "feed_4x5.jpg"
    story_path = tmp_path / "reports" / "post_prep" / "story_9x16.jpg"
    feed_path.parent.mkdir(parents=True)
    feed_path.write_bytes(b"feed")
    story_path.write_bytes(b"story")
    row = (
        "wf-story",
        "run-story",
        "Story.jpg",
        "needs_approval",
        json.dumps(
            {
                "post_type": "story",
                "mime_type": "image/jpeg",
                "preview_image_path": str(feed_path),
            }
        ),
        None,
        "Dave",
        "2026-07-19 06:00:00",
        "2026-07-19 06:00:00",
    )

    item = _approval_row_to_ui(row, repo_root=tmp_path)

    assert item["preview_image_path"] == str(story_path)
    assert item["preview_media"][0]["path"] == str(story_path)


def test_dashboard_api_persists_structured_feedback_tags_for_learning(tmp_path):
    client, _, workflow_id, _, _ = _build_app(tmp_path)

    response = client.patch(
        f"/api/approvals/{workflow_id}",
        json={
            "status": "draft",
            "feedback_tags": ["caption_too_generic", "needs_problem_solution"],
            "note": "Start with the customer problem.",
            "author": "Tiaan",
        },
    )

    assert response.status_code == 200
    item = response.json()
    assert item["feedback_tags"][-2:] == ["caption_too_generic", "needs_problem_solution"]
    assert "caption_too_generic" in item["notes"][-1]["text"]
    assert "Start with the customer problem" in item["notes"][-1]["text"]


def test_dashboard_api_persists_caption_revision_on_exact_workflow_card(tmp_path):
    client, db_path, workflow_id, _, _ = _build_app(tmp_path)

    response = client.patch(
        f"/api/approvals/{workflow_id}",
        json={
            "caption": "The owner-edited caption for this exact card.",
            "author": "Tiaan",
        },
    )

    assert response.status_code == 200
    item = response.json()
    assert item["caption"] == "The owner-edited caption for this exact card."
    assert item["caption_revision"]["number"] == 1
    assert item["caption_revision"]["author"] == "Tiaan"
    assert item["notes"][-1]["kind"] == "caption_edit"

    conn = sqlite3.connect(db_path)
    row = conn.execute("select payload_json from approval_records where workflow_id = ?", (workflow_id,)).fetchone()
    conn.close()
    payload = json.loads(row[0])
    assert payload["caption"] == "The owner-edited caption for this exact card."
    assert payload["caption_history"][-1]["caption"] == "The owner-edited caption for this exact card."


def test_dashboard_api_patch_schedule_and_unschedule_round_trips_status(tmp_path):
    client, db_path, workflow_id, _, _ = _build_app(tmp_path)

    scheduled = client.patch(
        f"/api/approvals/{workflow_id}",
        json={"status": "approved", "scheduled_for": "2026-07-03T18:00:00+02:00", "note": "Looks good"},
    )
    unscheduled = client.patch(
        f"/api/approvals/{workflow_id}",
        json={"scheduled_for": None},
    )

    assert scheduled.status_code == 200
    assert scheduled.json()["status"] == "scheduled"
    assert scheduled.json()["scheduled_for"] == "2026-07-03T18:00:00+02:00"
    assert scheduled.json()["notes"][-1]["text"] == "Looks good"

    assert unscheduled.status_code == 200
    assert unscheduled.json()["status"] == "approved"
    assert unscheduled.json()["scheduled_for"] is None

    conn = sqlite3.connect(db_path)
    saved = conn.execute("select status, scheduled_for from approval_records where workflow_id = ?", (workflow_id,)).fetchone()
    conn.close()
    assert saved == ("approved", None)


def test_dashboard_api_reads_execution_and_system_status(tmp_path):
    client, db_path, workflow_id, _, _ = _build_app(tmp_path)
    conn = sqlite3.connect(db_path)
    transition_approval_record(conn, workflow_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    conn.close()

    exec_dir = tmp_path / "reports" / "dave" / "publish_exec" / "latest"
    exec_dir.mkdir(parents=True, exist_ok=True)
    (exec_dir / "dave_publish_execution.json").write_text(
        json.dumps(
            [
                {
                    "asset_name": "Sahara.jpg",
                    "workflow_id": workflow_id,
                    "platform": "instagram",
                    "publish_mode": "live",
                    "publish_provider": "composio",
                    "scheduled_for": "2026-07-03T18:00:00+02:00",
                    "executed_at": "2026-07-03T18:01:00+02:00",
                    "caption": "Preview card.",
                    "status": "failed",
                    "error": "Composio live publish blocked: Invalid API key.",
                    "external_blocker": True,
                    "remote_post_id": "",
                }
            ]
        ),
        encoding="utf-8",
    )

    executions = client.get("/api/executions")
    system = client.get("/api/system")

    assert executions.status_code == 200
    assert executions.json()[0]["status"] == "blocked"
    assert executions.json()[0]["external_blocker"] == "Composio live publish blocked: Invalid API key."

    assert system.status_code == 200
    payload = system.json()
    assert payload["publish_mode"] == "dry_run"
    assert payload["dave"]["queue_depth"] == 1
    assert any(item["key"] == "api" for item in payload["integrations"])


def test_dashboard_system_status_includes_media_preflight_counts(tmp_path):
    db_path = tmp_path / "trulyblue.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    exact_path = tmp_path / "reports" / "preview" / "exact.jpg"
    exact_path.parent.mkdir(parents=True, exist_ok=True)
    exact_path.write_bytes(b"image")
    sync_approval_cards(
        conn,
        [
            {
                "asset_name": "Exact.jpg",
                "status": "needs_approval",
                "preview_image_path": str(exact_path),
                "local_asset_path": str(exact_path),
                "source_asset_status": "exact_local_asset_found",
            },
            {
                "asset_name": "Missing.jpg",
                "status": "needs_approval",
                "preview_image_path": "",
                "local_asset_path": "",
                "source_asset_status": "missing_exact_local_asset",
            },
        ],
        run_id="run-media",
    )
    conn.close()
    client = TestClient(create_dashboard_app(db_path=db_path, reports_root=tmp_path / "reports", repo_root=tmp_path))

    payload = client.get("/api/system").json()

    assert payload["media_preflight"]["total_review_items"] == 2
    assert payload["media_preflight"]["exact_assets"] == 1
    assert payload["media_preflight"]["missing_exact_assets"] == 1
    assert payload["media_preflight"]["ready_for_live_media"] is False
    assert "Missing.jpg" in payload["media_preflight"]["missing_assets"]


def test_run_cycle_attaches_previous_learning_before_picker_and_writer(tmp_path):
    reports_root = tmp_path / "reports"
    learning_dir = reports_root / "learning_worker" / "latest"
    learning_dir.mkdir(parents=True)
    (learning_dir / "learning_worker.json").write_text(
        json.dumps({"owner_feedback_summary": {"approved_angles": ["eyewear_care"]}, "next_run_guidance": ["Fix generic captions."]}),
        encoding="utf-8",
    )

    market = _attach_learning_to_market_research({"content_picker_input": {}}, reports_root)

    assert market["learning_worker_summary"]["owner_feedback_summary"]["approved_angles"] == ["eyewear_care"]
    assert market["learning_worker_summary"]["next_run_guidance"] == ["Fix generic captions."]


def test_learning_refresh_automatically_reads_new_analytics_and_publish_results(tmp_path):
    reports_root = tmp_path / "reports"
    analytics_dir = reports_root / "analytics" / "latest"
    analytics_dir.mkdir(parents=True)
    (analytics_dir / "analytics.json").write_text(json.dumps([
        {"asset_name": "New.jpg", "posted_at": "2026-07-10T18:00:00+00:00", "engagement_rate": 0.12, "saves": 4, "post_type": "reel", "content_angle": "new_direction", "hook_family": "problem_solution"}
    ]), encoding="utf-8")
    execution_dir = reports_root / "posting_worker" / "latest" / "execution"
    execution_dir.mkdir(parents=True)
    (execution_dir / "dave_publish_execution.json").write_text(json.dumps([
        {"asset_name": "Broken.jpg", "status": "failed", "error": "media rejected"}
    ]), encoding="utf-8")

    written = _write_learning_and_prompt_reports(reports_root, [])
    learning = json.loads(Path(written["learning_json"]).read_text(encoding="utf-8"))

    assert learning["learning_summary"]["best_angle"] == "new_direction"
    assert learning["execution_summary"]["failed_count"] == 1
    assert any("media rejected" in item for item in learning["failure_lessons"])


def test_run_cycle_learning_reports_are_written_from_approval_feedback(tmp_path):
    approvals = [
        {
            "asset_name": "LensWipes.jpg",
            "status": "changes_requested",
            "post_type": "feed_post",
            "notes": [{"author": "Tiaan", "text": "Caption feels too generic and needs before/after framing."}],
        },
        {
            "asset_name": "Ash.jpg",
            "status": "rejected",
            "post_type": "story",
            "reject_reason": "Too many similar sunglasses product shots in one batch.",
        },
    ]

    written = _write_learning_and_prompt_reports(tmp_path / "reports", approvals)

    learning = json.loads(Path(written["learning_json"]).read_text(encoding="utf-8"))
    prompt = json.loads(Path(written["prompt_json"]).read_text(encoding="utf-8"))
    assert learning["owner_feedback_summary"]["status_counts"]["changes_requested"] == 1
    assert any("generic" in item.lower() for item in learning["owner_feedback_summary"]["change_lessons"])
    assert any("before/after" in item["suggestion"].lower() for item in prompt["suggestions"])
    assert prompt["auto_apply"] is False


def test_dashboard_api_dave_chat_explains_worker_chain_and_safety(tmp_path):
    client, _, _, _, _ = _build_app(tmp_path)

    response = client.post("/api/dave-chat", json={"message": "what will run if I click run Dave now?"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["speaker"] == "Dave"
    assert "content picker" in payload["reply"].lower()
    assert "approval" in payload["reply"].lower()
    assert "nothing posts live" in payload["reply"].lower()
    assert payload["suggested_actions"][0]["label"] == "Run Dave now"
