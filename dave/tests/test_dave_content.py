from pathlib import Path

from trulyblue_os.dave_content import generate_content_batch, render_content_card, write_content_batch


MARKET = {
    "market_recommendations": ["Use sunny outdoor/glare angles for sunglasses assets."],
    "ai_content_fallback": {"should_generate_ai_content": True},
}

SCORED = [
    {
        "asset_name": "SaharaVideo.mp4",
        "category": "sunglasses",
        "content_angle": "outdoor_glare",
        "recommended_format": "reel",
        "cta_direction": "Choose your sunny-day pair.",
        "mood_music_direction": "sunny premium outdoor mood",
        "best_posting_window": "18:00",
        "action": "make_with_existing_asset",
        "score": 92,
    },
    {
        "asset_name": "OldGraphic.jpg",
        "category": "reading_glasses",
        "content_angle": "screen_comfort",
        "recommended_format": "feed_or_story",
        "cta_direction": "Find your pair.",
        "mood_music_direction": "plain",
        "best_posting_window": "12:30",
        "action": "consider_ai_generated_backup",
        "score": 60,
    },
]


def test_generate_content_batch_builds_real_copy_from_scored_slots():
    batch = generate_content_batch(SCORED, MARKET, limit=2)

    assert batch[0]["asset_name"] == "SaharaVideo.mp4"
    assert batch[0]["post_type"] == "reel"
    assert batch[0]["posting_window"] == "18:00"
    assert batch[0]["caption"]
    assert batch[0]["hook"]
    assert batch[0]["cta"]


def test_generate_content_batch_marks_ai_backup_when_needed():
    batch = generate_content_batch(SCORED, MARKET, limit=2)

    assert batch[1]["generation_mode"] == "ai_backup_concept"
    assert batch[1]["ai_visual_prompt"]


def test_render_content_card_is_human_readable():
    card = render_content_card(generate_content_batch(SCORED, MARKET, limit=1)[0])

    assert "Dave Content Card" in card
    assert "SaharaVideo.mp4" in card
    assert "Posting window: 18:00" in card


def test_write_content_batch_creates_files(tmp_path):
    batch = generate_content_batch(SCORED, MARKET, limit=2)
    written = write_content_batch(batch, tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "Dave Content Card" in Path(written["markdown_path"]).read_text(encoding="utf-8")
