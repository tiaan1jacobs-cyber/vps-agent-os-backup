import json
from pathlib import Path

from trulyblue_os.dave_content_picker_worker import (
    SELECTION_RULES,
    _load_asset_pool,
    build_content_picker_summary,
    write_content_picker_files,
)


MARKET = {
    "run_id": "research-1",
    "content_picker_input": {
        "priority_formats": ["short_reel"],
        "priority_angles": ["outdoor_glare", "style_lifestyle"],
        "cta_direction": ["shop_pair", "learn_more"],
        "editing_moves": ["cut_into_short_clips"],
        "evidence_strength": "high",
    },
    "content_recommendations": [
        "Use sunny outdoor/glare angles for sunglasses assets.",
        "Prioritize short Reels with fast first-second hooks.",
    ],
}


def _asset(name, category="sunglasses", score=60, **overrides):
    base = {
        "asset_id": name,
        "asset_name": name,
        "category": category,
        "persona": "sun_outdoor" if category == "sunglasses" else "style_first",
        "score": score,
        "recommended_format": "reel" if name.endswith(".mp4") else "feed_or_story",
        "content_pillar": "outdoor glare and style",
        "content_angle": "outdoor_glare" if category == "sunglasses" else "eyewear_care",
        "cta_direction": "Invite shoppers to choose a pair for bright outdoor days.",
        "mood_music_direction": "sunny outdoor",
    }
    base.update(overrides)
    return base


def test_build_content_picker_summary_prioritises_market_matched_assets():
    pool = [_asset("SaharaVideo.mp4", recommended_format="reel", content_angle="outdoor_glare"),
            _asset("LensWipes.jpg", category="accessory", content_angle="eyewear_care")]

    summary = build_content_picker_summary(MARKET, {}, limit=2, asset_pool=pool, diagnostics={"total_seen": 2, "lifestyle_count": 0, "lifestyle_gap": True})

    assert summary["asset_pool_count"] == 2
    assert summary["chosen_assets"][0]["asset_name"] == "SaharaVideo.mp4"
    assert summary["chosen_assets"][0]["picker_score"] > summary["chosen_assets"][1]["picker_score"]
    assert "matches priority angle outdoor_glare" in summary["chosen_assets"][0]["picker_reasons"]
    assert "fits priority short-form reel direction" in summary["chosen_assets"][0]["picker_reasons"]
    assert summary["chosen_assets"][0]["next_step"] == "send_to_edit_planner"
    assert any("near-duplicate" in r for r in summary["selection_rules"])
    assert any("lifestyle" in r.lower() for r in summary["selection_rules"])
    assert "lifestyle_gap" in summary and summary["lifestyle_gap"] is True


def test_build_content_picker_summary_prefers_lifestyle_assets():
    pool = [
        _asset("Arctic.jpg"),
        _asset("Ash.jpg"),
        _asset("LifestyleModelReel.mp4", is_lifestyle=True, recommended_format="reel"),
    ]

    summary = build_content_picker_summary(MARKET, {}, limit=3, asset_pool=pool, diagnostics={"total_seen": 3, "lifestyle_count": 1, "lifestyle_gap": False})

    assert summary["chosen_assets"][0]["asset_name"] == "LifestyleModelReel.mp4"
    assert "lifestyle" in " ".join(summary["chosen_assets"][0]["picker_reasons"]).lower()


def test_build_content_picker_summary_records_lifestyle_gap_when_pool_has_none():
    pool = [_asset("Arctic.jpg"), _asset("Ash.jpg"), _asset("Auburn.jpg")]

    summary = build_content_picker_summary(MARKET, {}, limit=2, asset_pool=pool, diagnostics={"total_seen": 3, "lifestyle_count": 0, "lifestyle_gap": True})

    assert summary["lifestyle_gap"] is True
    assert summary["lifestyle_pool_count"] == 0
    assert len(summary["lifestyle_gap_next_steps"]) >= 2
    assert any("lifestyle" in warning.lower() for warning in summary["warnings"])


