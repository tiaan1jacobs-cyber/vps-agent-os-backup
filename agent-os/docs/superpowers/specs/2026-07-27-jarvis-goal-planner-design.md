# Jarvis Goal-Driven Planner & Daily Brief — Design

Status: proposed, pending review
Scope: VPS Agent OS instance only (`/opt/tiaan-os/super-agent-os/source` on `100.66.201.125`). Not mirrored to the local Mac copy.

## Problem

Jarvis (Agent OS) currently has a purely manual Goals list (add text, check it off — `src/app/api/goals/route.ts`) and no mechanism that reads the shared vault ("the brain": `Goals.md`, `Memories/`, `Journal/`, `Pipeline/items/`, `System/`) to figure out what should actually happen next. Tiaan wants Jarvis to:

1. Take goals — both **achievement goals** ("launch a SaaS product") and **attribute/identity goals** ("be as calm and confident as James Bond", "become an elite trader") — and *research* what actually achieving/embodying them requires, not just log the text.
2. Turn that research into concrete tasks, pushed onto the real Hermes Kanban board.
3. Build a recurring **weekly time-blocked schedule + backlog** that respects Tiaan's fixed commitments (e.g. coaching most weekdays).
4. Send a **daily 5 AM brief** (push notification, not something to go check) summarizing today's tasks fitted around the fixed schedule, plus what's flagged for delegation.

## Vault changes

| Path | Purpose |
|---|---|
| `Agentic OS/Goals.md` | Existing file, extended: one line per goal with `type: achievement\|attribute`, optional deadline, and a link to its doc. |
| `Agentic OS/Goals/<slug>.md` | **New.** Per-goal research doc: for achievement goals, a how-to breakdown (milestones, concrete next actions, resources found); for attribute goals, the researched traits/habits/skills that define the archetype and a practice plan to build them. |
| `Agentic OS/Plan.md` | **New.** Current weekly time-blocked schedule + prioritized backlog. Overwritten each generation run. |
| `Agentic OS/Schedule.md` | **New.** Tiaan's manually-declared recurring commitments (e.g. "Mon–Fri 09:00–16:00: Coaching"), treated as fixed/blocked time by the planner. This is deliberately simple (vault markdown, not a calendar API) for v1; a real calendar integration is a clean later add-on, not a rework. |

## Components (all in the existing Next.js app)

