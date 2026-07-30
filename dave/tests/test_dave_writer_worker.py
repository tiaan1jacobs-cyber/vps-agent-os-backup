import json
from pathlib import Path

from trulyblue_os.dave_writer_worker import build_writer_drafts, write_writer_files
from trulyblue_os.quality import check_post_quality


MARKET = {
    "content_picker_input": {
        "priority_angles": ["outdoor_glare"],
        "cta_direction": ["shop_pair", "learn_more"],
        "evidence_strength": "high",
    },
    "content_recommendations": [
        "Use sunny outdoor/glare angles for sunglasses assets.",
        "Prioritize short Reels with fast first-second hooks.",
    ],
}

EDIT_PLANNER = {
    "research_run_id": "research-1",
    "edit_plans": [
        {
            "asset_name": "SaharaReel.mp4",
            "category": "sunglasses",
            "persona": "sun_outdoor",
            "content_angle": "outdoor_glare",
            "recommended_format": "reel",
            "edit_mode": "video_reel_cut",
            "target_duration_seconds": 15,
            "hook": "Bright day out? Let your frames do more.",
            "cover_text": "SUN READY",
            "cta_direction": "Invite shoppers to choose a pair for bright outdoor days.",
            "music_direction": "sunny premium outdoor mood",
            "writer_brief": "Write captions and CTA variants for SaharaReel.mp4 using the outdoor_glare angle.",
            "picker_reasons": ["owner approved angle outdoor_glare"],
        },
        {
            "asset_name": "LensWipes.jpg",
            "category": "accessory",
            "persona": "style_first",
            "content_angle": "eyewear_care",
            "recommended_format": "story",
            "edit_mode": "story_cover_refresh",
            "target_duration_seconds": 7,
            "hook": "Smudged lenses again?",
            "cover_text": "CLEAR LENSES",
            "cta_direction": "Encourage adding care essentials to the eyewear routine.",
            "music_direction": "quick, practical, clean",
            "writer_brief": "Write captions and CTA variants for LensWipes.jpg using the eyewear_care angle.",
            "picker_reasons": [],
        },
    ],
}


def test_build_writer_drafts_creates_safe_drafts_with_variants_and_metadata():
    summary = build_writer_drafts(EDIT_PLANNER, MARKET, limit=2)

    assert summary["worker_name"] == "writer_worker"
    assert summary["draft_count"] == 2
    first = summary["drafts"][0]
    assert first["asset_name"] == "SaharaReel.mp4"
    assert first["post_type"] == "reel"
    assert first["hook"]
    assert first["caption"]
    assert first["cta"]
    assert first["alt_text"]
    assert first["hashtags"]
    assert first["quality_check"]["passed"] is True
    assert len(first["hook_variants"]) >= 2
    assert len(first["caption_variants"]) >= 2
    assert len(first["cta_variants"]) >= 2
    assert first["writer_metadata"]["evidence_strength"] == "high"
    assert first["learning_summary"]["picker_reasons"] == EDIT_PLANNER["edit_plans"][0]["picker_reasons"]
    assert first["learning_summary"]["writer_learning_applied"] is False
    assert "clinically proven" not in first["caption"].lower()


def test_build_writer_drafts_uses_research_recommended_posting_windows():
    market = {
        **MARKET,
        "instagram_performance_handoff": {
            "status": "ready",
            "scheduler_handoff": {
                "recommended_windows_sast": [
                    {"time": "18:30", "weighted_score": 700, "observed_posts": 2},
                    {"time": "12:15", "weighted_score": 200, "observed_posts": 1},
                ],
                "confidence": "medium",
            },
        },
    }

    summary = build_writer_drafts(EDIT_PLANNER, market, limit=2)

    assert summary["drafts"][0]["posting_window"] == "18:30"
    assert summary["drafts"][1]["posting_window"] == "12:15"
    assert summary["drafts"][0]["writer_metadata"]["posting_window_source"] == "instagram_performance_research"


def test_build_writer_drafts_uses_problem_solution_feedback_tag_from_new_owner_input():
    market = {
        **MARKET,
        "learning_worker_summary": {
            "owner_feedback_summary": {
                "change_lessons": ["LensWipes.jpg: Feedback tags: needs_problem_solution"],
                "rejection_lessons": [],
            },
            "next_run_guidance": ["Fix requested change next run: LensWipes.jpg needs_problem_solution"],
        },
    }

    summary = build_writer_drafts(EDIT_PLANNER, market, limit=2)
    draft = next(item for item in summary["drafts"] if item["asset_name"] == "LensWipes.jpg")

    assert "Problem:" in draft["caption"]
    assert "Solution:" in draft["caption"]
    assert draft["writer_metadata"]["learning_applied"] is True


