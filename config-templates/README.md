# Configuration templates

Live secret files are intentionally excluded. Recreate them on the VPS with the required values:

- `/root/.hermes/.env` and profile `.env` files
- `/root/.hermes/profiles/*/auth.json`
- `/root/.omniroute/.env` and `storage.sqlite`
- `/etc/jarvis-os/*.env`
- Dave `.env` files

The systemd files in `../systemd/` document which services consume which environment files.
