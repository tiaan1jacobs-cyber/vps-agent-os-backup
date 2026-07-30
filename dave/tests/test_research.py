import json

from trulyblue_os.research import ASSET_ANALYSER_PROMPT, build_research_brief, render_research_markdown, top_opportunities, write_research_brief_files


ASSETS = [
    {
        "id": "kids1",
        "name": "Kids Blue Light Glasses.jpg",
        "media_kind": "image",
        "category": "kids_glasses",
        "persona": "concerned_parent",
        "format_fit": "feed_or_story",
        "drive_url": "https://drive/kids1",
    },
    {
        "id": "sun1",
        "name": "Sunglasses Beach Reel.mp4",
        "media_kind": "video",
        "category": "sunglasses",
        "persona": "sun_outdoor",
        "format_fit": "reel",
        "drive_url": "https://drive/sun1",
    },
    {
        "id": "wipe1",
        "name": "Lens Wipes 30 Pack.jpg",
        "media_kind": "image",
        "category": "accessory",
        "persona": "style_first",
        "format_fit": "feed_or_story",
        "drive_url": "https://drive/wipe1",
    },
]


def test_build_research_brief_creates_strategy_sections():
    brief = build_research_brief(ASSETS)

    assert brief["brand"] == "TrulyBlue"
    assert brief["worker_name"] == "source_asset_analyser"
    assert brief["asset_analyser_prompt"].startswith("You are Dave's Source/asset analyser")
    assert ASSET_ANALYSER_PROMPT.startswith("You are Dave's Source/asset analyser")
    assert brief["competitors_to_watch"]
    assert brief["hook_patterns"]
    assert brief["content_pillars"]
    assert brief["music_mood_directions"]
    assert brief["asset_quality_notes"]
    assert brief["automation_notes"]["approval_required_before_posting"] is True


def test_top_opportunities_prioritises_video_and_parent_screen_time():
    opportunities = top_opportunities(ASSETS, limit=2)

    assert opportunities[0]["asset_id"] == "sun1"
    assert opportunities[0]["recommended_format"] == "reel"
    assert opportunities[0]["score_reasons"]
    assert opportunities[1]["asset_id"] == "kids1"
    assert opportunities[1]["content_angle"] == "parent_screen_time"
    assert opportunities[1]["cta_direction"]


def test_top_opportunities_diversifies_near_duplicate_product_families():
    assets = [
        {"id": "sahara-side", "name": "SaharaSide.jpg", "media_kind": "image", "category": "sunglasses", "persona": "sun_outdoor", "format_fit": "feed_or_story", "drive_url": "https://drive/sahara-side"},
        {"id": "sahara-front", "name": "Sahara.jpg", "media_kind": "image", "category": "sunglasses", "persona": "sun_outdoor", "format_fit": "feed_or_story", "drive_url": "https://drive/sahara-front"},
        {"id": "phantom", "name": "Phantom.jpg", "media_kind": "image", "category": "sunglasses", "persona": "sun_outdoor", "format_fit": "feed_or_story", "drive_url": "https://drive/phantom"},
        {"id": "kids", "name": "Kids Blue Light Glasses.jpg", "media_kind": "image", "category": "kids_glasses", "persona": "concerned_parent", "format_fit": "feed_or_story", "drive_url": "https://drive/kids"},
        {"id": "wipe", "name": "Lens Wipes 30 Pack.jpg", "media_kind": "image", "category": "accessory", "persona": "style_first", "format_fit": "feed_or_story", "drive_url": "https://drive/wipe"},
    ]

    opportunities = top_opportunities(assets, limit=4)
    names = [item["asset_name"] for item in opportunities]

    assert not {"SaharaSide.jpg", "Sahara.jpg"}.issubset(names)
    assert "Phantom.jpg" in names
    assert "Kids Blue Light Glasses.jpg" in names
    assert "Lens Wipes 30 Pack.jpg" in names
    assert all(item["family_key"] for item in opportunities)
    assert all(item["score_reasons"] for item in opportunities)


def test_research_markdown_is_human_readable():
    markdown = render_research_markdown(build_research_brief(ASSETS))

    assert "# TrulyBlue Source/Asset Analysis Brief" in markdown
    assert "## Source/asset analyser prompt" in markdown
    assert "## Asset quality notes" in markdown
    assert "## Best content opportunities" in markdown
    assert "Sunglasses Beach Reel.mp4" in markdown
    assert "## Mood and music direction" in markdown


def test_write_research_brief_files_outputs_json_and_markdown(tmp_path):
    result = write_research_brief_files(build_research_brief(ASSETS), tmp_path)

    assert result["json_path"].endswith("research_brief.json")
    assert result["markdown_path"].endswith("research_brief.md")
    loaded = json.loads((tmp_path / "research_brief.json").read_text(encoding="utf-8"))
    assert loaded["brand"] == "TrulyBlue"
    assert "# TrulyBlue Source/Asset Analysis Brief" in (tmp_path / "research_brief.md").read_text(encoding="utf-8")
