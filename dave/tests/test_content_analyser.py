from trulyblue_os.content_analyser import analyse_asset


def test_kids_asset_becomes_parent_screen_time_feed_post():
    asset = {
        "id": "kid1",
        "name": "Kids Blue Light Glasses.png",
        "path": "FBI Trulyblue/KIDS/Kids Blue Light Glasses.png",
        "media_kind": "image",
        "category": "kids_glasses",
        "persona": "concerned_parent",
    }

    decision = analyse_asset(asset)

    assert decision["persona"] == "concerned_parent"
    assert decision["content_format"] == "feed_post"
    assert decision["content_angle"] == "parent_screen_time"
    assert decision["hook_type"] == "parent_empathy"
    assert decision["risk_level"] == "low"
    assert "kids" in decision["reasoning"].lower()


def test_sunglasses_video_becomes_outdoor_reel():
    asset = {
        "id": "sun1",
        "name": "SUNGLASSES BEACH.mp4",
        "path": "FBI Trulyblue/SUNGLASSES/SUNGLASSES BEACH.mp4",
        "media_kind": "video",
        "category": "sunglasses",
        "persona": "sun_outdoor",
    }

    decision = analyse_asset(asset)

    assert decision["persona"] == "sun_outdoor"
    assert decision["content_format"] == "reel"
    assert decision["content_angle"] == "outdoor_glare"
    assert decision["hook_type"] == "visual_identity"
    assert decision["risk_level"] == "low"


def test_accessory_asset_becomes_eyewear_care_story():
    asset = {
        "id": "wipe1",
        "name": "LENS WIPES 30 PACK.jpg",
        "path": "FBI Trulyblue/ACCESSORIES/LENS WIPES 30 PACK.jpg",
        "media_kind": "image",
        "category": "accessory",
        "persona": "style_first",
    }

    decision = analyse_asset(asset)

    assert decision["persona"] == "style_first"
    assert decision["content_format"] == "story"
    assert decision["content_angle"] == "eyewear_care"
    assert decision["hook_type"] == "pain_statement"
    assert decision["risk_level"] == "low"


def test_unknown_reference_asset_is_high_risk_reference_only():
    asset = {
        "id": "doc1",
        "name": "README.md",
        "path": "TrulyBlue/README.md",
        "media_kind": "other",
        "category": "unknown",
        "persona": "screen_heavy_pro",
    }

    decision = analyse_asset(asset)

    assert decision["content_format"] == "reference_only"
    assert decision["risk_level"] == "high"
