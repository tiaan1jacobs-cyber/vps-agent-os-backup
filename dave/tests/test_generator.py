import json
from pathlib import Path

from trulyblue_os.generator import make_review_pack
from trulyblue_os.media_prep import get_image_size, write_test_image


ASSET = {
    "id": "kid1",
    "name": "Kids Blue Light Glasses.png",
    "path": "FBI Trulyblue/KIDS/Kids Blue Light Glasses.png",
    "media_kind": "image",
    "category": "kids_glasses",
    "persona": "concerned_parent",
    "drive_url": "https://drive.google.com/file/d/kid1/view",
}


def test_make_review_pack_creates_review_files(tmp_path):
    pack = make_review_pack(ASSET, tmp_path, post_id="TB-TEST-001")

    pack_dir = tmp_path / "TB-TEST-001"
    assert pack["post_id"] == "TB-TEST-001"
    assert pack["status"] == "review"
    assert pack["quality_report"]["passed"] is True
    assert pack_dir.exists()
    assert (pack_dir / "post.json").exists()
    assert (pack_dir / "caption.txt").read_text(encoding="utf-8")
    assert (pack_dir / "hashtags.txt").read_text(encoding="utf-8").startswith("#")
    assert (pack_dir / "asset_link.txt").read_text(encoding="utf-8") == ASSET["drive_url"]
    assert "Kids glasses" in (pack_dir / "reasoning.txt").read_text(encoding="utf-8")

    saved = json.loads((pack_dir / "post.json").read_text(encoding="utf-8"))
    assert saved["post_id"] == "TB-TEST-001"
    assert saved["asset"]["id"] == "kid1"
    assert saved["decision"]["persona"] == "concerned_parent"
    assert saved["post"]["cta"]


def test_make_review_pack_prepares_media_when_local_source_exists(tmp_path):
    source = tmp_path / "source.jpg"
    write_test_image(source, size=(900, 600), color=(10, 60, 160))
    asset = dict(ASSET, source_image_path=str(source))

    pack = make_review_pack(asset, tmp_path / "review", post_id="TB-TEST-MEDIA")

    media = pack["media"]
    assert media["status"] == "prepared"
    assert get_image_size(media["feed_4x5"]) == (1080, 1350)
    assert get_image_size(media["story_9x16"]) == (1080, 1920)
    assert get_image_size(media["square_1x1"]) == (1080, 1080)
    assert get_image_size(media["cover_9x16"]) == (1080, 1920)
