# Dave System Context

Read this file once before working on Dave. It is the canonical map of the current TrulyBlue marketing OS: what exists, where truth lives, how workers hand off work, and which files to read for a question. Do not scan the whole repository when the routing table below identifies the relevant path. This file describes and routes work; it does not bypass approval, credential, or live-posting safety rules.

## Fast Orientation

- **Brand:** TrulyBlue / Truly Group.
- **Runtime:** local-first Python system on this Mac.
- **Dashboard:** http://127.0.0.1:5173/
- **Workflow source of truth:** `data/trulyblue.sqlite`.
- **Current worker artifacts:** `reports/<worker>/latest/`.
- **Autopilot runner:** `scripts/run_dave_autopilot.py`.
- **Scheduler:** Hermes Cron runs fresh research + the full chain at 07:00 South Africa time (05:00 UTC on the VPS), and checks the approved due-post queue every 15 minutes.
- **Publish mode:** stored in `data/dave_runtime.json`; fresh installations start in `dry_run`, and live mode still requires approved + scheduled + due records and verified account identity.
- **Current Instagram analytics account:** `truly_group_south_africa` through Composio.
- **Current known content blocker:** lifestyle/on-face asset pool may be empty; never invent or substitute media.

## Read Order for a New Dave Question

1. Read this file.
2. Classify the question using **Question-to-file Routing**.
3. Read only the listed source files and current reports.
4. Inspect SQLite only for workflow/approval truth.
5. Change the smallest relevant surface.
6. Run focused tests, then the full suite before declaring completion.

Do not treat historical reports or old architecture documents as current truth. The worker registry is `trulyblue_os/dave_system_registry.py`.

## Source-of-Truth Hierarchy

| Need | Canonical source |
|---|---|
| Worker architecture and file routing | `DAVE.md` + `trulyblue_os/dave_system_registry.py` |
| Project rules | `AGENTS.md` |
| Approval status, notes, schedules | `data/trulyblue.sqlite` (`approval_records`) |
| Current worker output | `reports/<worker>/latest/*.json` |
| Human-readable worker output | matching `reports/<worker>/latest/*.md` |
| Source asset inventory | `data/drive_cache/fbi_trulyblue_manifest.json` |
| Autopilot state | `reports/autopilot/latest/autopilot_state.json` |
| Prompt source | `prompts/post_generation.md` |
| Browser control surface | `trulyblue-dashboard/` + `trulyblue_os/dashboard_api.py` |

## End-to-End Flow

```text
Web / Composio / Drive sources
  -> research worker
  -> source/asset analysis
  -> content picker
  -> edit planner
  -> writer
  -> post prep
  -> asset editor
  -> approval gate in SQLite + dashboard
  -> approved/scheduled posting worker
  -> Instagram execution report
  -> analytics collector
  -> rolling learning worker
  -> prompt-improver suggestions for review
  -> next content run
```

Every handoff must remain traceable through a JSON report, a human-readable report where available, or SQLite for workflow state. The next worker reads the prior worker's structured output; it must not rediscover the repository.

## Worker Map

The complete registry is in `trulyblue_os/dave_system_registry.py`. This compact map is the first routing reference.

| Worker | Purpose | Main output | Core module | Test |
|---|---|---|---|---|
| Research | Current market, competitor, web and social signals | `reports/market_research/latest/market_research.json` | `trulyblue_os/dave_research_worker.py` | `tests/test_dave_research_worker.py` |
| Source/asset analyser | Exact asset classification and gaps | `reports/research/latest/research_brief.json` | `trulyblue_os/dave_research_worker.py` | `tests/test_research.py` |
| Content picker | Select and explain exact assets | `reports/content_picker/latest/content_picker.json` | `trulyblue_os/dave_content_picker_worker.py` | `tests/test_dave_content_picker_worker.py` |
| Edit planner | Format, cover, pacing and edit recipe | `reports/edit_planner/latest/edit_planner.json` | `trulyblue_os/dave_edit_planner_worker.py` | `tests/test_dave_edit_planner_worker.py` |
| Writer | Unique hooks, captions, CTAs, variants | `reports/writer/latest/writer_worker.json` | `trulyblue_os/dave_writer_worker.py` | `tests/test_dave_writer_worker.py` |
| Post prep | Approval-ready copy + exact media package | `reports/post_prep/latest/post_prep.json` | `trulyblue_os/dave_post_prep_worker.py` | `tests/test_dave_post_prep_worker.py` |
| Asset editor | Local media preparation and edit output | `reports/asset_editor/latest/asset_editor.json` | `trulyblue_os/dave_asset_editor_worker.py` | `tests/test_dave_agent_flow_api.py` |
| Approval | Owner review, feedback and schedule state | SQLite + `reports/approval/latest/` | `trulyblue_os/approval.py` | `tests/test_approval.py` |
| Posting | Approved/scheduled dry-run or live execution | `reports/posting_worker/latest/` | `trulyblue_os/dave_posting_worker.py` | `tests/test_dave_posting_worker.py` |
| Analytics | Instagram media and insights | `reports/analytics/latest/analytics.json` | `trulyblue_os/dave_analytics_collector.py` | `tests/test_dave_analytics_collector.py` |
| Learning | Current strategy from performance + feedback | `reports/learning_worker/latest/learning_worker.json` | `trulyblue_os/dave_learning_worker.py` | `tests/test_dave_learning_worker.py` |
| Prompt improver | Review-only prompt suggestions | `reports/prompt_improver/latest/prompt_improver.json` | `trulyblue_os/dave_prompt_improver_worker.py` | `tests/test_dave_prompt_improver_worker.py` |

