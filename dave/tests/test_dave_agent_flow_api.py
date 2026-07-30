import json
import sqlite3

from fastapi.testclient import TestClient

from trulyblue_os.dashboard_api import create_dashboard_app
from trulyblue_os.db import init_db


def test_agent_flow_api_shows_each_worker_inputs_outputs_and_prompt_controls(tmp_path):
    reports = tmp_path / "reports"
    (reports / "market_research" / "latest").mkdir(parents=True)
    (tmp_path / "01_BRAND_ANALYSIS").mkdir(parents=True)
    (reports / "content_picker" / "latest").mkdir(parents=True)
    (reports / "research" / "latest").mkdir(parents=True)
    (reports / "writer" / "latest").mkdir(parents=True)
    (reports / "post_prep" / "latest").mkdir(parents=True)

    (reports / "market_research" / "latest" / "market_research.json").write_text(
        json.dumps(
            {
                "status": "complete",
                "source_count": 4,
                "confidence": "high",
                "content_recommendations": ["Use sunny outdoor/glare angles for sunglasses assets."],
                "content_picker_input": {"priority_angles": ["outdoor_glare"]},
                "sources": [{"title": "Eyewear reel hooks", "url": "https://example.com/reels", "query": "eyewear reels"}],
                "research_agent_prompt": "You are Dave, the TrulyBlue research agent.",
                "asset_briefing_loaded": False,
                "verified_last_24h_social_sources": False,
                "drive_input_status": "Missing input logged: asset_briefing_and_inventory.",
                "detailed_research_brief": {
                    "objective": "Find current social content ideas for TrulyBlue eyewear.",
                    "hook_library": ["Too much screen time today?"],
                    "format_library": ["Short Reel"],
                    "cta_library": ["Find your everyday pair."],
                    "what_to_avoid": ["Do not use medical guarantees."],
                    "handoff_to_content_picker": {"priority_angles": ["outdoor_glare"]},
                },
            }
        ),
        encoding="utf-8",
    )
    (reports / "market_research" / "latest" / "market_research.md").write_text(
        "# Daily Research — TrulyBlue — 2026-07-07\n\n## 1. Top 10 trending IG/TikTok hooks (last 24 hours)\n\nActual markdown report body.",
        encoding="utf-8",
    )
    (tmp_path / "01_BRAND_ANALYSIS" / "competitor-feed.json").write_text(
        json.dumps({"posts": [], "profile_status": [{"profile": "execuspecs", "status": "blocked", "blocker": "403 Forbidden"}]}),
        encoding="utf-8",
    )
    (tmp_path / "01_BRAND_ANALYSIS" / "research-output.md").write_text(
        "# Instagram Competitor Research — South Africa\n\n## Profiles attempted and blockers\n- **@execuspecs** — blocked / posts=0 / blocker: 403 Forbidden\n",
        encoding="utf-8",
    )
    (reports / "research" / "latest" / "research_brief.json").write_text(
        json.dumps(
            {
                "status": "complete",
                "worker_name": "source_asset_analyser",
                "asset_analyser_prompt": "You are Dave's Source/asset analyser for TrulyBlue.",
                "asset_summary": {"total_assets_seen": 3},
                "asset_quality_notes": [{"asset_name": "Sahara.jpg", "blockers": []}],
                "best_opportunities": [{"asset_name": "Sahara.jpg"}],
                "automation_notes": {"next_system_step": "Content picker reads this brief."},
            }
        ),
        encoding="utf-8",
    )
    (reports / "research" / "latest" / "research_brief.md").write_text(
        "# TrulyBlue Source/Asset Analysis Brief\n\n## Best content opportunities\n\nSahara.jpg",
        encoding="utf-8",
    )
    (reports / "content_picker" / "latest" / "content_picker.json").write_text(
        json.dumps({"status": "complete", "chosen_count": 5, "chosen_assets": [{"asset_name": "Sahara.jpg"}]}),
        encoding="utf-8",
    )
    (reports / "writer" / "latest" / "writer_worker.json").write_text(
        json.dumps({"status": "complete", "draft_count": 5, "drafts": [{"asset_name": "Sahara.jpg"}]}),
        encoding="utf-8",
    )
    (reports / "post_prep" / "latest" / "post_prep.json").write_text(
        json.dumps({"status": "complete", "package_count": 5, "packages": [{"asset_name": "Sahara.jpg"}]}),
        encoding="utf-8",
    )

    client = TestClient(create_dashboard_app(db_path=tmp_path / "trulyblue.sqlite", reports_root=reports, repo_root=tmp_path))

    response = client.get("/api/agent-flow")

    assert response.status_code == 200
    payload = response.json()
    assert payload["headline"] == "Dave visual worker chain"
    assert [agent["key"] for agent in payload["agents"]][:5] == ["research", "source_asset_analyser", "content_picker", "edit_planner", "writer"]
    assert payload["agents"][0]["output_path"].endswith("market_research.json")
    assert payload["agents"][0]["confidence"] == "high"
    assert payload["agents"][0]["rules"]
    assert payload["agents"][0]["sources"][0]["title"] == "Eyewear reel hooks"
    assert "Drive asset briefing is not loaded yet" in payload["agents"][0]["warnings"][0]
    assert any("Instagram Composio research" in warning for warning in payload["agents"][0]["warnings"])
    assert any("X/Twitter read-only competitor research" in warning for warning in payload["agents"][0]["warnings"])
    assert payload["agents"][0]["research_agent_prompt"].startswith("You are Dave")
    assert payload["agents"][0]["detailed_brief"]["hook_library"] == ["Too much screen time today?"]
    assert payload["agents"][0]["research_markdown_path"].endswith("market_research.md")
    assert "Actual markdown report body" in payload["agents"][0]["research_markdown"]
    assert payload["agents"][0]["instagram_competitor_feed_exists"] is True
    assert payload["agents"][0]["instagram_competitor_feed_path"].endswith("competitor-feed.json")
    assert "Instagram Competitor Research" in payload["agents"][0]["instagram_competitor_markdown"]
    assert "@execuspecs" in payload["agents"][0]["instagram_competitor_markdown"]
    assert payload["agents"][1]["key"] == "source_asset_analyser"
    assert payload["agents"][1]["status"] == "complete"
    assert payload["agents"][1]["output_exists"] is True
    assert payload["agents"][1]["metric"] == 3
    assert payload["agents"][1]["asset_analyser_prompt"].startswith("You are Dave's Source/asset analyser")
    assert "Sahara.jpg" in payload["agents"][1]["asset_markdown"]
    assert "market_research.json" in payload["agents"][2]["input_path"]
    assert "research_brief.json" in payload["agents"][2]["input_path"]
    assert payload["agents"][4]["metric_label"] == "drafts"
    assert any(control["key"] == "post_generation_prompt" for control in payload["prompt_controls"])
    assert payload["background_model"]["simple_explanation"].startswith("Hermes is the runner")


