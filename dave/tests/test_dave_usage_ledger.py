import sqlite3

from trulyblue_os.dave_usage_ledger import build_usage_ledger
from trulyblue_os.db import init_db


def test_usage_ledger_tracks_recent_assets_and_families(tmp_path):
    db = tmp_path / "test.sqlite"
    conn = sqlite3.connect(db)
    init_db(conn)
    conn.execute("insert into approval_records(workflow_id,run_id,asset_name,status,payload_json) values(?,?,?,?,?)", ("w1", "r1", "SaharaSide.jpg", "needs_approval", "{}"))
    conn.commit()
    ledger = build_usage_ledger(conn)
    conn.close()
    assert ledger["recent_assets"][0]["asset_name"] == "SaharaSide.jpg"
    assert "sahara" in ledger["recent_families"]
