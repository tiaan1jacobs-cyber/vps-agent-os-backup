# Hermes Setup for TrulyBlue Marketing OS

This project uses Hermes as the boss/orchestrator.

## What Hermes does

Hermes will:

1. Run the Drive scanner.
2. Run Python scripts.
3. Ask AI for controlled writing/research when needed.
4. Check results.
5. Create review packs.
6. Later schedule approved posts.
7. Later collect analytics and write learning reports.

## What Hermes should not do yet

Hermes must not:

- auto-post live content yet
- delete or change Google Drive originals
- expose secrets
- publish drafts without approval

## Current machine status

Hermes is installed on this Mac.
Google Drive OAuth is connected.
Project path:

```text
/Users/Topg/Documents/trulyblue-marketing-os
```

## Important commands

Run tests:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/pytest tests -q
```

Scan raw content Drive folder:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/python scripts/scan_drive.py --folder fbi_trulyblue
```

Scan organized TrulyBlue Drive folder:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/python scripts/scan_drive.py --folder trulyblue
```

## Tool choices

- Hermes: boss and scheduler.
- Python: exact work.
- SQLite: memory.
- Google Drive API: read client files.
- ChatGPT/Hermes AI: write/research only when controlled.
- Pillow: image editing later.
- FFmpeg: video editing later.
- Meta Graph API: posting and analytics later.
- Codex: optional code helper only.
