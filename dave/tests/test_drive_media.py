from pathlib import Path

from trulyblue_os.drive_media import attach_local_media, media_cache_path
from trulyblue_os.media_prep import get_image_size, write_test_image


ASSET = {
    "id": "drive-image-1",
    "name": "Kids Blue Light Glasses.png",
    "mime_type": "image/png",
    "media_kind": "image",
}


def test_media_cache_path_uses_drive_id_and_safe_extension(tmp_path):
    path = media_cache_path(ASSET, tmp_path)

    assert path == tmp_path / "drive-image-1.png"


def test_attach_local_media_downloads_image_and_adds_source_path(tmp_path):
    def fake_download(file_id, output_path):
        assert file_id == "drive-image-1"
        write_test_image(output_path, size=(600, 400), color=(20, 80, 180))
        return output_path

    enriched = attach_local_media(ASSET, tmp_path, downloader=fake_download)

    assert enriched["source_image_path"] == str(tmp_path / "drive-image-1.png")
    assert get_image_size(enriched["source_image_path"]) == (600, 400)


def test_attach_local_media_skips_non_image_assets(tmp_path):
    video = dict(ASSET, media_kind="video", mime_type="video/mp4")

    enriched = attach_local_media(video, tmp_path, downloader=lambda *_: None)

    assert "source_image_path" not in enriched
