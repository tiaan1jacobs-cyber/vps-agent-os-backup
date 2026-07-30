# TrulyBlue Marketing OS — Agent Rules

This repository builds Dave, a local-first autonomous marketing system for TrulyBlue / Truly Group.

## Before Dave work

1. Read `/Users/Topg/Documents/trulyblue-marketing-os/DAVE.md` once.
2. Use its question-to-file routing table; do not scan the entire repository unless the requested area is absent from the map.
3. Read the exact source files and current reports named by the route.

## Engineering rules

- Use Hermes as the orchestrator and Python for deterministic work.
- Use AI only for controlled writing/research when the current pipeline requires it.
- Prefer targeted `patch` edits and compact test output.
- Before declaring work done, run:

```bash
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/pytest tests -q
```

- Keep `DAVE.md` and `trulyblue_os/dave_system_registry.py` accurate when workers, handoffs, runners or safety rules change.
- Run `scripts/update_dave_context.py` after current runtime state changes.
- Do not expose secrets.
- Do not modify Google Drive originals unless explicitly requested.
- Do not auto-post. Live posting requires approval, a due scheduled record, a passed dry-run, and the verified Instagram account.

## Shared VPS Brain

For cross-agent context, read the canonical shared state before meaningful work:

- `/srv/obsidian-vault/AGENTS.md`
- `/srv/obsidian-vault/Agentic OS/System/SYSTEM-MAP.md`
- `/srv/obsidian-vault/Agentic OS/System/CURRENT-STATE.md`
- `/srv/obsidian-vault/Agentic OS/System/ACTIVE-TASKS.md`

After meaningful work, write a concise handoff with result, evidence, blockers, and next action under `/srv/obsidian-vault/Agentic OS/System/HANDOFFS/`. Keep raw transcripts, credentials, and session databases in their native locations.
