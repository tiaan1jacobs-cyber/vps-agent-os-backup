# Handoff — Shared VPS Brain Setup

- **From:** Agent OS setup
- **To:** Hermes, Codex, Claude, Dave, Paperclip, and future agents
- **Status:** complete
- **Task:** Create one shared VPS coordination layer for the Agent OS system.

## Result

Created the canonical shared vault at `/srv/obsidian-vault` and connected Agent OS to it. Added the system map, current state, decisions, active task queue, handoff template, and portable agent instructions.

## Evidence

- Vault: `/srv/obsidian-vault`
- Agent OS config: `/root/.agentic-os/config.json` with `vaultRoot=/srv/obsidian-vault`
- Agent OS Memory: reads the vault and reports 4 notes / 4 graph nodes
- Agent OS Pipeline: reports `available=true`
- Agent instructions updated in Dave, Agent OS, and Hermes workspaces
- Shared skill installed for Hermes, Codex, and Claude

## Blockers

None for the VPS-only setup. Obsidian desktop on a Mac is optional and not required for the shared brain.

## Next action

For every meaningful task, read `Agentic OS/System/CURRENT-STATE.md` and leave a concise handoff under `Agentic OS/System/HANDOFFS/`.
