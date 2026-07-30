from pathlib import Path

from trulyblue_os.dave_video_exec import execute_reel_plan, write_reel_execution_report
from trulyblue_os.media_prep import write_test_image


def test_execute_reel_plan_turns_image_into_vertical_mp4(tmp_path):
    source = tmp_path / "source.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))
    plan = {
        "asset_name": "source.jpg",
        "source_path": str(source),
        "edit_mode": "concept_reel_from_existing_asset",
        "target_aspect_ratio": "9:16",
        "target_duration_seconds": 3,
        "hook": "Bright day out? Let your frames do more.",
        "cover_text": "SUN READY",
    }

    result = execute_reel_plan(plan, tmp_path / "out")

    assert result["status"] == "rendered"
    assert Path(result["video_path"]).exists()
    assert result["video_path"].endswith(".mp4")



def test_write_reel_execution_report_creates_json(tmp_path):
    result = {
        "asset_name": "source.jpg",
        "status": "rendered",
        "video_path": str(tmp_path / "preview.mp4"),
        "edit_mode": "concept_reel_from_existing_asset",
    }
    Path(result["video_path"]).write_bytes(b"fake")

    written = write_reel_execution_report([result], tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "source.jpg" in Path(written["markdown_path"]).read_text(encoding="utf-8")
