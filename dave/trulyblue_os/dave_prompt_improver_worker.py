from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "post_generation.md"


def build_prompt_improvement_plan(
    learning_worker_summary: dict[str, Any],
    prompt_text: str,
) -> dict[str, Any]:
    learning = learning_worker_summary.get("learning_summary", {})
    suggestions = (
        _performance_suggestions(learning)
        + _failure_suggestions(learning_worker_summary.get("failure_lessons", []))
        + _owner_feedback_suggestions(learning_worker_summary.get("owner_feedback_summary", {}))
    )
    safety_checks = _prompt_safety_checks(prompt_text)
    return {
        "worker_name": "prompt_improver",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "review_required",
        "auto_apply": False,
        "requires_approval": True,
        "target_prompt": str(PROMPT_PATH),
        "safety_checks": safety_checks,
        "suggestions": suggestions,
        "review_rule": "Prompt changes are not auto-applied. Tiaan should approve them before the production prompt changes.",
    }


def write_prompt_improvement_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "prompt_improver.json"
    markdown_path = output / "prompt_improver.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_prompt_improvement_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_prompt_improvement_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Prompt Improver",
        "",
        "These suggestions are review-only and not auto-applied.",
        "",
        "## Safety checks",
        "",
    ]
    for check in summary.get("safety_checks", []):
        lines.append(f"- {check}")
    lines.extend(["", "## Suggested prompt upgrades", ""])
    for item in summary.get("suggestions", []):
        lines.append(f"- **{item['type']}**: {item['suggestion']}")
        lines.append(f"  - Reason: {item['reason']}")
    lines.extend(["", "## Review rule", "", summary.get("review_rule", ""), ""])
    return "\n".join(lines)


def _performance_suggestions(learning: dict[str, Any]) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    best_angle = learning.get("best_angle", "unknown")
    best_format = learning.get("best_format", "unknown")
    best_hook = learning.get("best_hook_family", "unknown")
    if best_angle != "unknown":
        suggestions.append(
            {
                "type": "performance_bias",
                "suggestion": f"Add a soft preference for {best_angle} angles when the asset naturally supports it.",
                "reason": "Recent analytics show this content angle is performing best.",
            }
        )
    if best_format != "unknown":
        suggestions.append(
            {
                "type": "format_bias",
                "suggestion": f"Ask for a {best_format}-first variant alongside the default post copy.",
                "reason": "Dave should learn from format performance without locking into one format forever.",
            }
        )
    if best_hook != "unknown":
        suggestions.append(
            {
                "type": "hook_bias",
                "suggestion": f"Include one hook variant in the {best_hook} family.",
                "reason": "Winning hook families should be repeated carefully and tested against alternatives.",
            }
        )
    return suggestions


def _failure_suggestions(failure_lessons: list[str]) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    for lesson in failure_lessons:
        lowered = lesson.lower()
        if "caption" in lowered:
            suggestions.append(
                {
                    "type": "failure_guard",
                    "suggestion": "Strengthen the prompt rule that caption must never be blank and must include a clear CTA.",
                    "reason": lesson,
                }
            )
        elif lesson:
            suggestions.append(
                {
                    "type": "failure_guard",
                    "suggestion": "Add a concrete guardrail for this publishing failure before the next live run.",
                    "reason": lesson,
                }
            )
    return suggestions


def _owner_feedback_suggestions(owner_feedback: dict[str, Any]) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    for lesson in owner_feedback.get("change_lessons", []):
        lowered = lesson.lower()
        if "before/after" in lowered or "before after" in lowered:
            suggestion = "Add one before/after or problem-to-solution framing variant when the source asset can support it."
        elif "generic" in lowered:
            suggestion = "Make captions more asset-specific by naming the product, visual detail, angle, and CTA reason."
        else:
            suggestion = "Add a prompt guard that directly addresses this owner requested change."
        suggestions.append({"type": "owner_feedback", "suggestion": suggestion, "reason": lesson})
    rejected_assets = owner_feedback.get("rejected_assets", [])
    if rejected_assets:
        suggestions.append(
            {
                "type": "owner_feedback",
                "suggestion": "Reduce repetition in each batch; diversify product families and visual angles before drafting copy.",
                "reason": f"Owner rejected: {', '.join(rejected_assets[:5])}",
            }
        )
    return suggestions


def _prompt_safety_checks(prompt_text: str) -> list[str]:
    checks = []
    for required in ["Return JSON only", "Banned/risky claims", "caption under 150"]:
        if required in prompt_text:
            checks.append(required)
    if "clinically proven" in prompt_text:
        checks.append("risky claim ban present")
    return checks