## Question-to-file Routing

| If the question is about... | Read only these first |
|---|---|
| Approvals, feedback or scheduling | `trulyblue_os/approval.py`, `trulyblue_os/dashboard_api.py`, `data/trulyblue.sqlite`, `reports/approval/latest/approval_cards.json` |
| Instagram identity, analytics or performance | `trulyblue_os/composio_social.py`, `trulyblue_os/dave_analytics_collector.py`, `reports/analytics/latest/analytics.json`, `reports/learning_worker/latest/learning_worker.json` |
| Live posting | `trulyblue_os/dave_posting_worker.py`, `trulyblue_os/dave_publish_exec.py`, `trulyblue_os/dave_composio.py`, `reports/posting_worker/latest/posting_worker.json` |
| Hooks, captions, CTAs or writing quality | `prompts/post_generation.md`, `trulyblue_os/dave_writer_worker.py`, `trulyblue_os/quality.py`, `reports/writer/latest/writer_worker.json` |
| Scheduling or recurring runs | `trulyblue_os/dave_autopilot.py`, `scripts/dave-autopilot.sh`, `scripts/dave-publisher.sh`, `scripts/install_dave_scheduler.sh`, `scripts/install_dave_systemd.sh`, `reports/autopilot/latest/autopilot_state.json` |
| Assets, Drive or lifestyle gaps | `trulyblue_os/drive_scan.py`, `trulyblue_os/assets.py`, `data/drive_cache/fbi_trulyblue_manifest.json`, `reports/research/latest/research_brief.json`, `reports/content_picker/latest/content_picker.json` |
| Dashboard or OS behavior | `trulyblue-dashboard/src/`, `trulyblue_os/dashboard_api.py`, relevant API tests |
| Learning or prompt improvement | `trulyblue_os/dave_learning_worker.py`, `trulyblue_os/dave_prompt_improver_worker.py`, current learning/prompt reports |
| Credit use or model routing | `DAVE.md`, `AGENTS.md`, the relevant runner, and current run artifacts; do not assume a model call exists without tracing it |

## Runtime Commands

Run from the installed Dave project directory:

```bash
# Safe full cycle
PYTHONPATH=. python3 scripts/run_dave_full_cycle.py --limit 5 --no-brief

# Autopilot
PYTHONPATH=. python3 scripts/run_dave_autopilot.py --limit 5 --force-research

# Approval actions
PYTHONPATH=. python3 scripts/manage_dave_approval.py show WORKFLOW_ID
PYTHONPATH=. python3 scripts/manage_dave_approval.py approve WORKFLOW_ID --actor Tiaan
PYTHONPATH=. python3 scripts/manage_dave_approval.py schedule WORKFLOW_ID --actor Tiaan --scheduled-for "ISO_TIMESTAMP"

# Verification
PYTHONPATH=. python3 -m pytest tests -q
cd trulyblue-dashboard && npm run build
```

The dashboard API is run by `scripts/run_dave_dashboard_api.py`. The dashboard is the control surface; SQLite and worker JSON are the underlying truth.

## Safety and Boundaries

- Nothing posts live without explicit owner approval and a due scheduled record.
- Fresh installations start in dry-run; the current machine's runtime mode is reported by `data/dave_runtime.json` and the OS.
- Verify the Composio Instagram username before the first live post.
- Use the verified `truly_group_south_africa` connection; do not use the old `listennneo` account.
- Never modify Google Drive originals unless explicitly requested.
- Exact asset names and local paths matter; do not silently substitute similar files.
- Prompt-improver output is review-only; it does not auto-apply production prompt changes.
- Credentials and access tokens must not be written into reports or documentation.

## Current State

<!-- DAVE_CONTEXT_GENERATED_START -->
- Context refreshed: `2026-07-23T03:09:42.792585+00:00`
- Autopilot: `complete`; last run `2026-07-20T05:05:27.802463+00:00`
- Native launchd scheduler: `not_verified`
- Hermes scheduler: `enabled`
- Cycle interval: `8h`; research interval: `24h`
- Publish mode: `live`; explicit approval required: `True`
- Instagram connection: `connected`; account `truly_group_south_africa`; expected `truly_group_south_africa`
- Analytics: `10` rows; usernames: `truly_group_south_africa`
- Learning sample size: `10`
- Learned best angle/format/window: `outdoor_glare` / `feed_post` / `06:00`
- Asset intelligence: `333` records; refreshed `0`; reused `333`
- Slot plan: `two_daily_slots`
- Current picker asset pool: `549`; lifestyle gap: `False`
- Dashboard: `http://127.0.0.1:5173/`
<!-- DAVE_CONTEXT_GENERATED_END -->

## Documentation Maintenance

When a worker, handoff, runner, safety rule or dashboard route changes:

1. Update `trulyblue_os/dave_system_registry.py`.
2. Run `scripts/update_dave_context.py`.
3. Run `tests/test_dave_context.py`.
4. Update only the relevant route in this file; do not create another competing system map.

Historical maps may remain for traceability, but they must point here and must not claim to be current.
