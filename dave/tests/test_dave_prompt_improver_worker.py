from pathlib import Path

from trulyblue_os.dave_prompt_improver_worker import build_prompt_improvement_plan, write_prompt_improvement_files


LEARNING = {
    "learning_summary": {
        "best_posting_window": "18:00",
        "best_format": "reel",
        "best_angle": "outdoor_glare",
        "best_hook_family": "bright_day",
        "sample_size": 4,
    },
    "failure_lessons": ["Nebula.jpg: Caption is required."],
    "owner_feedback_summary": {
        "change_lessons": ["LensWipes.jpg: Caption feels too generic and needs clearer before/after framing."],
        "rejected_assets": ["Ash.jpg"],
        "approved_angles": ["outdoor_glare"],
    },
    "next_run_guidance": ["Give the content picker a small boost for outdoor_glare assets next run."],
}

PROMPT = """# Prompt
Return JSON only.
## Instagram rules
For Reels:
- caption under 150 characters preferred
## Banned/risky claims
- clinically proven
"""


def test_build_prompt_improvement_plan_creates_safe_non_auto_applied_suggestions():
    plan = build_prompt_improvement_plan(LEARNING, PROMPT)

    assert plan["worker_name"] == "prompt_improver"
    assert plan["auto_apply"] is False
    assert plan["requires_approval"] is True
    assert any("outdoor_glare" in item["suggestion"] for item in plan["suggestions"])
    assert any("caption" in item["suggestion"].lower() for item in plan["suggestions"])
    assert any("before/after" in item["suggestion"].lower() for item in plan["suggestions"])
    assert any("rejected" in item["reason"].lower() for item in plan["suggestions"])
    assert "Return JSON only" in plan["safety_checks"]


def test_write_prompt_improvement_files_creates_reviewable_artifacts(tmp_path):
    plan = build_prompt_improvement_plan(LEARNING, PROMPT)
    written = write_prompt_improvement_files(plan, tmp_path / "prompt_improver")

    assert Path(written["json_path"]).exists()
    assert Path(written["markdown_path"]).exists()
    markdown = Path(written["markdown_path"]).read_text(encoding="utf-8")
    assert "Dave Prompt Improver" in markdown
    assert "not auto-applied" in markdown
