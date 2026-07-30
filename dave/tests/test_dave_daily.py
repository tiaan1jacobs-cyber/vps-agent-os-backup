import json
import sqlite3
from pathlib import Path

from trulyblue_os.dave_daily import (
    adjust_posting_times,
    build_ai_content_fallback_plan,
    build_dave_daily_plan,
    editing_capabilities,
    research_accuracy_plan,
    write_dave_daily_run,
)
from trulyblue_os.media_prep import write_test_image


MARKET = {
    "source_count": 4,
    "hook_patterns": {"outdoor_glare": {"matches": 2}, "style_identity": {"matches": 1}},
    "format_patterns": {"short_reel": {"matches": 1}},
    "cta_patterns": {"shop_pair": {"matches": 1}},
    "content_recommendations": ["Use sunny outdoor/glare angles for sunglasses assets."],
}

DRIVE = {
    "asset_summary": {
        "total_assets_seen": 153,
        "by_category": {"sunglasses": 31, "accessory": 68},
    },
    "best_opportunities": [
        {
            "asset_name": "Sahara.jpg",
            "category": "sunglasses",
            "content_angle": "outdoor_glare",
            "recommended_format": "feed_or_story",
            "cta_direction": "Invite shoppers to choose a pair for bright outdoor days.",
            "mood_music_direction": "sunny, confident, premium outdoor mood",
        }
    ],
}

ANALYTICS = [
    {"post_id": "p1", "posted_at": "2026-07-01T18:00:00+02:00", "engagement_rate": 0.08, "saves": 5},
    {"post_id": "p2", "posted_at": "2026-07-01T09:00:00+02:00", "engagement_rate": 0.02, "saves": 1},
]


def test_adjust_posting_times_uses_analytics_when_available():
    plan = adjust_posting_times(ANALYTICS)

    assert plan["mode"] == "analytics_adjusted"
    assert plan["recommended_windows"][0] == "18:00"
    assert "09:00" not in plan["recommended_windows"][:1]


def test_adjust_posting_times_uses_testing_windows_without_analytics():
    plan = adjust_posting_times([])

    assert plan["mode"] == "exploration"
    assert plan["recommended_windows"] == ["09:00", "12:30", "18:00"]


def test_research_accuracy_plan_refreshes_competitors_and_sources():
    plan = research_accuracy_plan(MARKET)

    assert plan["cadence"] == "weekly_plus_before_campaigns"
    assert plan["minimum_sources"] >= 4
    assert "refresh competitor/source list" in plan["quality_checks"]


def test_editing_and_ai_generation_capabilities_are_explicit():
    edits = editing_capabilities()
    fallback = build_ai_content_fallback_plan(remaining_usable_assets=2, recent_performance="weak")

    assert "image_resize" in edits
    assert "video_reel_cut_plan" in edits
    assert fallback["should_generate_ai_content"] is True
    assert "fully_ai_generated_concepts" in fallback["allowed_generation_types"]


def test_build_dave_daily_plan_combines_schedule_research_editing_and_ai_fallback():
    plan = build_dave_daily_plan(MARKET, DRIVE, analytics=ANALYTICS, remaining_usable_assets=2, recent_performance="weak")

    assert plan["marketer_name"] == "Dave"
    assert plan["posting_time_plan"]["recommended_windows"][0] == "18:00"
    assert plan["ai_content_fallback"]["should_generate_ai_content"] is True
    assert plan["editing_capabilities"]["can_prepare_visuals"] is True
    assert plan["next_run_steps"][0] == "scan_drive_changes"
    assert plan["scored_opportunities"]
    assert plan["best_slots"][0]["posting_window"] == "18:00"
    assert plan["generated_content"]
    assert plan["generated_content"][0]["hook"]
    assert plan["approval_cards"]
    assert plan["approval_cards"][0]["status"] == "needs_approval"
    assert plan["publish_queue"] == []
    assert plan["meta_publish_payloads"] == []
    assert plan["reel_plans"]
    assert plan["learning_summary"]["best_posting_window"] == "18:00"


def test_write_dave_daily_run_creates_visible_run_folder(tmp_path):
    plan = build_dave_daily_plan(MARKET, DRIVE, analytics=ANALYTICS, remaining_usable_assets=2, recent_performance="weak")

    written = write_dave_daily_run(plan, tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert Path(written["approval_json_path"]).exists()
    assert Path(written["html_path"]).exists()
    assert Path(written["publish_json_path"]).exists()
    assert Path(written["publish_markdown_path"]).exists()
    assert Path(written["meta_json_path"]).exists()
    assert Path(written["meta_markdown_path"]).exists()
    assert Path(written["reel_json_path"]).exists()
    assert Path(written["reel_markdown_path"]).exists()
    assert Path(written["learning_json_path"]).exists()
    assert Path(written["learning_markdown_path"]).exists()
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert "Dave Daily Run" in markdown
    assert "Best scored slots" in markdown
    assert "Generated content ideas" in markdown
    assert "Approval queue" in markdown
    assert "Publish queue" in markdown
    assert "Meta dry-run payloads" in markdown
    assert "Reel / video edit plans" in markdown
    assert "Learning summary" in markdown


def test_write_dave_daily_run_generates_reel_preview_and_attaches_it_to_approval_cards(tmp_path):
    plan = build_dave_daily_plan(MARKET, DRIVE, analytics=ANALYTICS, remaining_usable_assets=2, recent_performance="weak")
    source = tmp_path / "source.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))
    plan["approval_cards"][0]["local_asset_path"] = str(source)
    plan["approval_cards"][0].pop("preview_image_path", None)
    plan["approval_cards"][0].pop("preview_video_path", None)

    written = write_dave_daily_run(plan, tmp_path / "run")

    assert Path(written["reel_execution_json_path"]).exists()
    assert Path(written["reel_execution_markdown_path"]).exists()
    cards = json.loads(Path(written["approval_json_path"]).read_text(encoding="utf-8"))
    assert Path(cards[0]["preview_video_path"]).exists()
    assert cards[0]["preview_video_path"].endswith(".mp4")


def test_write_dave_daily_run_persists_approval_records_in_sqlite(tmp_path):
    plan = build_dave_daily_plan(MARKET, DRIVE, analytics=ANALYTICS, remaining_usable_assets=2, recent_performance="weak")
    db_path = tmp_path / "workflow.sqlite"

    written = write_dave_daily_run(plan, tmp_path / "run", workflow_db_path=db_path)

    cards = json.loads(Path(written["approval_json_path"]).read_text(encoding="utf-8"))
    assert cards[0]["workflow_id"]
    conn = sqlite3.connect(db_path)
    row = conn.execute("select asset_name, status from approval_records where workflow_id = ?", (cards[0]["workflow_id"],)).fetchone()
    assert row == (cards[0]["asset_name"], "needs_approval")
