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
