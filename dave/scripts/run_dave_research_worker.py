from __future__ import annotations

import argparse
from pathlib import Path

from trulyblue_os.dave_research_worker import run_research_worker
from trulyblue_os.market_research import fetch_bing_html


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave research worker")
    parser.add_argument("--db", default="data/trulyblue.sqlite")
    parser.add_argument("--output-dir", default="reports/market_research/latest")
    parser.add_argument("--query", action="append", dest="queries")
    parser.add_argument("--max-results-per-query", type=int, default=5)
    parser.add_argument("--use-apify", action="store_true", help="Read-only Instagram research via Apify MCP")
    parser.add_argument("--apify-profiles", action="append", dest="apify_profiles")
    parser.add_argument("--apify-hashtags", action="append", dest="apify_hashtags")
    args = parser.parse_args()

    written = run_research_worker(
        db_path=Path(args.db),
        output_dir=Path(args.output_dir),
        queries=args.queries,
        fetcher=fetch_bing_html,
        max_results_per_query=args.max_results_per_query,
        use_composio_social=True,
        use_composio_drive=True,
        use_apify_social=args.use_apify,
        apify_profiles=args.apify_profiles,
        apify_hashtags=args.apify_hashtags,
    )
    print(f"research_json={written['json_path']}")
    print(f"research_markdown={written['markdown_path']}")


if __name__ == "__main__":
    main()
