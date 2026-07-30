from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.market_research import (
    DEFAULT_QUERIES,
    analyse_market_patterns,
    collect_market_research,
    collect_source_research,
    write_market_research_files,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run real external market research for TrulyBlue.")
    parser.add_argument("--output", default="reports/market_research/latest")
    parser.add_argument("--max-results-per-query", type=int, default=4)
    parser.add_argument("--query", action="append", help="Extra or replacement research query. Repeat for multiple queries.")
    parser.add_argument("--source-url", action="append", help="Known competitor/source URL to inspect directly. Repeat for multiple URLs.")
    args = parser.parse_args()

    queries = args.query or DEFAULT_QUERIES
    sources = collect_market_research(queries, max_results_per_query=args.max_results_per_query)
    if args.source_url:
        sources.extend(collect_source_research(args.source_url))
    brief = analyse_market_patterns(sources)
    written = write_market_research_files(brief, Path(args.output))
    print(
        json.dumps(
            {
                "status": "market_research_created",
                "queries": queries,
                "sources": len(sources),
                "recommendations": len(brief["content_recommendations"]),
                **written,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
