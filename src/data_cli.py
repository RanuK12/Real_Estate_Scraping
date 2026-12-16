"""
CLI entry point for the Data Scraping Gig.

Usage::

    python -m src.data_cli scrape --url <url> --selector <css> \
        --field title:h2 --field price:.price --format csv --output data/

    python -m src.data_cli scrape --url <url> --selector .item \
        --field name:.name --field value:.value --format json --output data/
"""

import argparse
import sys
from typing import Dict, List

from .data_scraper import DataScraper


def parse_fields(field_args: List[str]) -> Dict[str, str]:
    """Parse --field name:selector arguments into a dict."""
    fields: Dict[str, str] = {}
    for arg in field_args:
        if ":" not in arg:
            print(f"Invalid field spec '{arg}': use name:selector", file=sys.stderr)
            sys.exit(1)
        name, selector = arg.split(":", 1)
        fields[name.strip()] = selector.strip()
    return fields


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Data Scraping Gig — Ranuk IT Solutions"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="Scrape structured data from a URL")
    scrape.add_argument("--url", required=True, help="Base URL to scrape")
    scrape.add_argument(
        "--selector", required=True, help="CSS selector for items"
    )
    scrape.add_argument(
        "--field",
        action="append",
        default=[],
        help="Field spec as name:selector (repeatable)",
    )
    scrape.add_argument(
        "--max-pages", type=int, default=1, help="Max pages to scrape (default 1)"
    )
    scrape.add_argument(
        "--next-page-selector", default=None, help="CSS selector for next-page link"
    )
    scrape.add_argument(
        "--format", choices=["csv", "json", "xlsx"], default="csv",
        help="Export format (default csv)",
    )
    scrape.add_argument(
        "--output", default="data/", help="Output directory (default data/)"
    )
    scrape.add_argument(
        "--filename", default=None, help="Output filename without extension"
    )
    scrape.add_argument(
        "--request-delay", type=float, default=0.0,
        help="Delay between requests in seconds",
    )
    scrape.add_argument(
        "--use-stealth", action="store_true",
        help="Use stealth browser fallback",
    )

    args = parser.parse_args()

    if args.command == "scrape":
        fields = parse_fields(args.field)
        if not fields:
            print("At least one --field is required", file=sys.stderr)
            sys.exit(1)

        scraper = DataScraper(
            base_url=args.url,
            request_delay=args.request_delay,
            use_stealth=args.use_stealth,
        )

        data = scraper.scrape(
            selector=args.selector,
            fields=fields,
            max_pages=args.max_pages,
            next_page_selector=args.next_page_selector,
        )

        path = scraper.export_data(
            data=data,
            format=args.format,
            output=args.output,
            filename=args.filename,
        )
        print(f"Done. {len(data)} records exported to {path}")


if __name__ == "__main__":
    main()
