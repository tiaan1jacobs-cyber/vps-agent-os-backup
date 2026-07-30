import json
from pathlib import Path

from trulyblue_os.dave_autopilot import build_autopilot_plan, run_autopilot


def test_autopilot_plan_refreshes_research_when_due_and_never_enables_live_posting():
    plan = build_autopilot_plan(
        {},
        now="2026-07-10T08:00:00+00:00",
        research_interval_hours=24,
    )

    assert plan["research_due"] is True
    assert plan["publish_mode"] == "dry_run"
    assert plan["live_posting_requires_explicit_approval"] is True
    assert plan["steps"] == [
        "refresh_research",
        "refresh_inventory_and_analytics_before_cycle",
        "run_safe_content_cycle",
        "dry_run_due_scheduled_posts",
        "refresh_learning",
    ]


def test_autopilot_reuses_fresh_research_and_writes_current_state(tmp_path):
    calls = []

    def runner(command, cwd):
        calls.append(command)
        return {"returncode": 0, "stdout": json.dumps({"status": "complete"}), "stderr": ""}

    previous = {
        "last_research_at": "2026-07-10T01:00:00+00:00",
        "last_success_at": "2026-07-10T01:00:00+00:00",
    }
    state_dir = tmp_path / "reports" / "autopilot" / "latest"
    state_dir.mkdir(parents=True)
    (state_dir / "autopilot_state.json").write_text(json.dumps(previous), encoding="utf-8")

    result = run_autopilot(
        tmp_path,
        now="2026-07-10T08:00:00+00:00",
        research_interval_hours=24,
        command_runner=runner,
    )

    assert result["status"] == "complete"
    assert "--no-research" in calls[0]
    assert "--publish-mode" in calls[1]
    assert "live" not in calls[1]
    saved = json.loads((state_dir / "autopilot_state.json").read_text(encoding="utf-8"))
    assert saved["last_success_at"] == "2026-07-10T08:00:00+00:00"
    assert saved["next_run_at"]


def test_autopilot_falls_back_to_cached_research_when_refresh_fails(tmp_path):
    calls = []

    def runner(command, cwd):
        calls.append(command)
        if len(calls) == 1:
            return {"returncode": 1, "stdout": "", "stderr": "research unavailable"}
        return {"returncode": 0, "stdout": json.dumps({"status": "complete"}), "stderr": ""}

    result = run_autopilot(tmp_path, now="2026-07-10T08:00:00+00:00", command_runner=runner)

    assert result["status"] == "complete_with_correction"
    assert "--no-research" in calls[1]
    assert result["corrections"][0]["action"] == "reuse_last_verified_research"
    assert result["publish_mode"] == "dry_run"


def test_autopilot_refreshes_analytics_before_learning(tmp_path):
    """Autopilot collects Instagram analytics and feeds them into the learning worker."""
    calls = []

    def runner(command, cwd):
        calls.append(command)
        return {"returncode": 0, "stdout": json.dumps({"status": "complete"}), "stderr": ""}

    state_dir = tmp_path / "reports" / "autopilot" / "latest"
    state_dir.mkdir(parents=True)
    (state_dir / "autopilot_state.json").write_text(json.dumps({
        "last_research_at": "2026-07-10T01:00:00+00:00",
        "last_success_at": "2026-07-10T01:00:00+00:00",
    }), encoding="utf-8")

    # Pre-write analytics so _refresh_learning_outputs can read them
    analytics_dir = tmp_path / "reports" / "analytics" / "latest"
    analytics_dir.mkdir(parents=True)
    (analytics_dir / "analytics.json").write_text(json.dumps([
        {
            "post_id": "ig-001",
            "posted_at": "2026-07-09T18:00:00+00:00",
            "engagement_rate": 0.08,
            "saves": 5,
            "post_type": "reel",
            "content_angle": "outdoor_glare",
            "hook_family": "bold_claim",
            "asset_name": "SaharaSide.jpg",
        }
    ]), encoding="utf-8")

    result = run_autopilot(
        tmp_path,
        now="2026-07-10T08:00:00+00:00",
        research_interval_hours=24,
        command_runner=runner,
    )

    assert result["status"] == "complete"
    # The plan refreshes inventory and analytics before content selection.
    assert "refresh_inventory_and_analytics_before_cycle" in result["steps"]
    assert result["steps"].index("refresh_inventory_and_analytics_before_cycle") < result["steps"].index("refresh_learning")
    # Analytics state should appear in the result
    assert "analytics_refresh" in result
