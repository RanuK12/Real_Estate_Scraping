<<<<<<< HEAD
"""Gig: scraping de datos estructurados.

Extrae tablas y listados de cualquier página HTML y los normaliza a filas
listas para exportar (CSV/JSON/Excel). Pensado como servicio reutilizable
para clientes que necesitan datos de sitios sin API pública.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DataRow:
    """Una fila de datos extraída de una tabla o listado."""

    fields: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.fields)


@dataclass
class ScrapedDataset:
    """Resultado de un scraping de datos: filas + metadatos."""

    source_url: str
    title: str = ""
    rows: list[DataRow] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    scraped_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_url": self.source_url,
            "title": self.title,
            "columns": self.columns,
            "rows": [r.to_dict() for r in self.rows],
            "scraped_at": self.scraped_at,
        }


class DataScraper:
    """Extrae tablas y listados de una página HTML y los normaliza."""

    def __init__(self, timeout: int = 30, max_retries: int = 3) -> None:
        self.timeout = timeout
        self.max_retries = max_retries

    # ------------------------------------------------------------------ #
    # Normalización
    # ------------------------------------------------------------------ #
    @staticmethod
    def _clean_text(value: str) -> str:
        """Limpia espacios y caracteres de control de una celda."""
        return re.sub(r"\s+", " ", value or "").strip()

    @staticmethod
    def _parse_number(value: str) -> float | None:
        """Intenta convertir una celda a número (acepta miles y decimales).

        Soporta ambos formatos:
          - "1.234,56" (punto = miles, coma = decimal, formato AR/EU)
          - "1,234.56" (coma = miles, punto = decimal, formato US)
        El separador que aparece ÚLTIMO es el decimal; el otro es miles.
        """
        s = value.strip()
        if not s:
            return None

        tiene_punto = "." in s
        tiene_coma = "," in s

        if tiene_punto and tiene_coma:
            # El separador más a la derecha es el decimal
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif tiene_coma and not tiene_punto:
            pos = s.rfind(",")
            despues = s[pos + 1:]
            if len(despues) == 3 and despues.isdigit():
                s = s.replace(",", "")  # coma = miles
            else:
                s = s.replace(",", ".")  # coma = decimal
        elif tiene_punto and not tiene_coma:
            pos = s.rfind(".")
            despues = s[pos + 1:]
            if len(despues) == 3 and despues.isdigit():
                s = s.replace(".", "")  # punto = miles
            # si no, punto = decimal: dejar como está

        s = re.sub(r"[^\d.\-]", "", s)
        try:
            return float(s)
        except ValueError:
            return None

    # ------------------------------------------------------------------ #
    # Extracción
    # ------------------------------------------------------------------ #
    def extract_tables(self, html: str) -> list[ScrapedDataset]:
        """Extrae todas las tablas <table> del HTML como datasets."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        datasets: list[ScrapedDataset] = []

        for table in soup.find_all("table"):
            headers = [
                self._clean_text(th.get_text()) for th in table.find_all("th")
            ]
            if not headers:
                # Primera fila como cabecera si no hay <th>
                first_tr = table.find("tr")
                if first_tr:
                    headers = [
                        self._clean_text(td.get_text())
                        for td in first_tr.find_all(["td", "th"])
                    ]

            rows: list[DataRow] = []
            for tr in table.find_all("tr")[1 if headers else 0 :]:
                cells = [self._clean_text(td.get_text()) for td in tr.find_all("td")]
                if not cells:
                    continue
                row = DataRow()
                for idx, cell in enumerate(cells):
                    col_name = headers[idx] if idx < len(headers) else f"col_{idx}"
                    row.fields[col_name] = cell
                rows.append(row)

            if not headers:
                headers = [f"col_{i}" for i in range(len(rows[0].fields))] if rows else []

            datasets.append(
                ScrapedDataset(
                    source_url="",
                    title="Tabla extraída",
                    columns=headers,
                    rows=rows,
                )
            )

        return datasets

    def extract_list_items(
        self, html: str, selector: str = "li", item_selector: str | None = None
    ) -> ScrapedDataset:
        """Extrae una lista de ítems (<li> o cualquier selector) como dataset."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "html.parser")
        target = soup.select(item_selector) if item_selector else soup.find_all(selector)

        rows: list[DataRow] = []
        for element in target:
            text = self._clean_text(element.get_text())
            if not text:
                continue
            row = DataRow()
            row.fields["texto"] = text
            # Si hay enlace, capturar href
            link = element.find("a", href=True)
            if link:
                row.fields["url"] = link["href"]
            rows.append(row)

        return ScrapedDataset(
            source_url="",
            title="Listado extraído",
            columns=["texto", "url"],
            rows=rows,
        )

    # ------------------------------------------------------------------ #
    # Exportación
    # ------------------------------------------------------------------ #
    def export_csv(self, dataset: ScrapedDataset, path: str) -> None:
        """Exporta un dataset a CSV."""
        columns = dataset.columns or list(dataset.rows[0].fields.keys()) if dataset.rows else []
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for row in dataset.rows:
                writer.writerow(row.to_dict())

    def export_json(self, dataset: ScrapedDataset, path: str) -> None:
        """Exporta un dataset a JSON."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dataset.to_dict(), f, ensure_ascii=False, indent=2)

    def export_xlsx(self, dataset: ScrapedDataset, path: str) -> None:
        """Exporta un dataset a Excel (requiere openpyxl)."""
        try:
            import openpyxl  # type: ignore
        except ImportError as exc:  # pragma: no cover - depende de openpyxl
            raise ImportError(
                "openpyxl no está instalado. Ejecutá: pip install openpyxl"
            ) from exc

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = dataset.title[:31] or "datos"
        columns = dataset.columns or list(dataset.rows[0].fields.keys()) if dataset.rows else []
        ws.append(columns)
        for row in dataset.rows:
            ws.append([row.fields.get(c, "") for c in columns])
        wb.save(path)
=======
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
>>>>>>> ca07a47bf4ef020b344927ef6eecf2138f179202