def test_build_content_picker_summary_diversifies_near_duplicate_product_assets():
    pool = [
        _asset("SaharaSide.jpg", score=80),
        _asset("Sahara.jpg", score=79),
        _asset("Phantom.jpg", score=78),
    ]

    summary = build_content_picker_summary(MARKET, {}, limit=2, asset_pool=pool, diagnostics={"total_seen": 3, "lifestyle_count": 0, "lifestyle_gap": True})
    names = [asset["asset_name"] for asset in summary["chosen_assets"]]

    assert "SaharaSide.jpg" in names
    assert "Sahara.jpg" not in names
    assert "Phantom.jpg" in names
    assert any("avoids repeating product family sahara" in reason for reason in summary["chosen_assets"][0]["picker_reasons"])


def test_build_content_picker_summary_uses_learning_feedback_to_boost_and_avoid_assets():
    market = {
        **MARKET,
        "learning_worker_summary": {
            "owner_feedback_summary": {
                "approved_angles": ["eyewear_care"],
                "rejected_assets": ["Ash.jpg"],
                "rejection_lessons": ["Ash.jpg: Too many similar sunglasses product shots in one batch."],
            },
            "next_run_guidance": ["Avoid rejected pattern next run: too many similar sunglasses product shots."],
        },
    }
    pool = [
        _asset("Ash.jpg", score=95, content_angle="outdoor_glare"),
        _asset("LensWipes.jpg", category="accessory", score=60, content_angle="eyewear_care"),
        _asset("Arctic.jpg", score=70, content_angle="outdoor_glare"),
    ]

    summary = build_content_picker_summary(market, {}, limit=2, asset_pool=pool, diagnostics={"total_seen": 3, "lifestyle_count": 0, "lifestyle_gap": True})
    names = [asset["asset_name"] for asset in summary["chosen_assets"]]

    assert names[0] == "LensWipes.jpg"
    assert "Ash.jpg" not in names
    assert any("owner approved angle eyewear_care" in reason for reason in summary["chosen_assets"][0]["picker_reasons"])
    assert any("Ash.jpg" in warning for warning in summary["warnings"])


