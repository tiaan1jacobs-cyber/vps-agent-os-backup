from __future__ import annotations

import os
from pathlib import Path


def load_local_env(project_root: Path) -> None:
    env_path = project_root / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    load_local_env(project_root)
    api_key = os.getenv("COMPOSIO_API_KEY", "")
    if not api_key:
        raise SystemExit("COMPOSIO_API_KEY_MISSING: add it to .env")
    if api_key.startswith("your_"):
        raise SystemExit("COMPOSIO_API_KEY_PLACEHOLDER: replace the .env.example value")
    try:
        import composio  # noqa: F401
    except Exception:
        raise SystemExit("COMPOSIO_SDK_MISSING: install the Composio Python SDK before using it")
    print("COMPOSIO_SETUP_PRESENT: API key is set and Python SDK imports")


if __name__ == "__main__":
    main()
