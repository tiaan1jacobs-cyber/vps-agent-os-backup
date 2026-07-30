from trulyblue_os.dave_slot_planner import build_slot_plan


def test_slot_plan_starts_with_story_and_main_post():
    plan = build_slot_plan({"asset_count": 598})
    assert plan["cadence"] == "two_daily_slots"
    assert plan["slots"][0]["slot_id"] == "morning_story"
    assert plan["slots"][1]["slot_id"] == "evening_main"
    assert "story" in plan["slots"][0]["formats"]
    assert "reel" in plan["slots"][1]["formats"]


def test_slot_plan_uses_learned_format_when_it_fits():
    plan = build_slot_plan({"asset_count": 3}, {"best_format": "reel"})
    assert plan["slots"][1]["formats"][0] == "reel"
    assert plan["strategy_source"] == "current_learning_snapshot"
