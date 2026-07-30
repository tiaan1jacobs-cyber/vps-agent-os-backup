# Composio Setup Plan for TrulyBlue Marketing OS

Composio is an optional connector layer. It should connect apps; it should not become the brain of the system.

## Roles

- Hermes: boss/orchestrator.
- Python: reliable engine and safety gates.
- SQLite: local memory.
- Composio: connector to outside apps like Instagram/Facebook/Sheets/Gmail if useful.
- Meta Graph API: preferred long-term official posting + analytics route if Composio is not needed.

## Current status

- Google Drive is already connected directly through Hermes/Python.
- Composio is not needed for Drive right now.
- Composio can be tested later for Instagram/Facebook posting or approval notifications.

## Secret handling

Do not commit real API keys.

Create a local `.env` file from `.env.example`:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
cp .env.example .env
```

Then edit `.env` and add the real value:

```text
COMPOSIO_API_KEY=...
```

`.env` is ignored by git.

## Setup check

Run:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
/opt/anaconda3/bin/python scripts/check_composio_setup.py
```

Possible outputs:

- `COMPOSIO_API_KEY_MISSING`: add the key to `.env`.
- `COMPOSIO_SDK_MISSING`: install the Composio SDK.
- `COMPOSIO_SETUP_PRESENT`: key exists and SDK imports.

## Where Composio fits later

The future posting domino chain is:

```text
approved post
→ dry-run payload
→ Composio or Meta API
→ publish
→ save post ID/link
→ collect analytics
```

Composio must only be called after:

1. Quality checker passes.
2. Post state is `approved`.
3. Dry-run publisher passes.
4. Media file exists.
5. Scheduled time has arrived.

## Do not use Composio yet for live posting

Before live posting, build:

1. Content analyser.
2. Controlled AI writer.
3. Review packs.
4. Media preparation.
5. Approval states.
6. Scheduler.
7. Dry-run publisher.

Only then connect Composio to real posting.
