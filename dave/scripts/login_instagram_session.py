#!/usr/bin/env python3
"""One-time Instagram login helper for Dave's Instaloader session.

Run this manually in a terminal to create a saved session file that Dave's
competitor research worker can reuse without re-entering the password:

    PYTHONPATH=. python3 scripts/login_instagram_session.py

The session is saved to ~/.config/instaloader/session-<username>.
After that, Dave's competitor research script uses it automatically.
"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

import instaloader


def main() -> None:
    loader = instaloader.Instaloader(
        quiet=True,
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
    )
    username = input("Instagram username: ").strip()
    if not username:
        print("No username entered. Aborting.")
        sys.exit(1)
    password = getpass.getpass("Instagram password (input hidden): ")
    if not password:
        print("No password entered. Aborting.")
        sys.exit(1)

    try:
        loader.login(username, password)
    except Exception as exc:
        print(f"LOGIN_FAILED: {str(exc)[:400]}")
        sys.exit(2)

    session_dir = Path.home() / ".config" / "instaloader"
    session_dir.mkdir(parents=True, exist_ok=True)
    session_file = session_dir / f"session-{username}"
    loader.save_session_to_file(session_file)
    print(f"LOGIN_OK session saved to {session_file}")
    print("Dave can now scrape public competitor profiles without re-login.")


if __name__ == "__main__":
    main()
