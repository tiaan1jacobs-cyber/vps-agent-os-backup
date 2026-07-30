#!/usr/bin/env python3
"""Build a portable, secret-safe Dave installer archive."""
from __future__ import annotations

import hashlib
import json
import re
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PACKAGE = DIST / "dave-marketing-os-installer.tar.gz"
EXCLUDED_PARTS = {".git", ".venv", ".run", "node_modules", "dist", "__pycache__", ".pytest_cache"}
EXCLUDED_NAMES = {
    ".env",
    "auth.json",
    "dave_runtime.json",
    "credentials.json",
    "token.json",
    "secrets.json",
    "client_secret.json",
}
SENSITIVE_SUFFIXES = {".key", ".pem", ".p12", ".pfx"}
SECRET_PATTERNS = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"(?i)(?:api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}"),
]


def included(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if any(part in EXCLUDED_PARTS for part in rel.parts):
        return False
    if path.name in EXCLUDED_NAMES or path.name.startswith(".env."):
        return False
    return path.suffix.casefold() not in SENSITIVE_SUFFIXES


def scan_file(path: Path) -> bool:
    if path.stat().st_size > 2_000_000:
        return True
    try:
        data = path.read_bytes()
    except OSError:
        return True
    return not any(pattern.search(data) for pattern in SECRET_PATTERNS)


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    files = [path for path in ROOT.rglob("*") if path.is_file() and included(path)]
    blocked = [str(path.relative_to(ROOT)) for path in files if not scan_file(path)]
    if blocked:
        raise SystemExit("Potential secrets detected; installer not built. Review: " + ", ".join(blocked))
    with tarfile.open(PACKAGE, "w:gz") as archive:
        for path in sorted(files):
            archive.add(path, arcname=Path("Dave-Marketing-OS") / path.relative_to(ROOT), recursive=False)
    digest = hashlib.sha256(PACKAGE.read_bytes()).hexdigest()
    PACKAGE.with_suffix(PACKAGE.suffix + ".sha256").write_text(f"{digest}  {PACKAGE.name}\n", encoding="utf-8")
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "archive": str(PACKAGE),
        "file_count": len(files),
        "sha256": digest,
        "credentials_included": False,
        "fresh_install_publish_mode": "dry_run",
    }
    (DIST / "dave-installer-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
