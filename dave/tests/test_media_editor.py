import json
from pathlib import Path

from trulyblue_os.media_editor import (
    apply_image_edits,
    apply_video_edits,
    build_media_edit_plan,
    write_media_edit_report,
)
from trulyblue_os.media_prep import get_image_size, write_test_image


def test_build_media_edit_plan_for_image_includes_enhance_and_crop():
    plan = build_media_edit_plan("Arctic.jpg", "image", angle="outdoor_glare")

    steps = {step["step"] for step in plan["steps"]}
    assert plan["media_kind"] == "image"
    assert "auto_enhance" in steps
    assert "upscale_if_small" in steps
    assert "smart_crop" in steps
    assert "warm_tone" in steps


def test_build_media_edit_plan_for_video_includes_clip():
    plan = build_media_edit_plan("Reel.mp4", "video", is_reel=True)

    steps = {step["step"] for step in plan["steps"]}
    assert plan["media_kind"] == "video"
    assert "clip" in steps
    assert plan["target_duration_seconds"] == 15


def test_apply_image_edits_upscales_and_exports_instagram_sizes(tmp_path):
    source = tmp_path / "Arctic.jpg"
    write_test_image(source, (600, 480), (30, 60, 120))
    plan = build_media_edit_plan("Arctic.jpg", "image", angle="outdoor_glare")

    result = apply_image_edits(source, tmp_path / "media", plan, cover_text="SUN READY")

    assert result["status"] == "edited"
    assert any("upscaled" in step for step in result["applied_steps"])
    assert any("auto-enhanced" in step for step in result["applied_steps"])
    feed = Path(result["feed_4x5"])
    assert feed.exists()
    assert get_image_size(feed) == (1080, 1350)
    # original source must not be modified
    assert get_image_size(source) == (600, 480)


def test_apply_image_edits_missing_source_reports_blocker(tmp_path):
    plan = build_media_edit_plan("Ghost.jpg", "image")

    result = apply_image_edits(tmp_path / "Ghost.jpg", tmp_path / "media", plan)

    assert result["status"] == "missing_source"


def test_apply_video_edits_missing_source_reports_blocker(tmp_path):
    plan = build_media_edit_plan("Ghost.mp4", "video", is_reel=True)

    result = apply_video_edits(tmp_path / "Ghost.mp4", tmp_path / "media", plan)

    assert result["status"] == "missing_source"


def test_write_media_edit_report_saves_plan_and_result(tmp_path):
    plan = build_media_edit_plan("Arctic.jpg", "image")
    result = {"status": "edited", "applied_steps": ["auto-enhanced"]}

    path = write_media_edit_report(tmp_path, plan, result)

    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    assert payload["result"]["status"] == "edited"
    assert payload["edit_plan"]["media_kind"] == "image"
