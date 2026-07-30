"""Canonical Dave worker and system map used by DAVE.md tooling.

Keep this registry deterministic and compact. It is documentation metadata, not a
runtime workflow engine. Update it when a worker's public handoff or entry point
changes.
"""
from __future__ import annotations

from typing import Any

REPO_RELATIVE = "trulyblue-marketing-os"

WORKERS: list[dict[str, Any]] = [
    {
        "key": "research",
        "name": "Research worker",
        "purpose": "Collect current market, competitor, Instagram and web signals.",
        "inputs": ["web search", "Composio Instagram", "Drive research"],
        "output": "reports/market_research/latest/market_research.json",
        "module": "trulyblue_os/dave_research_worker.py",
        "runner": "scripts/run_dave_full_cycle.py",
        "test": "tests/test_dave_research_worker.py",
        "runtime": "deterministic collection and parsing; research source calls",
    },
    {
        "key": "source_asset_analyser",
        "name": "Source/asset analyser",
        "purpose": "Classify exact local/Drive assets and identify content gaps.",
        "inputs": ["data/drive_cache/fbi_trulyblue_manifest.json", "research brief"],
        "output": "reports/research/latest/research_brief.json",
        "module": "trulyblue_os/dave_research_worker.py",
        "runner": "scripts/run_research_brief.py",
        "test": "tests/test_research.py",
        "runtime": "deterministic asset analysis",
    },
    {
        "key": "content_picker",
        "name": "Content picker worker",
        "purpose": "Choose the best exact assets and explain chosen/skipped decisions.",
        "inputs": ["market research", "research brief", "learning worker"],
        "output": "reports/content_picker/latest/content_picker.json",
        "module": "trulyblue_os/dave_content_picker_worker.py",
        "runner": "trulyblue_os/dashboard_api.py::run_safe_draft_cycle",
        "test": "tests/test_dave_content_picker_worker.py",
        "runtime": "deterministic scoring and ranking",
    },
    {
        "key": "edit_planner",
        "name": "Edit planner worker",
        "purpose": "Turn selected assets into format, cover, pacing and edit plans.",
        "inputs": ["content picker", "market research"],
        "output": "reports/edit_planner/latest/edit_planner.json",
        "module": "trulyblue_os/dave_edit_planner_worker.py",
        "runner": "trulyblue_os/dashboard_api.py::run_safe_draft_cycle",
        "test": "tests/test_dave_edit_planner_worker.py",
        "runtime": "deterministic planning",
    },
    {
        "key": "writer",
        "name": "Writer worker",
        "purpose": "Create unique hooks, captions, CTAs, hashtags, alt text and variants.",
        "inputs": ["edit planner", "research", "learning", "brand prompt"],
        "output": "reports/writer/latest/writer_worker.json",
        "module": "trulyblue_os/dave_writer_worker.py",
        "runner": "trulyblue_os/dashboard_api.py::run_safe_draft_cycle",
        "test": "tests/test_dave_writer_worker.py",
        "runtime": "deterministic brand-rule generation in current pipeline",
    },
    {
        "key": "post_prep",
        "name": "Post-prep worker",
        "purpose": "Package copy and exact local media into approval-ready drafts.",
        "inputs": ["writer output", "exact local asset map"],
        "output": "reports/post_prep/latest/post_prep.json",
        "module": "trulyblue_os/dave_post_prep_worker.py",
        "runner": "trulyblue_os/dashboard_api.py::run_safe_draft_cycle",
        "test": "tests/test_dave_post_prep_worker.py",
        "runtime": "deterministic packaging and quality checks",
    },
    {
        "key": "asset_editor",
        "name": "Asset editor worker",
        "purpose": "Create or describe media edits without touching Drive originals.",
        "inputs": ["post-prep packages"],
        "output": "reports/asset_editor/latest/asset_editor.json",
        "module": "trulyblue_os/dave_asset_editor_worker.py",
        "runner": "trulyblue_os/dashboard_api.py::run_safe_draft_cycle",
        "test": "tests/test_dave_agent_flow_api.py",
        "runtime": "local media preparation",
    },
    {
        "key": "approval",
        "name": "Approval gate",
        "purpose": "Present cards and hold until owner approval or requested changes.",
        "inputs": ["post-prep", "asset editor"],
        "output": "data/trulyblue.sqlite approval_records + reports/approval/latest/",
        "module": "trulyblue_os/approval.py",
        "runner": "scripts/manage_dave_approval.py",
        "test": "tests/test_approval.py",
        "runtime": "human decision required before scheduling or posting",
    },
    {
        "key": "posting",
        "name": "Posting worker",
        "purpose": "Queue only approved/scheduled items and execute dry-run or live publishing.",
        "inputs": ["SQLite scheduled approvals"],
        "output": "reports/posting_worker/latest/",
        "module": "trulyblue_os/dave_posting_worker.py",
        "runner": "scripts/run_dave_posting_worker.py",
        "test": "tests/test_dave_posting_worker.py",
        "runtime": "dry_run; live requires explicit approval and verified account",
    },
    {
        "key": "analytics",
        "name": "Analytics collector",
        "purpose": "Read Instagram media and insights for learning.",
        "inputs": ["Composio Instagram read-only connection"],
        "output": "reports/analytics/latest/analytics.json",
        "module": "trulyblue_os/dave_analytics_collector.py",
        "runner": "trulyblue_os/dave_autopilot.py::_refresh_analytics",
        "test": "tests/test_dave_analytics_collector.py",
        "runtime": "read-only external API collection",
    },
    {
        "key": "learning",
        "name": "Learning worker",
        "purpose": "Refresh current guidance from analytics, executions and owner feedback.",
        "inputs": ["analytics", "posting execution", "SQLite approvals"],
        "output": "reports/learning_worker/latest/learning_worker.json",
        "module": "trulyblue_os/dave_learning_worker.py",
        "runner": "trulyblue_os/dave_autopilot.py::_refresh_learning_outputs",
        "test": "tests/test_dave_learning_worker.py",
        "runtime": "deterministic rolling-refresh summary",
    },
    {
        "key": "prompt_improver",
        "name": "Prompt improver",
        "purpose": "Suggest prompt changes for review; never auto-applies them.",
        "inputs": ["learning worker", "prompts/post_generation.md"],
        "output": "reports/prompt_improver/latest/prompt_improver.json",
        "module": "trulyblue_os/dave_prompt_improver_worker.py",
        "runner": "scripts/run_dave_prompt_improver_worker.py",
        "test": "tests/test_dave_prompt_improver_worker.py",
        "runtime": "review-only suggestions",
    },
]

