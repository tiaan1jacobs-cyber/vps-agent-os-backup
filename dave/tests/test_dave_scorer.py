from trulyblue_os.dave_scorer import choose_best_slots, score_opportunities


MARKET = {
    "hook_patterns": {"outdoor_glare": {"matches": 2}, "style_identity": {"matches": 1}},
    "format_patterns": {"short_reel": {"matches": 2}},
    "cta_patterns": {"shop_pair": {"matches": 1}},
}

POSTING = {"recommended_windows": ["18:00", "12:30", "09:00"]}

AI_FALLBACK = {"should_generate_ai_content": True}

OPPORTUNITIES = [
    {
        "asset_name": "SaharaVideo.mp4",
        "category": "sunglasses",
        "content_angle": "outdoor_glare",
        "recommended_format": "reel",
        "cta_direction": "Choose your sunny-day pair.",
        "mood_music_direction": "sunny premium outdoor mood",
    },
    {
        "asset_name": "LensWipes.jpg",
        "category": "accessory",
        "content_angle": "eyewear_care",
        "recommended_format": "story",
        "cta_direction": "Add care essentials.",
        "mood_music_direction": "clean practical mood",
    },
]


def test_score_opportunities_prioritises_reel_and_market_fit():
    scored = score_opportunities(OPPORTUNITIES, MARKET, POSTING, AI_FALLBACK)

    assert scored[0]["asset_name"] == "SaharaVideo.mp4"
    assert scored[0]["score"] > scored[1]["score"]
    assert scored[0]["best_posting_window"] == "18:00"
    assert scored[0]["action"] == "make_with_existing_asset"


def test_score_opportunities_flags_ai_generation_when_assets_are_weak():
    weak = [
        {
            "asset_name": "OldGraphic.jpg",
            "category": "reading_glasses",
            "content_angle": "screen_comfort",
            "recommended_format": "feed_or_story",
            "cta_direction": "Find your pair.",
            "mood_music_direction": "plain",
        }
    ]

    scored = score_opportunities(weak, MARKET, POSTING, AI_FALLBACK)

    assert scored[0]["action"] == "consider_ai_generated_backup"


def test_choose_best_slots_groups_top_assets_into_schedule_windows():
    scored = score_opportunities(OPPORTUNITIES, MARKET, POSTING, AI_FALLBACK)
    slots = choose_best_slots(scored, limit=2)

    assert slots[0]["posting_window"] == "18:00"
    assert slots[0]["asset_name"] == "SaharaVideo.mp4"