def test_load_asset_pool_reads_local_manifest_when_present(tmp_path, monkeypatch):
    manifest_dir = tmp_path / "data" / "drive_cache"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "fbi_trulyblue_manifest.json").write_text(json.dumps([
        {"id": "local-x", "name": "LifestyleModelReel.mp4", "mimeType": "video/mp4", "path": "TRULYGROUP/lifestyle/LifestyleModelReel.mp4", "local_path": "/tmp/LifestyleModelReel.mp4"},
        {"id": "local-y", "name": "Arctic.jpg", "mimeType": "image/jpeg", "path": "TRULYGROUP/sunglasses/Arctic.jpg", "local_path": "/tmp/Arctic.jpg"},
        {"id": "local-z", "name": "Random.pdf", "mimeType": "application/pdf", "path": "TRULYGROUP/sunglasses/Random.pdf", "local_path": "/tmp/Random.pdf"},
    ]), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    pool, diagnostics = _load_asset_pool(repo_root=tmp_path)

    names = {asset["asset_name"] for asset in pool}
    assert "Arctic.jpg" in names
    assert "LifestyleModelReel.mp4" in names
    assert "Random.pdf" not in names
    assert diagnostics["total_seen"] == 2
    assert diagnostics["lifestyle_count"] == 1
    assert diagnostics["lifestyle_gap"] is False


def test_load_asset_pool_merges_full_brief_and_local_manifest_with_exact_paths(tmp_path):
    research_dir = tmp_path / "reports" / "research" / "latest"
    research_dir.mkdir(parents=True)
    (research_dir / "research_brief.json").write_text(json.dumps({
        "best_opportunities": [{"asset_id": "drive-sun", "asset_name": "SaharaSide.jpg", "category": "sunglasses", "score": 80}],
        "asset_quality_notes": [
            {"asset_id": "drive-model", "asset_name": "LifestyleModel.jpg", "category": "lifestyle_style", "score": 20}
        ],
    }), encoding="utf-8")
    manifest_dir = tmp_path / "data" / "drive_cache"
    manifest_dir.mkdir(parents=True)
    local_path = tmp_path / "media" / "SaharaSide.jpg"
    local_path.parent.mkdir()
    local_path.write_bytes(b"image")
    (manifest_dir / "fbi_trulyblue_manifest.json").write_text(json.dumps([
        {"id": "local-sahara", "name": "SaharaSide.jpg", "mimeType": "image/jpeg", "path": "TRULYGROUP/sunglasses/SaharaSide.jpg", "local_path": str(local_path)},
        {"id": "local-model", "name": "LifestyleModel.jpg", "mimeType": "image/jpeg", "path": "TRULYGROUP/lifestyle/LifestyleModel.jpg", "local_path": "/tmp/LifestyleModel.jpg"},
    ]), encoding="utf-8")

    pool, diagnostics = _load_asset_pool(repo_root=tmp_path)
    by_name = {item["asset_name"]: item for item in pool}

    assert set(by_name) == {"SaharaSide.jpg", "LifestyleModel.jpg"}
    assert by_name["SaharaSide.jpg"]["local_path"] == str(local_path)
    assert diagnostics["total_seen"] == 2
    assert diagnostics["lifestyle_count"] == 1
    assert diagnostics["lifestyle_gap"] is False


def test_picker_prefers_lifestyle_from_full_pool_even_when_flat_assets_score_higher():
    pool = [
        _asset("FlatSunglasses.jpg", score=100),
        _asset("LifestyleModel.jpg", category="lifestyle_style", score=20, is_lifestyle=True, content_angle="style_identity"),
    ]
    summary = build_content_picker_summary(MARKET, {}, limit=1, asset_pool=pool, diagnostics={"total_seen": 2, "lifestyle_count": 1, "lifestyle_gap": False})
    assert summary["chosen_assets"][0]["asset_name"] == "LifestyleModel.jpg"
    assert "lifestyle" in " ".join(summary["chosen_assets"][0]["picker_reasons"]).lower()


def test_picker_excludes_remote_only_assets_when_loading_repository_pool(tmp_path):
    manifest_dir = tmp_path / "data" / "drive_cache"
    manifest_dir.mkdir(parents=True)
    local_path = tmp_path / "real.jpg"
    local_path.write_bytes(b"image")
    (manifest_dir / "fbi_trulyblue_manifest.json").write_text(json.dumps([
        {"id": "local-real", "name": "Real.jpg", "mimeType": "image/jpeg", "local_path": str(local_path)},
    ]), encoding="utf-8")
    research_dir = tmp_path / "reports" / "research" / "latest"
    research_dir.mkdir(parents=True)
    (research_dir / "research_brief.json").write_text(json.dumps({
        "best_opportunities": [{"asset_id": "remote", "asset_name": "RemoteOnly.jpg", "category": "sunglasses", "score": 100}],
    }), encoding="utf-8")
    market = {**MARKET, "content_picker_input": {**MARKET["content_picker_input"], "priority_angles": []}}

    summary = build_content_picker_summary(market, {}, limit=2, repo_root=tmp_path)

    assert [item["asset_name"] for item in summary["chosen_assets"]] == ["Real.jpg"]
    assert summary["remote_only_count"] == 1
    assert any("remote-only" in warning for warning in summary["warnings"])


def test_write_content_picker_files_creates_json_and_markdown(tmp_path):
    pool = [_asset("SaharaVideo.mp4", recommended_format="reel")]
    summary = build_content_picker_summary(MARKET, {}, limit=2, asset_pool=pool, diagnostics={"total_seen": 1, "lifestyle_count": 0, "lifestyle_gap": True})

    written = write_content_picker_files(summary, tmp_path / "reports" / "content_picker" / "latest")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    payload = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert payload["chosen_assets"][0]["asset_name"] == "SaharaVideo.mp4"
    assert "Dave Content Picker" in markdown
    assert "SaharaVideo.mp4" in markdown
    assert "Lifestyle gap" in markdown


def test_selection_rules_include_lifestyle_preference():
    joined = " ".join(SELECTION_RULES)
    assert "lifestyle" in joined.lower()
    assert "full asset pool" in joined.lower()
