import json
from pathlib import Path

from trulyblue_os.media_prep import write_test_image
from trulyblue_os.dave_post_prep_worker import build_post_prep_packages, write_post_prep_files


WRITER = {
    "research_run_id": "research-1",
    "drafts": [
        {
            "asset_name": "SaharaSide.jpg",
            "post_type": "story",
            "posting_window": "12:30",
            "generation_mode": "existing_asset",
            "hook": "Bright day out? Let your frames do more.",
            "caption": "SaharaSide.jpg is being used for an outdoor glare post.",
            "cta": "Invite shoppers to choose a pair for bright outdoor days.",
            "hashtags": ["#TrulyBlue", "#Sunglasses"],
            "cover_text": "SUN READY",
            "alt_text": "TrulyBlue asset SaharaSide.jpg prepared for an outdoor glare social post.",
            "reason": "Built from edit plan.",
            "writer_metadata": {
                "source_edit_mode": "story_cover_refresh",
                "music_direction": "sunny, confident, premium outdoor mood",
            },
            "quality_check": {"passed": True, "issues": []},
        }
    ],
}


def test_build_post_prep_packages_prepares_media_and_approval_ready_payload(tmp_path):
    source = tmp_path / "SaharaSide.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))

    summary = build_post_prep_packages(
        WRITER,
        output_dir=tmp_path / "packages",
        local_asset_map={"SaharaSide.jpg": str(source)},
    )

    assert summary["worker_name"] == "post_prep"
    assert summary["package_count"] == 1
    package = summary["packages"][0]
    assert package["asset_name"] == "SaharaSide.jpg"
    assert package["status"] == "ready_for_approval"
    assert package["preview_image_path"]
    assert Path(package["preview_image_path"]).exists()
    assert Path(package["preview_image_path"]).name == "story_9x16.jpg"
    assert Path(package["preview_feed_path"]).name == "feed_4x5.jpg"
    assert Path(package["preview_story_path"]).name == "story_9x16.jpg"
    assert package["approval_payload"]["preview_image_path"] == package["preview_story_path"]
    assert package["local_asset_path"] == str(source)
    assert package["approval_payload"]["hook"] == WRITER["drafts"][0]["hook"]
    assert package["approval_payload"]["cover_text"] == "SUN READY"


def test_write_post_prep_files_creates_json_and_markdown(tmp_path):
    source = tmp_path / "SaharaSide.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))
    summary = build_post_prep_packages(
        WRITER,
        output_dir=tmp_path / "packages",
        local_asset_map={"SaharaSide.jpg": str(source)},
    )

    written = write_post_prep_files(summary, tmp_path / "reports" / "post_prep" / "latest")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    payload = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert payload["packages"][0]["asset_name"] == "SaharaSide.jpg"
    assert "Dave Post Prep Worker" in markdown
    assert "ready_for_approval" in markdown


def test_build_post_prep_packages_rejects_mismatched_local_asset_filename(tmp_path):
    source = tmp_path / "Sahara.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))

    summary = build_post_prep_packages(
        WRITER,
        output_dir=tmp_path / "packages",
        local_asset_map={"SaharaSide.jpg": str(source)},
    )

    package = summary["packages"][0]
    assert package["local_asset_path"] == ""
    assert package["media_outputs"]["status"] == "missing_exact_local_asset"
    assert package["preview_image_path"] == ""
    assert package["approval_payload"]["source_asset_status"] == "missing_exact_local_asset"
