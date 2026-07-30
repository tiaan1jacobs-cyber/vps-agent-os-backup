import sqlite3

from trulyblue_os.asset_intelligence import asset_fingerprint, refresh_asset_intelligence, load_intelligence_assets
from trulyblue_os.db import init_db


def _item(**overrides):
    item = {
        "id": "drive-1",
        "name": "Lifestyle Reel.mp4",
        "mimeType": "video/mp4",
        "modifiedTime": "2026-07-12T00:00:00Z",
        "size": "123",
        "path": "FBI Trulyblue/POSTERS/LIFESTYLE/Lifestyle Reel.mp4",
        "webViewLink": "https://drive.google.com/file/d/drive-1/view",
    }
    item.update(overrides)
    return item


def test_asset_fingerprint_is_stable_and_changes_when_source_changes():
    assert asset_fingerprint(_item()) == asset_fingerprint(_item())
    assert asset_fingerprint(_item(size="999")) != asset_fingerprint(_item())


def test_refresh_asset_intelligence_reuses_unchanged_records():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    first = refresh_asset_intelligence(conn, [_item()])
    second = refresh_asset_intelligence(conn, [_item()])
    assert first["changed"] == 1
    assert second["changed"] == 0
    assert second["reused"] == 1
    assets = load_intelligence_assets(conn)
    assert assets[0]["content_role"] == "instagram_content"
    assert "reel_cover_frame" in assets[0]["edit_capabilities"]


def test_refresh_reclassifies_only_changed_asset():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    refresh_asset_intelligence(conn, [_item()])
    result = refresh_asset_intelligence(conn, [_item(), _item(id="drive-2", name="Catalog Front.jpg", path="FBI Trulyblue/SUNGLASSES/Catalog Front.jpg", mimeType="image/jpeg")])
    assert result["changed"] == 1
    assert result["reused"] == 1
    roles = {item["asset_id"]: item["content_role"] for item in load_intelligence_assets(conn)}
    assert roles["drive-2"] in {"product_only", "product_candidate"}
