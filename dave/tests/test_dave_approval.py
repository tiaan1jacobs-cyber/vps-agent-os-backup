import json
from pathlib import Path

from trulyblue_os.dave_approval import _resolve_local_asset_path, build_approval_cards, write_approval_dashboard
from trulyblue_os.media_prep import write_test_image


CONTENT = [
    {
        "asset_name": "SaharaSide.jpg",
        "post_type": "feed_or_story",
        "posting_window": "18:00",
        "generation_mode": "existing_asset",
        "hook": "Bright day out? Let your frames do more.",
        "caption": "SaharaSide.jpg is being used for an outdoor glare post.",
        "cta": "Invite shoppers to choose a pair for bright outdoor days.",
        "hashtags": ["#TrulyBlue", "#Sunglasses"],
        "cover_text": "SUN READY",
        "preview_image_path": "/tmp/sahara-preview.jpg",
        "reason": "Dave selected this from scored opportunities with a score of 91.",
    },
    {
        "asset_name": "OldGraphic.jpg",
        "post_type": "feed_post",
        "posting_window": "12:30",
        "generation_mode": "ai_backup_concept",
        "hook": "Long screen day again?",
        "caption": "OldGraphic.jpg is being used for a screen comfort post.",
        "cta": "Find your pair.",
        "hashtags": ["#TrulyBlue", "#BlueLight"],
        "cover_text": "SCREEN RELIEF",
        "ai_visual_prompt": "Create a premium reading glasses visual.",
        "reason": "Dave selected this from scored opportunities with a score of 60.",
    },
]


def test_build_approval_cards_creates_status_and_actions():
    cards = build_approval_cards(CONTENT)

    assert cards[0]["status"] == "needs_approval"
    assert cards[0]["asset_name"] == "SaharaSide.jpg"
    assert cards[0]["approve_action"] == "approve"
    assert cards[1]["generation_mode"] == "ai_backup_concept"


def test_write_approval_dashboard_creates_html_and_json(tmp_path):
    cards = build_approval_cards(CONTENT)
    written = write_approval_dashboard(cards, tmp_path)

    assert Path(written["html_path"]).exists()
    assert Path(written["json_path"]).exists()
    html = Path(written["html_path"]).read_text(encoding="utf-8")
    assert "Dave Approval Dashboard" in html
    assert "SaharaSide.jpg" in html
    assert "Approve" in html
    assert "setStatus(" in html
    assert "const API_BASE = window.location.protocol === 'file:' ? 'http://127.0.0.1:8000' : '';" in html
    assert "fetch(`${API_BASE}/api/approvals/" in html
    assert "data-workflow-id=" in html
    assert "scheduled_for" in html
    assert "data-status" in html
    assert "<img" in html
    assert "sahara-preview.jpg" in html


def test_write_approval_dashboard_uses_real_local_image_when_available(tmp_path):
    source = tmp_path / "SaharaSide.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))
    cards = build_approval_cards([{**CONTENT[0], "preview_image_path": None, "local_asset_path": str(source)}])

    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    saved_cards = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    preview_path = Path(saved_cards[0]["preview_image_path"])
    assert preview_path.exists()
    assert preview_path.suffix == ".jpg"
    assert "preview_media" in str(preview_path)


def test_write_approval_dashboard_renders_video_and_image_when_both_exist(tmp_path):
    image = tmp_path / "preview.jpg"
    image.write_bytes(b"fake-image")
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"fake-video")
    cards = build_approval_cards([
        {
            **CONTENT[0],
            "preview_image_path": str(image),
            "preview_video_path": str(video),
        }
    ])

    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    html = Path(written["html_path"]).read_text(encoding="utf-8")
    assert "<img" in html
    assert "<video controls" in html


def test_write_approval_dashboard_shows_workflow_id_when_present(tmp_path):
    cards = build_approval_cards([
        {**CONTENT[0], "workflow_id": "wf-123", "status": "needs_approval"}
    ])

    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    html = Path(written["html_path"]).read_text(encoding="utf-8")
    assert "wf-123" in html
    assert "manage_dave_approval.py --db data/trulyblue.sqlite approve wf-123 --actor Tiaan" in html


