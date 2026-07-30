from __future__ import annotations

import argparse

import uvicorn

from trulyblue_os.dashboard_api import create_dashboard_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Dave dashboard API for the TrulyBlue browser UI.")
    parser.add_argument("--db", default="data/trulyblue.sqlite", help="SQLite workflow database path")
    parser.add_argument("--reports", default="reports", help="Reports root used for execution history and media previews")
    parser.add_argument("--repo-root", default=".", help="Repo root used to resolve preview files")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    app = create_dashboard_app(db_path=args.db, reports_root=args.reports, repo_root=args.repo_root)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
