# VPS Agent OS Backup

Private disaster-recovery snapshot for the VPS Agent OS environment.

## Included

- `agent-os/` — Agent OS source, scripts, docs, and package manifests
- `dave/` — Dave/TrulyBlue source, prompts, tests, rules, and selected reports
- `shared-vault/` — shared Obsidian-compatible coordination vault
- `systemd/` — relevant Jarvis, Hermes, OmniRoute, and Dave service definitions
- `config-templates/` — safe configuration templates only

## Intentionally excluded

Secrets, auth databases, API tokens, passwords, OAuth state, live `.env` files, SQLite databases, logs, dependency folders, Next.js build output, virtual environments, media caches, generated binary caches, and other runtime-only data are not stored here. See `EXCLUSIONS.json`.

## Restore outline

1. Provision Ubuntu and install the required runtime versions (Node 22, Python 3.11+, Ollama, Hermes, and service-specific CLIs).
2. Clone this private repository to a temporary restore directory.
3. Restore `agent-os/`, `dave/`, and `shared-vault/` to their authoritative VPS paths.
4. Recreate secret files from `config-templates/` and the service definitions; do not commit them.
5. Install dependencies from the package manifests and Python requirements.
6. Install/copy the systemd units, run `systemctl daemon-reload`, then enable services one at a time.
7. Verify credentials, service status, ports, and real API probes before declaring recovery complete.

This repository is a code/configuration backup, not a byte-for-byte disk image.
