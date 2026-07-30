import json
import sqlite3
from pathlib import Path

from trulyblue_os.approval import sync_approval_cards, transition_approval_record
from trulyblue_os.dave_posting_worker import run_posting_worker
from trulyblue_os.db import init_db


CARD = {
    "asset_name": "Sahara.jpg",
    "post_type": "story",
    "posting_window": "18:00",
    "generation_mode": "existing_asset",
    "hook": "Bright day out? Let your frames do more.",
    "caption": "Outdoor glare post.",
    "cta": "Choose your sunny-day pair.",
    "hashtags": ["#TrulyBlue", "#Sunglasses"],
    "cover_text": "SUN READY",
    "status": "needs_approval",
    "preview_image_path": "/tmp/sahara.jpg",
}


def _workflow_db(tmp_path: Path) -> tuple[Path, str, str]:
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    due_id = sync_approval_cards(conn, [{**CARD, "asset_name": "DueNow.jpg"}], run_id="run-001")[0]["workflow_id"]
    future_id = sync_approval_cards(conn, [{**CARD, "asset_name": "FutureOnly.jpg"}], run_id="run-001")[0]["workflow_id"]
    pending_id = sync_approval_cards(conn, [{**CARD, "asset_name": "PendingOnly.jpg"}], run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, due_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, due_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    transition_approval_record(conn, future_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, future_id, status="scheduled", actor="Dave", scheduled_for="2026-07-04T18:00:00+02:00")
    conn.close()
    return db_path, due_id, pending_id


def test_run_posting_worker_only_executes_due_scheduled_items_and_reports_files(tmp_path):
    db_path, due_id, _ = _workflow_db(tmp_path)

    summary = run_posting_worker(
        db_path,
        output_dir=tmp_path / "posting_worker",
        platform="instagram",
        publish_mode="dry_run",
        as_of="2026-07-03T18:30:00+02:00",
    )

    assert summary["worker_name"] == "posting_worker"
    assert summary["queue_count"] == 1
    assert summary["result_count"] == 1
    assert summary["success_count"] == 1
    assert summary["failure_count"] == 0
    assert summary["results"][0]["workflow_id"] == due_id
    assert summary["results"][0]["status"] == "dry_run_ready"
    assert Path(summary["queue_json_path"]).exists()
    assert Path(summary["execution_json_path"]).exists()


def test_run_posting_worker_reports_failed_live_publish_and_marks_workflow_failed(tmp_path):
    db_path, due_id, _ = _workflow_db(tmp_path)
    conn = sqlite3.connect(db_path)
    row = conn.execute("select payload_json from approval_records where workflow_id = ?", (due_id,)).fetchone()
    payload = json.loads(row[0])
    payload.update({"hook": "", "caption": "", "cta": "", "hashtags": []})
    conn.execute("update approval_records set payload_json = ? where workflow_id = ?", (json.dumps(payload), due_id))
    conn.commit()
    conn.close()

    summary = run_posting_worker(
        db_path,
        output_dir=tmp_path / "posting_worker",
        platform="instagram",
        publish_mode="live",
        as_of="2026-07-03T18:30:00+02:00",
    )

    assert summary["queue_count"] == 1
    assert summary["failure_count"] == 1
    assert "caption" in summary["failures"][0]["error"].lower()
    conn = sqlite3.connect(db_path)
    status = conn.execute("select status from approval_records where workflow_id = ?", (due_id,)).fetchone()[0]
    conn.close()
    assert status == "failed"
