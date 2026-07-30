import json
import sqlite3
import subprocess
from pathlib import Path

from trulyblue_os.approval import sync_approval_cards, transition_approval_record
from trulyblue_os.dave_posting import build_publish_queue, build_publish_queue_from_db, render_publish_queue_markdown, write_publish_queue
from trulyblue_os.db import init_db


APPROVAL_CARDS = [
    {
        "asset_name": "SaharaSide.jpg",
        "post_type": "feed_or_story",
        "posting_window": "18:00",
        "generation_mode": "existing_asset",
        "hook": "Bright day out? Let your frames do more.",
        "caption": "Outdoor glare post.",
        "cta": "Choose your sunny-day pair.",
        "hashtags": ["#TrulyBlue", "#Sunglasses"],
        "cover_text": "SUN READY",
        "status": "approved",
    },
    {
        "asset_name": "OldGraphic.jpg",
        "post_type": "feed_post",
        "posting_window": "12:30",
        "generation_mode": "ai_backup_concept",
        "hook": "Long screen day again?",
        "caption": "Blue-light comfort post.",
        "cta": "Find your pair.",
        "hashtags": ["#TrulyBlue", "#BlueLight"],
        "cover_text": "SCREEN RELIEF",
        "status": "needs_approval",
    },
]


def test_build_publish_queue_only_includes_approved_cards():
    queue = build_publish_queue(APPROVAL_CARDS, platform="instagram", publish_mode="dry_run")

    assert len(queue) == 1
    assert queue[0]["asset_name"] == "SaharaSide.jpg"
    assert queue[0]["platform"] == "instagram"
    assert queue[0]["publish_mode"] == "dry_run"
    assert queue[0]["payload"]["caption"].endswith("#TrulyBlue #Sunglasses")



def test_render_publish_queue_markdown_is_readable():
    markdown = render_publish_queue_markdown(build_publish_queue(APPROVAL_CARDS, platform="instagram"))

    assert "# Dave Publish Queue" in markdown
    assert "SaharaSide.jpg" in markdown
    assert "instagram" in markdown



def test_write_publish_queue_creates_json_and_markdown(tmp_path):
    written = write_publish_queue(build_publish_queue(APPROVAL_CARDS, platform="instagram"), tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "Dave Publish Queue" in Path(written["markdown_path"]).read_text(encoding="utf-8")



def test_build_publish_queue_from_db_only_includes_scheduled_records(tmp_path):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    scheduled_card = {**APPROVAL_CARDS[0], "status": "needs_approval", "workflow_id": ""}
    synced = sync_approval_cards(conn, [scheduled_card], run_id="run-001")
    scheduled_id = synced[0]["workflow_id"]
    transition_approval_record(conn, scheduled_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, scheduled_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    sync_approval_cards(conn, [{**APPROVAL_CARDS[1], "asset_name": "PendingOnly.jpg", "status": "needs_approval"}], run_id="run-001")
    conn.close()

    queue = build_publish_queue_from_db(db_path, platform="instagram", publish_mode="dry_run", include_future=True)

    assert len(queue) == 1
    assert queue[0]["asset_name"] == "SaharaSide.jpg"
    assert queue[0]["workflow_id"] == scheduled_id
    assert queue[0]["scheduled_for"] == "2026-07-03T18:00:00+02:00"



def test_run_dave_publish_queue_script_can_source_from_workflow_db(tmp_path):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    workflow_id = sync_approval_cards(conn, [{**APPROVAL_CARDS[0], "status": "needs_approval"}], run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, workflow_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    conn.close()

    result = subprocess.run(
        [
            "/opt/anaconda3/bin/python",
            "scripts/run_dave_publish_queue.py",
            "--workflow-db",
            str(db_path),
            "--include-future",
            "--output",
            str(tmp_path / "publish"),
        ],
        capture_output=True,
        text=True,
        cwd="/Users/Topg/Documents/trulyblue-marketing-os",
        check=True,
    )

    payload = json.loads(result.stdout)
    queue = json.loads(Path(payload["json_path"]).read_text(encoding="utf-8"))
    assert payload["queue_count"] == 1
    assert queue[0]["workflow_id"] == workflow_id
    assert queue[0]["scheduled_for"] == "2026-07-03T18:00:00+02:00"



def test_build_publish_queue_from_db_only_includes_due_scheduled_records(tmp_path):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    due_id = sync_approval_cards(conn, [{**APPROVAL_CARDS[0], "asset_name": "DueNow.jpg", "status": "needs_approval"}], run_id="run-001")[0]["workflow_id"]
    future_id = sync_approval_cards(conn, [{**APPROVAL_CARDS[0], "asset_name": "FutureOnly.jpg", "status": "needs_approval"}], run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, due_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, due_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    transition_approval_record(conn, future_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, future_id, status="scheduled", actor="Dave", scheduled_for="2026-07-04T18:00:00+02:00")
    conn.close()

    queue = build_publish_queue_from_db(
        db_path,
        platform="instagram",
        publish_mode="dry_run",
        as_of="2026-07-03T18:30:00+02:00",
        include_future=False,
    )

    assert [item["workflow_id"] for item in queue] == [due_id]



def test_build_publish_queue_keeps_best_media_source_path():
    queue = build_publish_queue(
        [
            {
                **APPROVAL_CARDS[0],
                "preview_image_path": "/tmp/sahara-feed.jpg",
                "preview_video_path": "/tmp/sahara-reel.mp4",
                "local_asset_path": "/tmp/source.jpg",
            }
        ],
        platform="instagram",
        publish_mode="live",
    )

    assert queue[0]["media_path"] == "/tmp/sahara-reel.mp4"
    assert queue[0]["payload"]["media_path"] == "/tmp/sahara-reel.mp4"
    assert queue[0]["payload"]["source_image_path"] == "/tmp/sahara-feed.jpg"