def test_build_writer_drafts_uses_learning_feedback_to_rewrite_generic_caption_patterns():
    market = {
        **MARKET,
        "learning_worker_summary": {
            "owner_feedback_summary": {
                "change_lessons": ["LensWipes.jpg: Caption feels too generic and needs before/after framing."],
                "rejection_lessons": ["Ash.jpg: Too many similar sunglasses product shots in one batch."],
            },
            "next_run_guidance": ["Fix requested change next run: caption feels too generic."],
        },
    }

    summary = build_writer_drafts(EDIT_PLANNER, market, limit=2)
    lens = next(draft for draft in summary["drafts"] if draft["asset_name"] == "LensWipes.jpg")

    assert "before/after" in lens["caption"].lower()
    assert lens["writer_metadata"]["learning_applied"] is True
    assert any("generic" in item.lower() for item in lens["writer_metadata"]["learning_guidance"])
    assert "owner feedback" in lens["reason"].lower()


def test_build_writer_drafts_makes_hooks_captions_and_ctas_unique_per_post():
    plans = {
        "research_run_id": "research-2",
        "edit_plans": [
            {
                "asset_name": name,
                "category": "sunglasses",
                "persona": "sun_outdoor",
                "content_angle": "outdoor_glare",
                "recommended_format": "feed_or_story",
                "cta_direction": "Invite shoppers to choose a pair for bright outdoor days.",
            }
            for name in ["Arctic.jpg", "Ash.jpg", "Auburn.jpg", "Comet.jpg", "Coral.jpg"]
        ],
    }

    summary = build_writer_drafts(plans, MARKET, limit=5)

    hooks = [draft["hook"] for draft in summary["drafts"]]
    ctas = [draft["cta"] for draft in summary["drafts"]]
    captions = [draft["caption"] for draft in summary["drafts"]]
    assert len(set(hooks)) == len(hooks), hooks
    assert len(set(ctas)) == len(ctas), ctas
    assert len(set(captions)) == len(captions), captions
    assert summary["unique_hooks"] is True
    assert summary["unique_ctas"] is True
    # each hook should mention its own product name
    for draft in summary["drafts"]:
        stem = draft["asset_name"].rsplit(".", 1)[0]
        assert stem in draft["hook"] or stem in draft["caption"], draft["hook"]


def test_screen_video_batch_uses_specific_product_language_and_never_reuses_copy():
    plans = {
        "research_run_id": "research-screen-1",
        "edit_plans": [
            {
                "asset_name": name,
                "category": "reading_glasses",
                "persona": "screen_heavy_pro",
                "content_angle": "screen_comfort",
                "recommended_format": "reel",
                "mime_type": "video/mp4",
                "writer_brief": "Write for a screen-heavy worker who wants visual comfort.",
            }
            for name in ["Snip 1.mp4", "Snip 2.mp4", "Snip 3.mp4", "Full-.mp4", "Oct 4.mp4"]
        ],
    }

    summary = build_writer_drafts(plans, MARKET, limit=5)

    assert summary["unique_hooks"] is True
    assert summary["unique_ctas"] is True
    assert summary["unique_captions"] is True
    assert all(draft["quality_check"]["passed"] for draft in summary["drafts"])
    assert all("frames" not in draft["caption"].lower() for draft in summary["drafts"])
    assert all("screen glasses" in draft["caption"].lower() for draft in summary["drafts"])
    assert all("fits your workday" not in draft["cta"].lower() for draft in summary["drafts"])


def test_quality_rejects_generic_language_in_any_published_copy_field():
    result = check_post_quality(
        {
            "hook": "A human hook",
            "caption": "A useful scene.",
            "cta": "See if this fits your workday.",
            "hashtags": ["#TrulyBlue"],
            "alt_text": "TrulyBlue screen glasses at a desk.",
        },
        "reel",
    )

    assert result["passed"] is False
    assert any("generic" in issue for issue in result["issues"])


def test_write_writer_files_creates_json_and_markdown(tmp_path):
    summary = build_writer_drafts(EDIT_PLANNER, MARKET, limit=2)

    written = write_writer_files(summary, tmp_path / "reports" / "writer" / "latest")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    payload = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert payload["drafts"][0]["asset_name"] == "SaharaReel.mp4"
    assert "Dave Writer Worker" in markdown
    assert "SaharaReel.mp4" in markdown
