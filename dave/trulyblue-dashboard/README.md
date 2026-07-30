# TrulyBlue · Dave — Marketing Ops Dashboard

A local-first review-and-control dashboard for **Dave**, the AI marketing operator behind the
TrulyBlue eyewear brand. Dave prepares social content autonomously; nothing posts live without
human approval.

**Workflow:** `draft → review → approved → scheduled → posted / failed` (+ `blocked`, `rejected`)

## Run it

```bash
cd trulyblue-dashboard
npm install
npm run dev        # http://localhost:5173
```

## Pages

| Route | Purpose |
|---|---|
| `/` | Dashboard — stats, "Today from Dave", activity, next post, system status |
| `/approvals` | Review desk — cards + detail drawer, filters (status/type/window), search |
| `/queue` | Approved items needing a slot + day-by-day scheduled timeline, reschedule/unschedule |
| `/history` | Execution log — dry-run vs live, posted/failed/blocked, error & blocker detail panel |
| `/client` | Client review mode — simplified wording, one item at a time, no system jargon |
| `/system` | Dave agent health, publish safety mode, integrations |

## Structure

```
src/
├── api/client.js          # ONLY file that knows where data comes from
├── data/                  # seed sample data (mirrors future SQLite rows)
├── lib/                   # status machine, date formatting
├── store/                 # ContentContext (reducer, immutable), ToastContext
├── components/
│   ├── layout/            # Sidebar, AppLayout, PageHeader
│   ├── ui/                # StatusBadge, MediaPreview, Thumb, Drawer, FilterBar,
│   │                      # ScheduleField, CommentsPanel, StatCard, EmptyState, Icons
│   ├── ApprovalCard.jsx
│   └── ApprovalDrawer.jsx
├── pages/                 # one file per route
└── styles/                # tokens → base → layout → components → pages
```

## Connecting the FastAPI backend

1. Start FastAPI on `:8000` — Vite already proxies `/api` there (`vite.config.js`).
2. In `src/api/client.js` set `USE_BACKEND = true`.
3. Implement:

```
GET    /api/approvals                 -> list[ApprovalItem]
PATCH  /api/approvals/{workflow_id}   -> ApprovalItem   (status, scheduled_for, note)
GET    /api/executions                -> list[ExecutionItem]
GET    /api/system                    -> SystemStatus
```

### ApprovalItem (SQLite table `approvals`)

```json
{
  "workflow_id": "TB-0703-R1",
  "asset_name": "Pacific Aviator — Golden Hour Reel",
  "status": "review",
  "post_type": "reel",
  "posting_window": "Evening · 6–9 PM",
  "generation_mode": "auto_remix",
  "hook": "...", "caption": "...", "cta": "...",
  "hashtags": ["#TrulyBlue"],
  "cover_text": "GOLDEN HOUR, UPGRADED",
  "reason": "why Dave picked it",
  "preview_image_url": "https://…",
  "preview_video_url": null,
  "scheduled_for": null,
  "created_at": "ISO-8601",
  "updated_at": "ISO-8601",
  "notes": [{ "author": "You|Dave|Client", "text": "…", "at": "ISO-8601" }]
}
```

### ExecutionItem (table `executions`)

```json
{
  "id": "ex_1012",
  "workflow_id": "TB-0701-P1",
  "asset_name": "…",
  "platform": "Instagram",
  "publish_mode": "dry_run | live",
  "status": "posted | failed | blocked",
  "executed_at": "ISO-8601",
  "scheduled_for": "ISO-8601",
  "remote_post_id": "ig_… | null",
  "error": "string | null",
  "external_blocker": "string | null"
}
```

Front-end state changes (`approve`, `reject`, `requestChanges`, `setSchedule`, `addNote`)
already call `persistApproval()` — in mock mode it's a no-op; with the backend attached the
same calls PATCH the row.

## Notes

- Sample images hotlink Unsplash; every preview has a branded fallback if loading fails.
- The video preview uses a public sample MP4 as a placeholder.
- Client review mode is chrome-free by design — share `http://<host>:5173/client`.
