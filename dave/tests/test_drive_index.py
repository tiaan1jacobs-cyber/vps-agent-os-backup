from trulyblue_os.assets import classify_asset, build_assets_from_manifest, summarize_assets


def test_classify_kids_image_for_parent_persona():
    item = {
        "id": "kid1",
        "name": "Kids Blue Light Glasses.png",
        "mimeType": "image/png",
        "path": "FBI Trulyblue/KIDS/Kids Blue Light Glasses.png",
        "webViewLink": "https://drive.google.com/file/d/kid1/view",
    }

    asset = classify_asset(item)

    assert asset["media_kind"] == "image"
    assert asset["persona"] == "concerned_parent"
    assert asset["category"] == "kids_glasses"
    assert asset["postable"] is True


def test_classify_video_as_reel_candidate():
    item = {
        "id": "vid1",
        "name": "Oct 4.mp4",
        "mimeType": "video/mp4",
        "path": "FBI Trulyblue/Oct 4.mp4",
        "webViewLink": "https://drive.google.com/file/d/vid1/view",
    }

    asset = classify_asset(item)

    assert asset["media_kind"] == "video"
    assert asset["format_fit"] == "reel"
    assert asset["postable"] is True


def test_build_assets_filters_non_media_and_summarizes():
    manifest = [
        {"id": "1", "name": "CLASSIC BLACK.jpg", "mimeType": "image/jpeg", "path": "CLASSIC RANGE/CLASSIC BLACK.jpg"},
        {"id": "2", "name": "README.md", "mimeType": "text/markdown", "path": "README.md"},
        {"id": "3", "name": "KIDS DEMO.mp4", "mimeType": "video/mp4", "path": "KIDS/KIDS DEMO.mp4"},
    ]

    assets = build_assets_from_manifest(manifest)
    summary = summarize_assets(assets)

    assert [a["id"] for a in assets] == ["1", "3"]
    assert summary["total_postable"] == 2
    assert summary["by_media_kind"] == {"image": 1, "video": 1}
    assert summary["by_persona"]["screen_heavy_pro"] == 1
    assert summary["by_persona"]["concerned_parent"] == 1
