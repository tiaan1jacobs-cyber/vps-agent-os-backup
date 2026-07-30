import json
import sqlite3
import subprocess

import pytest

from trulyblue_os.approval import (
    apply_approval_action,
    list_approval_records,
    read_approval_record,
    sync_approval_cards,
    transition_approval_record,
)
from trulyblue_os.db import init_db


CARDS = [
    {
        "asset_name": "SaharaSide.jpg",
        "post_type": "feed_or_story",
        "posting_window": "18:00",
        "generation_mode": "existing_asset",
        "hook": "Bright day out? Let your frames do more.",
        "caption": "Preview card.",
        "cta": "Choose your pair.",
        "hashtags": ["#TrulyBlue"],
        "cover_text": "SUN READY",
        "reason": "Picked for preview test.",
        "status": "needs_approval",
    }
]


def test_sync_approval_cards_persists_and_reuses_workflow_record(tmp_path):
    conn = sqlite3.connect(tmp_path / "trulyblue.sqlite")
    init_db(conn)

    first = sync_approval_cards(conn, CARDS, run_id="run-001")
    second = sync_approval_cards(conn, CARDS, run_id="run-001")

    assert first[0]["workflow_id"]
    assert first[0]["workflow_id"] == second[0]["workflow_id"]
    rows = list_approval_records(conn)
    assert len(rows) == 1
    assert rows[0]["status"] == "needs_approval"


def test_transition_approval_record_enforces_approval_gate(tmp_path):
    conn = sqlite3.connect(tmp_path / "trulyblue.sqlite")
    init_db(conn)
    synced = sync_approval_cards(conn, CARDS, run_id="run-001")
    workflow_id = synced[0]["workflow_id"]

    with pytest.raises(ValueError):
        transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")

    approved = transition_approval_record(conn, workflow_id, status="approved", actor="Tiaan")
    scheduled = transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")

    assert approved["status"] == "approved"
    assert approved["updated_by"] == "Tiaan"
    assert scheduled["status"] == "scheduled"
    assert scheduled["scheduled_for"] == "2026-07-03T18:00:00+02:00"


def test_transition_approval_record_allows_posted_and_failed_after_schedule(tmp_path):
    conn = sqlite3.connect(tmp_path / "trulyblue.sqlite")
    init_db(conn)
    workflow_id = sync_approval_cards(conn, CARDS, run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, workflow_id, status="approved", actor="Tiaan")
    transition_approval_record(conn, workflow_id, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")

    posted = transition_approval_record(conn, workflow_id, status="posted", actor="Dave")

    assert posted["status"] == "posted"

    workflow_id_2 = sync_approval_cards(conn, [{**CARDS[0], "asset_name": "Nebula.jpg"}], run_id="run-001")[0]["workflow_id"]
    transition_approval_record(conn, workflow_id_2, status="approved", actor="Tiaan")
    transition_approval_record(conn, workflow_id_2, status="scheduled", actor="Dave", scheduled_for="2026-07-03T18:00:00+02:00")
    failed = transition_approval_record(conn, workflow_id_2, status="failed", actor="Dave")

    assert failed["status"] == "failed"
    assert len(list_approval_records(conn)) == 2


def test_apply_approval_action_updates_sqlite_record_by_db_path(tmp_path):
    db_path = tmp_path / "trulyblue.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    workflow_id = sync_approval_cards(conn, CARDS, run_id="run-001")[0]["workflow_id"]
    conn.close()

    approved = apply_approval_action(db_path, workflow_id, action="approve", actor="Tiaan")
    fetched = read_approval_record(db_path, workflow_id)

    assert approved["status"] == "approved"
    assert approved["updated_by"] == "Tiaan"
    assert fetched["workflow_id"] == workflow_id
    assert fetched["status"] == "approved"


def test_manage_dave_approval_script_transitions_and_prints_json(tmp_path):
    db_path = tmp_path / "trulyblue.sqlite"
    approval_dir = tmp_path / "approval_dashboard"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    cards = sync_approval_cards(conn, CARDS, run_id="run-001")
    workflow_id = cards[0]["workflow_id"]
    conn.close()
    approval_dir.mkdir(parents=True)
    (approval_dir / "approval_cards.json").write_text(json.dumps(cards, indent=2), encoding="utf-8")

    approve = subprocess.run(
        [
            "/opt/anaconda3/bin/python",
            "scripts/manage_dave_approval.py",
            "--db",
            str(db_path),
            "--approval-dir",
            str(approval_dir),
            "approve",
            workflow_id,
            "--actor",
            "Tiaan",
        ],
        capture_output=True,
        text=True,
        cwd="/Users/Topg/Documents/trulyblue-marketing-os",
        check=True,
    )
    scheduled = subprocess.run(
        [
            "/opt/anaconda3/bin/python",
            "scripts/manage_dave_approval.py",
            "--db",
            str(db_path),
            "--approval-dir",
            str(approval_dir),
            "schedule",
            workflow_id,
            "--actor",
            "Dave",
            "--scheduled-for",
            "2026-07-03T18:00:00+02:00",
        ],
        capture_output=True,
        text=True,
        cwd="/Users/Topg/Documents/trulyblue-marketing-os",
        check=True,
    )

    approve_payload = json.loads(approve.stdout)
    scheduled_payload = json.loads(scheduled.stdout)
    saved_cards = json.loads((approval_dir / "approval_cards.json").read_text(encoding="utf-8"))

    assert approve_payload["status"] == "approved"
    assert scheduled_payload["status"] == "scheduled"
    assert scheduled_payload["scheduled_for"] == "2026-07-03T18:00:00+02:00"
    assert saved_cards[0]["status"] == "scheduled"


def test_apply_approval_action_rewrites_dashboard_json_when_requested(tmp_path):
    db_path = tmp_path / "trulyblue.sqlite"
    approval_dir = tmp_path / "approval_dashboard"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    cards = sync_approval_cards(conn, CARDS, run_id="run-001")
    conn.close()
    approval_dir.mkdir(parents=True)
    (approval_dir / "approval_cards.json").write_text(json.dumps(cards, indent=2), encoding="utf-8")

    apply_approval_action(db_path, cards[0]["workflow_id"], action="approve", actor="Tiaan", approval_dir=approval_dir)

    saved_cards = json.loads((approval_dir / "approval_cards.json").read_text(encoding="utf-8"))
    assert saved_cards[0]["status"] == "approved"
    assert saved_cards[0]["updated_by"] == "Tiaan"
