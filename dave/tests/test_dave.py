from trulyblue_os.dave import build_dave_brief, render_dave_markdown


MARKET = {
    "source_count": 4,
    "hook_patterns": {"outdoor_glare": {"matches": 2}},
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


def test_build_dave_brief_combines_market_and_drive_strategy():
    brief = build_dave_brief(MARKET, DRIVE)

    assert brief["marketer_name"] == "Dave"
    assert brief["market_sources_checked"] == 4
    assert brief["drive_assets_seen"] == 153
    assert brief["next_actions"][0].startswith("Build content")
    assert brief["top_campaigns"][0]["asset_name"] == "Sahara.jpg"


def test_render_dave_markdown_is_clear_for_tiaan():
    markdown = render_dave_markdown(build_dave_brief(MARKET, DRIVE))

    assert "# Dave — TrulyBlue Marketing Agent Brief" in markdown
    assert "## What Dave found" in markdown
    assert "## What Dave will make next" in markdown
    assert "Sahara.jpg" in markdown
