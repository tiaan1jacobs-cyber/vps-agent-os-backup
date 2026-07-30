from pathlib import Path

from trulyblue_os.dave_meta import (
    build_meta_publish_payloads,
    render_meta_publish_markdown,
    simulate_meta_publish,
    write_meta_publish_payloads,
)


PUBLISH_QUEUE = [
    {
        "asset_name": "SaharaSide.jpg",
        "workflow_id": "wf-123",
        "platform": "instagram",
        "publish_mode": "dry_run",
        "posting_window": "18:00",
        "post_type": "feed_or_story",
        "media_path": "/tmp/sahara-reel.mp4",
        "payload": {
            "caption": "Bright day out? Let your frames do more.\n\nOutdoor glare post.\n\nChoose your sunny-day pair.\n\n#TrulyBlue #Sunglasses",
            "cover_text": "SUN READY",
            "generation_mode": "existing_asset",
            "media_path": "/tmp/sahara-reel.mp4",
            "source_image_path": "/tmp/sahara-feed.jpg",
        },
    }
]


def test_build_meta_publish_payloads_creates_graph_style_payload():
    payloads = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345")

    assert payloads[0]["ig_user_id"] == "12345"
    assert payloads[0]["publish_state"] == "dry_run"
    assert payloads[0]["endpoint"] == "/12345/media"
    assert payloads[0]["publish_endpoint"] == "/12345/media_publish"
    assert payloads[0]["workflow_id"] == "wf-123"
    assert payloads[0]["body"]["caption"].startswith("Bright day out?")
    assert payloads[0]["body"]["media_path"] == "/tmp/sahara-reel.mp4"


def test_simulate_meta_publish_returns_posted_for_live_payload():
    payload = build_meta_publish_payloads([{**PUBLISH_QUEUE[0], "publish_mode": "live"}], ig_user_id="12345")[0]

    result = simulate_meta_publish(payload)

    assert result["status"] == "posted"
    assert result["remote_post_id"].startswith("meta-sim-")


def test_simulate_meta_publish_returns_failed_for_missing_caption():
    payload = build_meta_publish_payloads([{**PUBLISH_QUEUE[0], "publish_mode": "live", "payload": {**PUBLISH_QUEUE[0]["payload"], "caption": ""}}], ig_user_id="12345")[0]

    result = simulate_meta_publish(payload)

    assert result["status"] == "failed"
    assert "caption" in result["error"].lower()


def test_render_meta_publish_markdown_is_readable():
    markdown = render_meta_publish_markdown(build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345"))

    assert "# Dave Meta Publish Payloads" in markdown
    assert "/12345/media" in markdown
    assert "SaharaSide.jpg" in markdown
    assert "wf-123" in markdown


def test_write_meta_publish_payloads_creates_json_and_markdown(tmp_path):
    written = write_meta_publish_payloads(build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345"), tmp_path)

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    assert "Dave Meta Publish Payloads" in Path(written["markdown_path"]).read_text(encoding="utf-8")