SYSTEM_PATHS: dict[str, str] = {
    "dashboard": "trulyblue-dashboard/",
    "dashboard_url": "http://127.0.0.1:5173/",
    "api": "trulyblue_os/dashboard_api.py",
    "api_runner": "scripts/run_dave_dashboard_api.py",
    "workflow_db": "data/trulyblue.sqlite",
    "autopilot": "trulyblue_os/dave_autopilot.py",
    "autopilot_runner": "scripts/run_dave_autopilot.py",
    "scheduler_installer": "scripts/install_dave_scheduler.sh",
    "daily_research_schedule": "Hermes Cron at 07:00 local time (05:00 UTC on the TrulyBlue VPS)",
    "due_post_schedule": "Hermes Cron every 15 minutes",
    "linux_service_installer": "scripts/install_dave_systemd.sh",
    "portable_installer": "scripts/install_dave.sh",
    "installer_archive_builder": "scripts/build_dave_installer.py",
    "brand_prompt": "prompts/post_generation.md",
    "source_manifest": "data/drive_cache/fbi_trulyblue_manifest.json",
}

ROUTES: list[dict[str, Any]] = [
    {"question": "approvals, feedback, scheduling", "read": ["trulyblue_os/approval.py", "trulyblue_os/dashboard_api.py", "data/trulyblue.sqlite", "reports/approval/latest/approval_cards.json"]},
    {"question": "Instagram identity, analytics or performance", "read": ["trulyblue_os/composio_social.py", "trulyblue_os/dave_analytics_collector.py", "reports/analytics/latest/analytics.json", "reports/learning_worker/latest/learning_worker.json"]},
    {"question": "live posting", "read": ["trulyblue_os/dave_posting_worker.py", "trulyblue_os/dave_publish_exec.py", "trulyblue_os/dave_composio.py", "reports/posting_worker/latest/posting_worker.json"]},
    {"question": "writing quality, hooks, captions or CTAs", "read": ["prompts/post_generation.md", "trulyblue_os/dave_writer_worker.py", "trulyblue_os/quality.py", "reports/writer/latest/writer_worker.json"]},
    {"question": "scheduling or recurring runs", "read": ["trulyblue_os/dave_autopilot.py", "scripts/dave-autopilot.sh", "scripts/dave-publisher.sh", "scripts/install_dave_scheduler.sh", "reports/autopilot/latest/autopilot_state.json"]},
    {"question": "assets, Drive or lifestyle gap", "read": ["trulyblue_os/drive_scan.py", "trulyblue_os/assets.py", "data/drive_cache/fbi_trulyblue_manifest.json", "reports/research/latest/research_brief.json", "reports/content_picker/latest/content_picker.json"]},
]


def registry_payload() -> dict[str, Any]:
    return {"system_paths": SYSTEM_PATHS, "workers": WORKERS, "routes": ROUTES}