def test_run_draft_cycle_endpoint_runs_safe_local_pipeline_and_syncs_approvals(tmp_path):
    reports = tmp_path / "reports"
    db_path = tmp_path / "trulyblue.sqlite"
    conn = sqlite3.connect(db_path)
    init_db(conn)
    conn.close()
    (reports / "market_research" / "latest").mkdir(parents=True)
    (reports / "research" / "latest").mkdir(parents=True)
    (reports / "market_research" / "latest" / "market_research.json").write_text(
        json.dumps(
            {
                "run_id": "market-1",
                "content_picker_input": {
                    "priority_formats": ["short_reel"],
                    "priority_angles": ["outdoor_glare"],
                    "cta_direction": ["shop_pair"],
                    "editing_moves": ["cut_into_short_clips"],
                    "evidence_strength": "high",
                },
                "content_recommendations": ["Use sunny outdoor/glare angles for sunglasses assets."],
            }
        ),
        encoding="utf-8",
    )
    (reports / "research" / "latest" / "research_brief.json").write_text(
        json.dumps(
            {
                "best_opportunities": [
                    {
                        "asset_id": "drive-sahara-side",
                        "asset_name": "SaharaSide.jpg",
                        "score": 80,
                        "recommended_format": "feed_or_story",
                        "content_angle": "outdoor_glare",
                        "cta_direction": "Invite shoppers to choose a pair.",
                    },
                    {
                        "asset_id": "drive-sahara-front",
                        "asset_name": "Sahara.jpg",
                        "score": 79,
                        "recommended_format": "feed_or_story",
                        "content_angle": "outdoor_glare",
                        "cta_direction": "Invite shoppers to choose a pair.",
                    },
                    {
                        "asset_id": "drive-phantom",
                        "asset_name": "Phantom.jpg",
                        "score": 78,
                        "recommended_format": "feed_or_story",
                        "content_angle": "outdoor_glare",
                        "cta_direction": "Invite shoppers to choose a pair.",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    local_dir = tmp_path / "media"
    local_dir.mkdir()
    (local_dir / "SaharaSide.jpg").write_bytes(b"image")
    (local_dir / "Phantom.jpg").write_bytes(b"image")
    manifest_dir = tmp_path / "data" / "drive_cache"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "fbi_trulyblue_manifest.json").write_text(
        json.dumps([
            {"id": "local-sahara", "name": "SaharaSide.jpg", "mimeType": "image/jpeg", "local_path": str(local_dir / "SaharaSide.jpg")},
            {"id": "local-phantom", "name": "Phantom.jpg", "mimeType": "image/jpeg", "local_path": str(local_dir / "Phantom.jpg")},
        ]),
        encoding="utf-8",
    )
    client = TestClient(create_dashboard_app(db_path=db_path, reports_root=reports, repo_root=tmp_path))

    response = client.post("/api/run/draft-cycle?limit=2")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "complete"
    assert payload["publish_mode"] == "dry_run_only"
    # Picker now scans the full pool; without a local manifest it falls back to the brief.
    # In this test we provide only the brief, so chosen_assets should reflect the brief.
    assert "SaharaSide.jpg" in payload["chosen_assets"]
    assert "Sahara.jpg" not in payload["chosen_assets"]
    assert "Phantom.jpg" in payload["chosen_assets"]
    assert len(payload["chosen_assets"]) == 2
    assert (reports / "approval" / "latest" / "approval_cards.json").exists()
    approvals = client.get("/api/approvals").json()
    assert len(approvals) == 2
    assert approvals[0]["status"] == "review"
