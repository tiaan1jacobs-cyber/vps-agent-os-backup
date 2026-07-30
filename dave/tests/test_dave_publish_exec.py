import json
import sqlite3
import subprocess

import pytest

from trulyblue_os.approval import sync_approval_cards, transition_approval_record
from trulyblue_os.db import init_db
from trulyblue_os.dave_posting import build_publish_queue_from_db
from trulyblue_os.dave_publish_exec import execute_publish_queue, write_publish_execution_report


CARDS = [
    {
        "asset_name": "Sahara.jpg",
        "post_type": "feed_or_story",
        "posting_window": "18:00",
        "generation_mode": "existing_asset",
        "hook": "Bright day out? Let your frames do more.",
        "caption": "Outdoor glare post.",
        "cta": "Choose your sunny-day pair.",
        "hashtags": ["#TrulyBlue", "#Sunglasses"],
        "cover_text": "SUN READY",
        "status": "needs_approval",
    }
]


DUE_AS_OF = "2026-07-03T18:30:00+02:00"


def _scheduled_queue(tmp_path, *, scheduled_for="2026-07-03T18:00:00+02:00", provider="meta_simulator"):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    workflow_id = sync_approval_cards(conn, CARDS, run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, workflow_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for=scheduled_for)
    conn.close()
    queue = build_publish_queue_from_db(db_path, platform="instagram", publish_mode="dry_run", include_future=True, publish_provider=provider)
    return db_path, workflow_id, queue


def test_execute_publish_queue_marks_dry_run_items_as_ready_without_changing_workflow(tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path)

    results = execute_publish_queue(queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    assert results[0]["status"] == "dry_run_ready"
    assert results[0]["workflow_id"] == workflow_id
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (workflow_id,)).fetchone()[0]
    assert status == "scheduled"



def test_write_publish_execution_report_creates_json_and_markdown(tmp_path):
    db_path, _, queue = _scheduled_queue(tmp_path)
    results = execute_publish_queue(queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    written = write_publish_execution_report(results, tmp_path / "publish_exec")

    assert (tmp_path / "publish_exec" / "dave_publish_execution.json").exists()
    assert (tmp_path / "publish_exec" / "dave_publish_execution.md").exists()
    assert "Dave Publish Execution" in (tmp_path / "publish_exec" / "dave_publish_execution.md").read_text(encoding="utf-8")
    assert written["json_path"].endswith("dave_publish_execution.json")



def test_run_dave_publish_exec_script_executes_queue_json(tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path)
    queue_path = tmp_path / "queue.json"
    queue_path.write_text(json.dumps(queue, indent=2), encoding="utf-8")

    result = subprocess.run(
        [
            "/opt/anaconda3/bin/python",
            "scripts/run_dave_publish_exec.py",
            "--queue-json",
            str(queue_path),
            "--workflow-db",
            str(db_path),
            "--as-of",
            DUE_AS_OF,
            "--output",
            str(tmp_path / "exec"),
        ],
        capture_output=True,
        text=True,
        cwd="/Users/Topg/Documents/trulyblue-marketing-os",
        check=True,
    )

    payload = json.loads(result.stdout)
    report = json.loads((tmp_path / "exec" / "dave_publish_execution.json").read_text(encoding="utf-8"))
    assert payload["result_count"] == 1
    assert report[0]["workflow_id"] == workflow_id
    assert report[0]["status"] == "dry_run_ready"



def test_execute_publish_queue_live_mode_marks_workflow_posted(tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path)
    live_queue = [{**queue[0], "publish_mode": "live"}]

    results = execute_publish_queue(live_queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    assert results[0]["status"] == "posted"
    assert results[0]["workflow_id"] == workflow_id
    assert results[0]["remote_post_id"].startswith("meta-sim-")
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (workflow_id,)).fetchone()[0]
    assert status == "posted"



def test_execute_publish_queue_live_mode_marks_workflow_failed_when_caption_missing(tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path)
    broken_payload = {**queue[0]["payload"], "caption": ""}
    live_queue = [{**queue[0], "publish_mode": "live", "payload": broken_payload}]

    results = execute_publish_queue(live_queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    assert results[0]["status"] == "failed"
    assert "caption" in results[0]["error"].lower()
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (workflow_id,)).fetchone()[0]
    assert status == "failed"



def test_execute_publish_queue_skips_future_scheduled_items_without_workflow_change(tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path, scheduled_for="2026-07-04T18:00:00+02:00")

    results = execute_publish_queue(queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    assert results[0]["status"] == "not_due"
    assert "not arrived yet" in results[0]["error"].lower()
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (workflow_id,)).fetchone()[0]
    assert status == "scheduled"



def test_execute_publish_queue_live_mode_can_use_composio_provider(monkeypatch, tmp_path):
    db_path, workflow_id, queue = _scheduled_queue(tmp_path, provider="composio")
    live_queue = [{**queue[0], "publish_mode": "live"}]

    monkeypatch.setattr(
        "trulyblue_os.dave_publish_exec.execute_composio_publish",
        lambda request: {
            "status": "posted",
            "would_publish": True,
            "publish_provider": "composio",
            "remote_post_id": "comp-123",
            "tool_slug": request.get("tool_slug", ""),
        },
    )

    results = execute_publish_queue(live_queue, workflow_db_path=db_path, as_of=DUE_AS_OF)

    assert results[0]["status"] == "posted"
    assert results[0]["publish_provider"] == "composio"
    assert results[0]["remote_post_id"] == "comp-123"
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (workflow_id,)).fetchone()[0]
    assert status == "posted"
