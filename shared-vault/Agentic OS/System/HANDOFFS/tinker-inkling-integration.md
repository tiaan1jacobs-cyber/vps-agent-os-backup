# Handoff — Inkling through Tinker

- **Provider:** Thinking Machines Tinker
- **OpenAI-compatible endpoint:** `https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1`
- **Model:** `thinkingmachines/Inkling`
- **Secret environment variable:** `TINKER_API_KEY`
- **OpenCode model selector:** `tinker/thinkingmachines/Inkling`
- **Agent OS agent:** `Inkling (Tinker)`

## Implemented

- Tinker key stored only in the VPS Hermes secret environment and active `business` profile.
- OpenCode global provider config created at `/root/.config/opencode/opencode.json`.
- OpenCode launcher loads the VPS secret environment without putting the key in JSON.
- Agent OS Agent Room now exposes Inkling (Tinker).
- Inkling avatar added so the Agent Room UI renders correctly.
- Agent OS build passed and service restarted successfully.

## Verification

- Tinker endpoint was reachable from the VPS.
- The authenticated request reached Tinker and returned HTTP 402, not an authentication or model error.
- Tinker response: account `TanFoamyBuffalo13` is blocked by billing status and requires balance at `https://tinker.thinkingmachines.ai/billing/balance`.
- Agent OS `/api/room` returned the Inkling agent and the live `/room` page rendered successfully.

## Blocker

Tinker inference is not free and is currently blocked until the Tinker account has a billing balance. No successful model generation was claimed.

## Security

The API key is not stored in this note, OpenCode JSON, or any shared Markdown file. Rotate the key after setup because it was pasted into chat.
