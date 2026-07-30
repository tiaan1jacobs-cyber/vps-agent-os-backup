import sqlite3

from trulyblue_os.db import init_db, upsert_assets, get_asset_counts


def test_upsert_assets_persists_and_counts(tmp_path):
    db_path = tmp_path / "trulyblue.sqlite"
    assets = [
        {
            "id": "img1",
            "name": "Classic.jpg",
            "mime_type": "image/jpeg",
            "drive_url": "https://example.com/img1",
            "path": "CLASSIC/Classic.jpg",
            "media_kind": "image",
            "persona": "screen_heavy_pro",
            "category": "reading_glasses",
            "format_fit": "feed_or_story",
            "postable": True,
        },
        {
            "id": "vid1",
            "name": "Demo.mp4",
            "mime_type": "video/mp4",
            "drive_url": "https://example.com/vid1",
            "path": "VIDEOS/Demo.mp4",
            "media_kind": "video",
            "persona": "style_first",
            "category": "lifestyle_style",
            "format_fit": "reel",
            "postable": True,
        },
    ]

    conn = sqlite3.connect(db_path)
    init_db(conn)
    upsert_assets(conn, assets)

    counts = get_asset_counts(conn)

    assert counts["total_assets"] == 2
    assert counts["by_media_kind"] == {"image": 1, "video": 1}
    assert counts["by_persona"] == {"screen_heavy_pro": 1, "style_first": 1}
