# Dave standalone approval report fix — 2026-07-24

- Result: Fixed the generated standalone approval HTML so approval PATCH requests target `http://127.0.0.1:8000` when opened with `file://`; hosted dashboards remain route-relative.
- Root cause: The report used `fetch('/api/approvals/...')`. From a local file this does not reach Dave's API, so the browser badge changed but SQLite stayed unchanged.
- Evidence before fix: `reports/posting_worker/latest/posting_worker.json` had `queue_count: 0`, `result_count: 0`, `failure_count: 0`; SQLite had `scheduled=0`; live-mode repro made no Instagram call.
- Changes: `trulyblue_os/dave_approval.py`, `tests/test_dave_approval.py`; regenerated `/opt/Dave-Marketing-OS/reports/approval/latest/approval_dashboard.html`.
- Verification: 23 focused approval/dashboard tests passed; full suite 229 passed and 8 failed on pre-existing Linux environment assumptions (`/Users/Topg/...`, `/opt/homebrew/bin/ffmpeg`, `/opt/anaconda3/bin/python`).
- Safety: No production approval or Instagram post was created by this investigation.
- Next action: Reopen/refresh the regenerated approval report, click the approval action again, then verify the card is saved as `scheduled` before the next 15-minute publisher run.
