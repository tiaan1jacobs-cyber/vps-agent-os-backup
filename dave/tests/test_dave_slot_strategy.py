from trulyblue_os.dave_slot_strategy import build_slot_strategy


def test_slot_strategy_starts_with_story_and_main_post():
    strategy = build_slot_strategy([], posts_per_day=2)
    assert [slot["slot"] for slot in strategy["slots"]] == ["morning_story", "evening_main_post"]
    assert strategy["strategy_source"] == "fallback_until_account_scan_succeeds"


def test_slot_strategy_uses_measured_format_when_available():
    strategy = build_slot_strategy([
        {"post_type": "carousel", "content_angle": "visual_comfort", "engagement_rate": 0.8},
        {"post_type": "reel", "content_angle": "outdoor_glare", "engagement_rate": 0.2},
    ])
    assert strategy["best_format"] == "carousel"
    assert strategy["best_angle"] == "visual_comfort"
    assert strategy["slots"][1]["format"] == "carousel"
