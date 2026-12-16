"""
Data Scraping Gig — Ranuk IT Solutions.

A reusable, production‑ready scraper for extracting structured data from
any website. Built on top of BaseScraper with retry logic, proxy rotation,
stealth fallback, and CSV/JSON/Excel export.

Typical usage::

    from src.data_scraper import DataScraper

    scraper = DataScraper(base_url="https://example.com")
    data = scraper.scrape(selector=".product", fields={"title": "h2", "price": ".price"})
    scraper.export_data(data, format="csv", output="data/")
"""

import csv
import json
import sys
from datetime import datetime
from typing import Optional, Dict, Any, List

from bs4 import BeautifulSoup

from .scraper import BaseScraper
from loguru import logger

logger.remove()
logger.add(sys.stderr, level="INFO", serialize=True)


class DataScraper(BaseScraper):
    """
    Generic data scraper for extracting structured fields from web pages.

    Extends BaseScraper to provide:
      • CSS-selector based field extraction
      • Multi-page pagination support
      • CSV / JSON / Excel export
      • Rate limiting and retry handling inherited from BaseScraper
    """

    def __init__(
        self,
        base_url: str,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 10,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
        proxies: Optional[List[str]] = None,
        use_stealth: bool = False,
        request_delay: float = 0.0,
    ) -> None:
        super().__init__(
            base_url=base_url,
            headers=headers,
            timeout=timeout,
            max_retries=max_retries,
            backoff_factor=backoff_factor,
            proxies=proxies,
            use_stealth=use_stealth,
            request_delay=request_delay,
        )

    def scrape(
        self,
        selector: str,
        fields: Dict[str, str],
        max_pages: int = 1,
        next_page_selector: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Extract structured data from one or more pages.

        Args:
            selector: CSS selector for the items to scrape.
            fields: Mapping of field_name -> CSS selector for extraction.
            max_pages: Maximum number of pages to scrape (default 1).
            next_page_selector: CSS selector for the "next page" link (optional).

        Returns:
            List of dicts, one per extracted item.
        """
        results: List[Dict[str, Any]] = []
        url = self.base_url
        page = 0

        while url and page < max_pages:
            page += 1
            logger.info(f"Scraping page {page}: {url}")

            html = self.fetch(url)
            if not html:
                logger.warning(f"Failed to fetch page {page}: {url}")
                break

            soup = BeautifulSoup(html, "html.parser")
            items = soup.select(selector)

            if not items:
                logger.warning(f"No items found on page {page} with selector '{selector}'")
                break

            for item in items:
                record: Dict[str, Any] = {}
                for field_name, field_selector in fields.items():
                    el = item.select_one(field_selector)
                    record[field_name] = el.get_text(strip=True) if el else None
                record["_scraped_at"] = datetime.utcnow().isoformat() + "Z"
                record["_source_url"] = url
                results.append(record)

            # Follow pagination if configured
            if next_page_selector and page < max_pages:
                next_el = soup.select_one(next_page_selector)
                url = next_el.get("href") if next_el and next_el.get("href") else None
                if url and not url.startswith("http"):
                    from urllib.parse import urljoin
                    url = urljoin(self.base_url, url)
            else:
                url = None

        logger.info(f"Scraped {len(results)} items across {page} page(s)")
        return results

    def export_data(
        self,
        data: List[Dict[str, Any]],
        format: str = "csv",
        output: str = "data/",
        filename: Optional[str] = None,
    ) -> str:
        """
        Export scraped data to CSV, JSON, or Excel.

        Args:
            data: List of dicts to export.
            format: One of 'csv', 'json', 'xlsx'.
            output: Output directory.
            filename: Optional custom filename (without extension).

        Returns:
            Path to the exported file.
        """
        import os

        os.makedirs(output, exist_ok=True)

        if not filename:
            filename = f"data_scrape_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        if format == "csv":
            path = os.path.join(output, f"{filename}.csv")
            if data:
                keys = list(data[0].keys())
                with open(path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    writer.writerows(data)
        elif format == "json":
            path = os.path.join(output, f"{filename}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        elif format == "xlsx":
            try:
                import pandas as pd
            except ImportError:
                raise ImportError("pandas and openpyxl are required for xlsx export")
            path = os.path.join(output, f"{filename}.xlsx")
            pd.DataFrame(data).to_excel(path, index=False)
        else:
            raise ValueError(f"Unsupported format: {format}. Use 'csv', 'json', or 'xlsx'.")

        logger.info(f"Exported {len(data)} records to {path}")
        return path
