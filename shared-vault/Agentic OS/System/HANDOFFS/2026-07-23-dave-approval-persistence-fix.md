# Dave approval persistence fix

- Result: Fixed the generated approval report so Approve/Reject/Request change buttons persist decisions through the local Dashboard API instead of only changing the browser badge.
- Root cause: `reports/approval/latest/approval_dashboard.html` was generated with a client-only `setStatus()` function; SQLite records stayed `needs_approval`, so the publisher correctly built an empty queue.
- Changes: `trulyblue_os/dave_approval.py` now sends PATCH requests with workflow ID and existing schedule; `trulyblue_os/dashboard_api.py` allows the local `file://` report to call the localhost API via CORS; regression coverage added.
- Evidence: 36 focused tests passed. Two unrelated legacy tests still fail because they hardcode the old Mac path `/Users/Topg/Documents/trulyblue-marketing-os`; this Linux checkout is `/opt/Dave-Marketing-OS`. Generated report markers verified, API restarted, CORS preflight returned `access-control-allow-origin: *`, and a live-mode queue check found `queue_count: 0` because no record has been approved.
- Safety: No content was approved and nothing was posted live.
- Next action: Review a card in the regenerated approval report or React dashboard, then click Approve & schedule for the specific post you want Dave to publish. The current cards include past recommended times, so choose a new future time unless an immediate post is explicitly intended.
