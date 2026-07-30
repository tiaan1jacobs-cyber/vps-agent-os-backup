# TrulyBlue Marketing OS

Local-first marketing agent foundation for TrulyGroup / TrulyBlue.

Current goal:

1. Read Google Drive content metadata.
2. Build a local content/asset database.
3. Generate review-ready Instagram/Facebook content packs later.
4. Keep approval before any posting.

## Commands

Run tests:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/pytest tests -q
```

Scan the Drive source content folder:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/python scripts/scan_drive.py --folder fbi_trulyblue
```

Scan the organized TrulyBlue system folder:

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/python scripts/scan_drive.py --folder trulyblue
```
