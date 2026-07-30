from pathlib import Path

from trulyblue_os.media_prep import get_image_size, prepare_image_assets, write_test_image


def test_prepare_image_assets_creates_instagram_sizes(tmp_path):
    source = tmp_path / "source.jpg"
    write_test_image(source, size=(800, 600), color=(20, 80, 180))

    outputs = prepare_image_assets(source, tmp_path / "media", cover_text="SCREEN TIME?")

    assert outputs["status"] == "prepared"
    assert Path(outputs["feed_4x5"]).exists()
    assert Path(outputs["story_9x16"]).exists()
    assert Path(outputs["square_1x1"]).exists()
    assert Path(outputs["cover_9x16"]).exists()
    assert get_image_size(outputs["feed_4x5"]) == (1080, 1350)
    assert get_image_size(outputs["story_9x16"]) == (1080, 1920)
    assert get_image_size(outputs["square_1x1"]) == (1080, 1080)
    assert get_image_size(outputs["cover_9x16"]) == (1080, 1920)


def test_prepare_image_assets_reports_missing_source_without_crashing(tmp_path):
    outputs = prepare_image_assets(tmp_path / "missing.jpg", tmp_path / "media", cover_text="NO IMAGE")

    assert outputs["status"] == "missing_source"
    assert "missing.jpg" in outputs["reason"]