- **`src/lib/goalStore.ts`** — extends the existing goal CRUD (`vaultWriter.ts`'s `Goal` type) with `type: "achievement" | "attribute"`, `deadline?`, `why?`, `researchLive: boolean` (default true, per-goal override).
- **`src/lib/goalResearch.ts`** — on goal creation: builds a research prompt from the goal's text/type/deadline/why; if `researchLive` is true and the chosen agent supports browsing (Claude via WebSearch/WebFetch, Codex via its own browsing), it searches; otherwise reasons from the model's own knowledge. Writes `Agentic OS/Goals/<slug>.md`, then immediately pushes the first-cut concrete next actions onto a dedicated Hermes Kanban board (`const BOARD = "jarvis-goals"`, following the existing one-board-per-feature convention — see `"game-studio"` in `api/games/commission/route.ts`) via `run("hermes", ["kanban","--board",BOARD,"create", title, ...])`.
- **`src/lib/planScan.ts`** — gathers scan context for a plan run: `Goals.md`, all `Goals/*.md`, `Memories/*.md` (last 14 days), `Journal/*.md` (last 14 days), `Pipeline/items/*`, `System/{ACTIVE-TASKS,CURRENT-STATE,DECISIONS}.md`, `Schedule.md`, and current Kanban board state (via the existing fast read path in `kanbanDb.ts`) so it doesn't re-propose things already in flight.
- **`src/lib/planEngine.ts`** — sends the scan context to the chosen agent (agent name is a parameter — Claude/Hermes/Codex/etc., all already supported by `runner.ts`) asking for a weekly time-blocked schedule (respecting `Schedule.md`'s fixed blocks) + prioritized backlog, as a fenced JSON block matching a fixed schema. Parses and validates; on parse failure, saves the raw response and surfaces it as a visible error rather than discarding it. Writes `Plan.md`; pushes backlog items to Kanban.
- **`src/lib/dailyBrief.ts`** — condenses *today's* slice of `Plan.md` plus anything blocked/overdue plus delegation-flagged items into a short plain-text message (not a markdown wall — this goes to WhatsApp).

### API routes
- `POST /api/goals` (extended) — accepts `type`, `deadline`, `why`, `researchLive`; triggers `goalResearch` synchronously on submit.
- `POST /api/plan/generate` — runs `planScan` + `planEngine`; accepts `{ agent }`.
- `GET /api/plan` — returns current `Plan.md` content + last-run metadata for the UI.
- `GET /api/brief/text` — returns the plain-text daily brief (used by the cron script below; also viewable on `/plan` for verification).

### UI — new `/plan` page
Mirrors the existing Goals/Journal pages:
- **New Goal form**: text, type (achievement/attribute), optional deadline, optional "why it matters," research-live toggle (on by default).
- **Current plan view**: rendered schedule grid + backlog list from `Plan.md`.
- **Agent picker** + "Generate now" button for on-demand runs.
- **Run history**: last N runs (timestamp, agent, status), so failed/errored runs are visible, not silent.
- Existing Goals page gets a link into each goal's research doc under `/plan`.

## Automation — Hermes cron (not a new systemd timer)

The box already runs a daily 5 AM job this way ("Dave daily research and content cycle" — `hermes cron`, `0 5 * * *`, `--no-agent`, script stdout delivered directly), so this reuses that exact pattern instead of introducing new infrastructure:

1. **`~/.hermes/scripts/jarvis-plan-refresh.sh`** — `curl -s -X POST http://127.0.0.1:3737/api/plan/generate -d '{"agent":"claude"}'`. Scheduled via `hermes cron create "0 4 * * *" --script jarvis-plan-refresh.sh --no-agent --deliver local --name "Jarvis Plan Refresh"` — runs silently an hour before the brief, no message sent.
2. **`~/.hermes/scripts/jarvis-daily-brief.sh`** — `curl -s http://127.0.0.1:3737/api/brief/text`. Scheduled via `hermes cron create "0 5 * * *" --script jarvis-daily-brief.sh --no-agent --deliver whatsapp --name "Jarvis Daily Brief"` — script stdout (the plain-text brief) is delivered directly to Tiaan's WhatsApp DM, no LLM pass needed since the reasoning already happened in step 1.

If a cron hit lands while the app is mid-rebuild (observed to happen periodically on this box), that single run's curl fails; it's logged via `hermes cron runs`, and the next scheduled run or a manual "Generate now" recovers — not a hard dependency on split-second reliability.

**Known risk:** `hermes-gateway.service` (which WhatsApp delivery depends on) is currently crash-looping — exited with a TEMPFAIL status and auto-restarted 3 times over the last few days per `journalctl -u hermes-gateway`. This should be investigated/fixed before the daily brief can be relied on to actually arrive; flagged here rather than assumed away.

## Error handling
Agent CLI failures, timeouts, and malformed plan JSON all surface as a visible error state on `/plan` (with raw agent output available) rather than failing silently. Cron script failures are visible via `hermes cron runs`.

## Out of scope for v1 (explicitly deferred, not forgotten)
- Real calendar (Google Calendar etc.) integration — `Schedule.md` is the v1 source of truth for fixed commitments.
- The actual list of attribute goals (James Bond, "ultimate trader," etc.) — Tiaan will provide these; the system just needs to support the goal `type: attribute` correctly.
- Fixing the `hermes-gateway` crash-loop itself (separate, pre-existing issue).