def test_resolve_local_asset_path_requires_exact_filename_match(tmp_path):
    source = tmp_path / "Panther.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))

    resolved = _resolve_local_asset_path({"asset_name": "PantherSide.jpg"}, search_roots=[tmp_path])

    assert resolved is None


def test_resolve_local_asset_path_rejects_explicit_wrong_filename(tmp_path):
    source = tmp_path / "Sahara.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))

    resolved = _resolve_local_asset_path({"asset_name": "SaharaSide.jpg", "local_asset_path": str(source)}, search_roots=[tmp_path])

    assert resolved is None


def test_write_approval_dashboard_marks_missing_exact_asset_instead_of_reusing_similar_file(tmp_path):
    source = tmp_path / "Sahara.jpg"
    write_test_image(source, (1600, 900), (20, 120, 220))
    cards = build_approval_cards([
        {**CONTENT[0], "preview_image_path": None, "local_asset_path": str(source), "asset_name": "SaharaSide.jpg"}
    ])

    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    saved_cards = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    card = saved_cards[0]
    assert card["source_asset_status"] == "missing_exact_local_asset"
    assert card["local_asset_path"] == ""
    assert card["preview_image_path"].endswith(".svg")


def test_build_approval_cards_from_post_prep_summary_keeps_chain_and_waits_for_tiaan():
    packages = {
        "research_run_id": "research-1",
        "packages": [
            {
                "asset_name": "SaharaSide.jpg",
                "status": "ready_for_approval",
                "package_dir": "reports/post_prep/latest/packages/SaharaSide",
                "local_asset_path": "/tmp/SaharaSide.jpg",
                "preview_image_path": "/tmp/SaharaSide-preview.jpg",
                "approval_payload": {
                    **CONTENT[0],
                    "post_type": "story",
                    "writer_metadata": {"source_edit_mode": "story_cover_refresh"},
                },
            }
        ],
    }

    cards = build_approval_cards(packages)

    assert cards[0]["status"] == "needs_approval"
    assert cards[0]["asset_name"] == "SaharaSide.jpg"
    assert cards[0]["package_dir"] == "reports/post_prep/latest/packages/SaharaSide"
    assert cards[0]["worker_chain"] == ["research", "content_picker", "edit_planner", "writer_worker", "post_prep", "approval"]
    assert cards[0]["approval_summary"] == "Waiting for Tiaan approval before scheduling or posting."


def test_write_approval_dashboard_shows_learning_reasons(tmp_path):
    cards = build_approval_cards([
        {
            **CONTENT[0],
            "learning_summary": {
                "picker_reasons": ["owner approved angle outdoor_glare", "avoided rejected asset Ash.jpg"],
                "writer_learning_applied": True,
                "writer_learning_guidance": ["LensWipes.jpg: Caption feels too generic and needs before/after framing."],
            },
        }
    ])

    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    saved_cards = json.loads(Path(written["json_path"]).read_text(encoding="utf-8"))
    html = Path(written["html_path"]).read_text(encoding="utf-8")
    assert saved_cards[0]["learning_summary"]["writer_learning_applied"] is True
    assert "Dave learning used" in html
    assert "owner approved angle outdoor_glare" in html
    assert "before/after framing" in html


def test_write_approval_dashboard_shows_worker_chain_and_waiting_copy(tmp_path):
    packages = {
        "packages": [
            {
                "asset_name": "SaharaSide.jpg",
                "status": "ready_for_approval",
                "package_dir": "reports/post_prep/latest/packages/SaharaSide",
                "local_asset_path": "/tmp/SaharaSide.jpg",
                "preview_image_path": "/tmp/SaharaSide-preview.jpg",
                "approval_payload": {**CONTENT[0], "post_type": "story"},
            }
        ]
    }

    cards = build_approval_cards(packages)
    written = write_approval_dashboard(cards, tmp_path / "dashboard")

    html = Path(written["html_path"]).read_text(encoding="utf-8")
    assert "research → content_picker → edit_planner → writer_worker → post_prep → approval" in html
    assert "Waiting for Tiaan approval before scheduling or posting." in html
