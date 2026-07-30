# Dave posting diagnosis — 2026-07-23

## Result
Dave did not publish after approval because the approved workflow was not scheduled.

## Evidence
- SQLite: `data/trulyblue.sqlite` has 1 `approved` record and 0 `scheduled` records.
- Approved record: `GLASSES LENS WIPES 100'S X4.jpg`, workflow `de50f3f7-d386-4ed8-ab1d-323848b01fc2`, `scheduled_for` is empty.
- Latest posting report: `reports/posting_worker/latest/posting_worker.json` reports `queue_count: 0`, `result_count: 0`, no failures.
- Direct posting-worker run with live + Composio also returned `queue_count: 0`.
- Queue builder only reads SQLite rows with `status = 'scheduled'`; it intentionally ignores approved-but-unscheduled records.
- Hermes cron job `Dave approved post queue` is active and runs every 15 minutes; the scheduler is not the blocker.
- Runtime is configured for live Composio publishing and the expected account is `truly_group_south_africa`, but no Instagram call was attempted because the queue was empty.

## Blocker
Approval and scheduling are separate workflow states. The current approved item needs a due `scheduled_for` timestamp before Dave will queue it.

## Next action
Schedule the approved workflow through the dashboard schedule field or:
`PYTHONPATH=. python3 scripts/manage_dave_approval.py schedule de50f3f7-d386-4ed8-ab1d-323848b01fc2 --actor Tiaan --scheduled-for "<due ISO timestamp>"`
Then the every-15-minute publisher will evaluate it.
