from pathlib import Path

from trulyblue_os.dave_learning_worker import build_learning_worker_summary, write_learning_worker_files


ANALYTICS = [
    {
        "post_id": "sun-001",
        "posted_at": "2026-07-01T18:00:00+02:00",
        "engagement_rate": 0.08,
        "saves": 5,
        "post_type": "reel",
        "content_angle": "outdoor_glare",
        "hook_family": "bright_day",
        "asset_name": "SaharaSide.jpg",
    },
    {
        "post_id": "care-001",
        "posted_at": "2026-07-01T12:30:00+02:00",
        "engagement_rate": 0.03,
        "saves": 1,
        "post_type": "story",
        "content_angle": "eyewear_care",
        "hook_family": "problem_solution",
        "asset_name": "LensWipes.jpg",
    },
]

EXECUTIONS = [
    {"asset_name": "SaharaSide.jpg", "status": "posted", "remote_post_id": "meta-sim-123", "publish_mode": "live"},
    {"asset_name": "Nebula.jpg", "status": "failed", "error": "Caption is required.", "publish_mode": "live"},
]


def test_build_learning_worker_summary_turns_results_into_next_run_guidance():
    summary = build_learning_worker_summary(ANALYTICS, EXECUTIONS)

    assert summary["worker_name"] == "learning_worker"
    assert summary["learning_summary"]["best_posting_window"] == "18:00"
    assert summary["execution_summary"]["posted_count"] == 1
    assert summary["execution_summary"]["failed_count"] == 1
    assert any("outdoor_glare" in item for item in summary["next_run_guidance"])
    assert any("Caption is required" in item for item in summary["failure_lessons"])


def test_build_learning_worker_summary_learns_real_strategy_from_real_analytics():
    analytics = [
        {
            "post_id": "reel-001",
            "posted_at": "2026-07-08T18:00:00+02:00",
            "engagement_rate": 0.12,
            "saves": 30,
            "post_type": "reel",
            "content_angle": "outdoor_glare",
            "hook_family": "problem_solution",
            "asset_name": "SaharaSide.jpg",
        },
        {
            "post_id": "feed-002",
            "posted_at": "2026-07-08T12:00:00+02:00",
            "engagement_rate": 0.04,
            "saves": 2,
            "post_type": "feed_post",
            "content_angle": "eyewear_care",
            "hook_family": "question",
            "asset_name": "LensWipes.jpg",
        },
    ]
    summary = build_learning_worker_summary(analytics)
    learning = summary["learning_summary"]
    assert learning["best_angle"] != "unknown"
    assert learning["best_format"] != "unknown"
    assert learning["best_posting_window"] != "unknown"
    assert summary["learning_summary"]["sample_size"] == 2


def test_build_learning_worker_summary_refreshes_owner_feedback_instead_of_freezing_old_rules():
    approvals = [
        {"asset_name": "Sahara.jpg", "status": "approved", "content_angle": "outdoor_glare", "updated_at": "2025-01-01T00:00:00+00:00"},
        {"asset_name": "Sahara.jpg", "status": "rejected", "content_angle": "outdoor_glare", "updated_at": "2026-07-09T00:00:00+00:00", "notes": [{"text": "Current creative direction has changed."}]},
    ]

    summary = build_learning_worker_summary([], [], approvals, as_of="2026-07-10T00:00:00+00:00", max_age_days=90)

    assert summary["owner_feedback_summary"]["approved_angles"] == []
    assert summary["owner_feedback_summary"]["rejected_assets"] == ["Sahara.jpg"]
    assert summary["freshness"]["expired_owner_feedback_count"] == 1
    assert summary["learning_policy"] == "rolling_refresh"


def test_build_learning_worker_summary_learns_from_owner_approval_feedback():
    approvals = [
        {
            "asset_name": "Arctic.jpg",
            "status": "approved",
            "post_type": "story",
            "writer_metadata": {"priority_angles": ["outdoor_glare"]},
        },
        {
            "asset_name": "LensWipes.jpg",
            "status": "changes_requested",
            "post_type": "feed_post",
            "writer_metadata": {"priority_angles": ["eyewear_care"]},
            "notes": [{"author": "Tiaan", "text": "Caption feels too generic and the image needs stronger before/after framing."}],
        },
        {
            "asset_name": "Ash.jpg",
            "status": "rejected",
            "post_type": "story",
            "writer_metadata": {"priority_angles": ["outdoor_glare"]},
            "reject_reason": "Too many similar sunglasses product shots in one batch.",
        },
    ]

    summary = build_learning_worker_summary([], [], approvals)

    feedback = summary["owner_feedback_summary"]
    assert feedback["status_counts"]["approved"] == 1
    assert feedback["status_counts"]["changes_requested"] == 1
    assert feedback["status_counts"]["rejected"] == 1
    assert "outdoor_glare" in feedback["approved_angles"]
    assert any("generic" in item.lower() for item in feedback["change_lessons"])
    assert any("similar sunglasses" in item.lower() for item in summary["next_run_guidance"])


def test_write_learning_worker_files_creates_json_and_markdown(tmp_path):
    summary = build_learning_worker_summary(ANALYTICS, EXECUTIONS)
    written = write_learning_worker_files(summary, tmp_path / "learning_worker")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert "Dave Learning Worker" in markdown
    assert "outdoor_glare" in markdown
