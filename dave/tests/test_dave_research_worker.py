import sqlite3
from pathlib import Path

from trulyblue_os.dashboard_api import create_dashboard_app
from trulyblue_os.db import init_db
from trulyblue_os.dave_research_worker import get_latest_research_run, run_research_worker


HTML = """
<li class="b_algo"><h2><a href="https://example.com/competitor-reels">Competitor Reel Strategy</a></h2>
<p>Outdoor glare hooks, short reels, and comfort-led CTAs are repeating across eyewear brands.</p></li>
<li class="b_algo"><h2><a href="https://example.com/lens-cleaning">Lens cleaning post ideas</a></h2>
<p>Before and after cleaning demos and routine-based accessory content keep showing up.</p></li>
"""


def test_run_research_worker_writes_reports_and_persists_structured_results(tmp_path):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    conn.close()

    written = run_research_worker(
        db_path=db_path,
        output_dir=tmp_path / "reports" / "market_research" / "latest",
        queries=["eyewear reel strategy"],
        fetcher=lambda _query: HTML,
        max_results_per_query=2,
    )

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    latest = get_latest_research_run(db_path)
    assert latest["worker_name"] == "researcher"
    assert latest["research_type"] == "external_search_market_research"
    assert latest["source_count"] == 2
    assert latest["recommendations"]
    assert latest["confidence"] in {"low", "medium", "high"}
    assert latest["patterns_found"]["hook_patterns"]


def test_dashboard_api_exposes_latest_research_summary(tmp_path):
    db_path = tmp_path / "workflow.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    conn.close()

    run_research_worker(
        db_path=db_path,
        output_dir=tmp_path / "reports" / "market_research" / "latest",
        queries=["eyewear reel strategy"],
        fetcher=lambda _query: HTML,
        max_results_per_query=2,
    )

    app = create_dashboard_app(db_path=db_path, reports_root=tmp_path / "reports", repo_root=tmp_path)
    client = app.test_client() if hasattr(app, "test_client") else None
    if client is None:
        from fastapi.testclient import TestClient

        client = TestClient(app)

    response = client.get("/api/research/latest")
    system = client.get("/api/system")

    assert response.status_code == 200
    payload = response.json()
    assert payload["worker_name"] == "researcher"
    assert payload["source_count"] == 2
    assert payload["recommendations"]

    assert system.status_code == 200
    system_payload = system.json()
    assert system_payload["research"]["worker_name"] == "researcher"
    assert system_payload["research"]["source_count"] == 2
