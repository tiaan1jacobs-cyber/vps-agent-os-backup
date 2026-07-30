# Current System State

## Operating mode

The shared brain is hosted on the VPS. Agent OS reads this vault directly. Obsidian desktop is optional; the vault can be used through Agent OS and VPS tools.

## Working services

- Agent OS dashboard: active on port `3737`
- Paperclip: active on port `3100`
- Shared vault: configured as `/srv/obsidian-vault`

## Current facts

- Memory reads Markdown notes from this vault.
- Pipeline writes ideas and projects under `Agentic OS/Pipeline/items/`.
- Goals and Journal are Markdown files in `Agentic OS/`.
- Hermes, Codex, and Claude raw session stores remain separate.
- Cross-agent summaries belong in `System/HANDOFFS/`.

## Active blockers

- None recorded.

## Next coordination rule

Every meaningful agent task should end with a short handoff note containing evidence and a next action.
