# Install Dave Marketing OS

## Supported computer or server

- macOS or Ubuntu Linux with Python 3.11 or newer
- Node.js/npm
- Hermes Desktop/CLI
- Internet access during installation

## Install

1. Extract the Dave installer package.
2. On macOS, double-click `install_dave.command`. On Linux, run `scripts/install_dave.sh --target /opt/Dave-Marketing-OS --no-start` as root.
3. The macOS default is `~/Applications/Dave-Marketing-OS`; the TrulyBlue VPS uses `/opt/Dave-Marketing-OS`.
4. Connect Google Drive and Instagram in Composio on this computer.
5. Verify that Instagram resolves to `@truly_group_south_africa` before enabling live publishing.

The fresh installation starts in `dry_run` mode. Credentials, OAuth tokens and Hermes authentication are never included in the package.

## Start and stop

```bash
~/Applications/Dave-Marketing-OS/scripts/start_dave_os.sh
~/Applications/Dave-Marketing-OS/scripts/stop_dave_os.sh
```

Open: http://127.0.0.1:5173/

## Schedule

The installer creates two Hermes Cron jobs:

- 07:00 local time daily: force fresh research and run the full worker chain.
- every 15 minutes: check only approved, scheduled and due posts.

On a UTC VPS, set `DAVE_DAILY_CRON="0 5 * * *"` when running `scripts/install_dave_scheduler.sh` so the daily cycle starts at 07:00 South Africa time. Linux API/dashboard services are installed with `scripts/install_dave_systemd.sh` and bind to localhost by default.

## Safety

A fresh installation cannot publish live until its own Composio connections are authorised and the verified Instagram account matches `truly_group_south_africa`. Review, approval and scheduling gates remain active.
