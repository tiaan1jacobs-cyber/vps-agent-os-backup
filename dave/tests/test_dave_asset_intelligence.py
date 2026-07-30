import json

from trulyblue_os.dave_asset_intelligence import refresh_asset_intelligence


def test_asset_intelligence_refreshes_new_assets_and_reuses_unchanged_records(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([
        {"id": "video-1", "name": "Demo.mp4", "mimeType": "video/mp4", "modifiedTime": "1", "size": "10", "path": "POSTERS/Demo.mp4"},
        {"id": "image-1", "name": "Model Lifestyle.jpg", "mimeType": "image/jpeg", "modifiedTime": "1", "size": "10", "path": "POSTERS/LIFESTYLE/Model Lifestyle.jpg"},
        {"id": "product-1", "name": "Classic Black.jpg", "mimeType": "image/jpeg", "modifiedTime": "1", "size": "10", "path": "CLASSIC RANGE/Classic Black.jpg"},
    ]), encoding="utf-8")
    output = tmp_path / "intelligence"

    first = refresh_asset_intelligence(manifest, output)
    second = refresh_asset_intelligence(manifest, output)

    assert first["asset_count"] == 3
    assert first["refreshed_count"] == 3
    assert second["refreshed_count"] == 0
    assert second["reused_count"] == 3
    report = json.loads((output / "asset_intelligence.json").read_text(encoding="utf-8"))
    roles = {item["name"]: item["content_role"] for item in report["assets"]}
    assert roles["Demo.mp4"] == "video_content"
    assert roles["Model Lifestyle.jpg"] == "lifestyle_content"
    assert roles["Classic Black.jpg"] == "product_only"


def test_changed_asset_only_is_reclassified(tmp_path):
    manifest = tmp_path / "manifest.json"
    item = {"id": "one", "name": "Classic Black.jpg", "mimeType": "image/jpeg", "modifiedTime": "1", "size": "10", "path": "CLASSIC RANGE/Classic Black.jpg"}
    manifest.write_text(json.dumps([item]), encoding="utf-8")
    output = tmp_path / "intelligence"
    refresh_asset_intelligence(manifest, output)

    item["modifiedTime"] = "2"
    item["path"] = "POSTERS/LIFESTYLE/Classic Black.jpg"
    manifest.write_text(json.dumps([item]), encoding="utf-8")
    result = refresh_asset_intelligence(manifest, output)

    assert result["refreshed_count"] == 1
    report = json.loads((output / "asset_intelligence.json").read_text(encoding="utf-8"))
    assert report["assets"][0]["content_role"] == "lifestyle_content"
