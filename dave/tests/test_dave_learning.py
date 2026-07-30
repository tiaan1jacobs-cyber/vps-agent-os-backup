from pathlib import Path

from trulyblue_os.dave_learning import build_learning_summary, render_learning_markdown, write_learning_report


def test_learning_refresh_expires_stale_marketing_evidence_and_uses_new_information():
    analytics = [
        {"post_id": "old", "posted_at": "2025-01-01T18:00:00+00:00", "engagement_rate": 0.90, "saves": 100, "post_type": "reel", "content_angle": "old_angle", "hook_family": "old_hook"},
        {"post_id": "new", "posted_at": "2026-07-09T12:30:00+00:00", "engagement_rate": 0.05, "saves": 2, "post_type": "story", "content_angle": "new_angle", "hook_family": "new_hook"},
    ]

    summary = build_learning_summary(analytics, as_of="2026-07-10T00:00:00+00:00", max_age_days=90)

    assert summary["best_angle"] == "new_angle"
    assert summary["best_format"] == "story"
    assert summary["freshness"]["active_evidence_count"] == 1
    assert summary["freshness"]["expired_evidence_count"] == 1
    assert summary["learning_mode"] == "rolling_refresh"


ANALYTICS = [
    {"post_id": "sun-001", "posted_at": "2026-07-01T18:00:00+02:00", "engagement_rate": 0.08, "saves": 5, "post_type": "reel", "content_angle": "outdoor_glare", "hook_family": "bright_day", "asset_name": "SaharaSide.jpg"},
    {"post_id": "sun-002", "posted_at": "2026-07-01T09:00:00+02:00", "engagement_rate": 0.02, "saves": 1, "post_type": "feed_post", "content_angle": "outdoor_glare", "hook_family": "bright_day", "asset_name": "OldGraphic.jpg"},
    {"post_id": "care-001", "posted_at": "2026-07-01T12:30:00+02:00", "engagement_rate": 0.05, "saves": 3, "post_type": "story", "content_angle": "screen_comfort", "hook_family": "screen_relief", "asset_name": "BlueLite.jpg"},
]


def test_build_learning_summary_finds_best_time_and_format_and_next_changes():
    summary = build_learning_summary(ANALYTICS)

    assert summary["best_posting_window"] == "18:00"
    assert summary["best_format"] == "reel"
    assert summary["best_angle"] == "outdoor_glare"
    assert summary["next_changes"]
    assert "18:00" in summary["next_changes"][0]



def test_render_learning_markdown_is_readable():
    markdown = render_learning_markdown(build_learning_summary(ANALYTICS))

    assert "# Dave Learning Report" in markdown
    assert "18:00" in markdown
    assert "outdoor_glare" in markdown



def test_write_learning_report_creates_json_and_markdown(tmp_path):
    written = write_learning_report(build_learning_summary(ANALYTICS), tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "Dave Learning Report" in Path(written["markdown_path"]).read_text(encoding="utf-8")
