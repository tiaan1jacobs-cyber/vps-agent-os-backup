import json
from pathlib import Path

from trulyblue_os.dave_edit_planner_worker import build_edit_plans, write_edit_plan_files


MARKET = {
    "content_picker_input": {
        "editing_moves": ["cut_into_short_clips", "add_on_screen_hook_text", "test_music_led_cuts"],
        "priority_angles": ["outdoor_glare", "style_lifestyle"],
        "priority_formats": ["short_reel"],
    }
}

PICKER = {
    "research_run_id": "research-1",
    "chosen_assets": [
        {
            "asset_id": "a1",
            "asset_name": "SaharaReel.mp4",
            "category": "sunglasses",
            "persona": "sun_outdoor",
            "content_angle": "outdoor_glare",
            "recommended_format": "reel",
            "cta_direction": "Invite shoppers to choose a pair for bright outdoor days.",
            "mood_music_direction": "sunny, confident, premium outdoor mood; bright lifestyle or beach-style music",
            "picker_score": 117,
            "picker_reasons": ["matches priority angle outdoor_glare"],
        },
        {
            "asset_id": "a2",
            "asset_name": "LensWipes.jpg",
            "category": "accessory",
            "persona": "style_first",
            "content_angle": "eyewear_care",
            "recommended_format": "story",
            "cta_direction": "Encourage adding care essentials to the eyewear routine.",
            "mood_music_direction": "quick, practical, clean; snappy simple audio for before/after care shots",
            "picker_score": 79,
            "picker_reasons": ["has clear edit-planner handoff"],
        },
    ],
}


def test_build_edit_plans_creates_strong_reel_and_story_plans_from_picker_output():
    plans = build_edit_plans(PICKER, MARKET, limit=2)

    assert plans["worker_name"] == "edit_planner"
    assert plans["chosen_asset_count"] == 2
    assert plans["edit_plans"][0]["asset_name"] == "SaharaReel.mp4"
    assert plans["edit_plans"][0]["edit_mode"] == "video_reel_cut"
    assert plans["edit_plans"][0]["target_duration_seconds"] == 15
    assert plans["edit_plans"][0]["cover_text"] == "SUN READY"
    assert plans["edit_plans"][0]["hook"]
    assert "add_on_screen_hook_text" in plans["edit_plans"][0]["editing_moves"]
    assert plans["edit_plans"][0]["music_direction"]
    assert plans["edit_plans"][0]["shot_plan"]
    assert plans["edit_plans"][1]["edit_mode"] == "story_cover_refresh"
    assert plans["edit_plans"][1]["target_aspect_ratio"] == "9:16"


def test_write_edit_plan_files_creates_json_and_markdown(tmp_path):
    plans = build_edit_plans(PICKER, MARKET, limit=2)

    written = write_edit_plan_files(plans, tmp_path / "reports" / "edit_planner" / "latest")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    payload = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert payload["edit_plans"][0]["asset_name"] == "SaharaReel.mp4"
    assert "Dave Edit Planner" in markdown
    assert "SaharaReel.mp4" in markdown
