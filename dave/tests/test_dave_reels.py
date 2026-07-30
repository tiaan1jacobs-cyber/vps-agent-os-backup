from pathlib import Path

from trulyblue_os.dave_reels import build_reel_plans, render_reel_plan_markdown, write_reel_plan_files


CONTENT = [
    {
        "asset_name": "SaharaVideo.mp4",
        "post_type": "reel",
        "posting_window": "18:00",
        "generation_mode": "existing_asset",
        "hook": "Bright day out? Let your frames do more.",
        "caption": "Use this video for an outdoor glare Reel.",
        "cta": "Choose your sunny-day pair.",
        "hashtags": ["#TrulyBlue", "#Sunglasses"],
        "cover_text": "SUN READY",
        "reason": "Strong scored opportunity.",
    },
    {
        "asset_name": "OldGraphic.jpg",
        "post_type": "feed_or_story",
        "posting_window": "12:30",
        "generation_mode": "ai_backup_concept",
        "hook": "Long screen day again?",
        "caption": "Use this as a screen comfort backup concept.",
        "cta": "Find your pair.",
        "hashtags": ["#TrulyBlue", "#BlueLight"],
        "cover_text": "SCREEN RELIEF",
        "ai_visual_prompt": "Create a premium reading glasses scene.",
        "reason": "Weak asset needs AI backup.",
    },
]


def test_build_reel_plans_creates_ffmpeg_plan_for_reels_and_ai_visual_plan_for_backup():
    plans = build_reel_plans(CONTENT)

    assert plans[0]["asset_name"] == "SaharaVideo.mp4"
    assert plans[0]["edit_mode"] == "video_reel_cut"
    assert "ffmpeg -i" in plans[0]["ffmpeg_command"]
    assert plans[0]["target_aspect_ratio"] == "9:16"
    assert plans[1]["edit_mode"] == "ai_generated_reel_concept"
    assert plans[1]["ai_visual_prompt"]


def test_render_reel_plan_markdown_is_readable():
    markdown = render_reel_plan_markdown(build_reel_plans(CONTENT))

    assert "# Dave Reel Plan" in markdown
    assert "SaharaVideo.mp4" in markdown
    assert "9:16" in markdown


def test_write_reel_plan_files_creates_outputs(tmp_path):
    written = write_reel_plan_files(build_reel_plans(CONTENT), tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "Dave Reel Plan" in Path(written["markdown_path"]).read_text(encoding="utf-8")
