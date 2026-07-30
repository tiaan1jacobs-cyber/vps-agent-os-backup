from datetime import datetime, timezone

from trulyblue_os.dave_schedule_recommender import recommend_schedule


def test_recommender_returns_next_local_slot():
    result = recommend_schedule(
        slot_strategy={"slots": [{"slot": "evening_main_post", "recommended_time": "12:15", "strategy_source": "composio_instagram_analytics"}]},
        index=0,
        now=datetime(2026, 7, 13, 8, 0, tzinfo=timezone.utc),
    )
    assert result["recommended_scheduled_for"]
    assert result["recommended_time_local"]
    assert result["recommendation_reason"] == "learned_account_window"
