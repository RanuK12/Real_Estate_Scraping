"""Tests del gig de scraping de datos (src/data_scraper.py)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from src.data_scraper import DataScraper, DataRow, ScrapedDataset


class TestDataScraper(unittest.TestCase):
    def setUp(self) -> None:
        self.scraper = DataScraper()

    def test_clean_text_elimina_espacios_extra(self) -> None:
        self.assertEqual(DataScraper._clean_text("  hola   mundo  "), "hola mundo")
        self.assertEqual(DataScraper._clean_text(""), "")
        self.assertEqual(DataScraper._clean_text(None), "")

    def test_parse_number_con_punto_miles(self) -> None:
        self.assertEqual(DataScraper._parse_number("1.234,56"), 1234.56)
        self.assertEqual(DataScraper._parse_number("1,234.56"), 1234.56)
        self.assertEqual(DataScraper._parse_number("150000"), 150000.0)
        self.assertIsNone(DataScraper._parse_number("no es número"))

    def test_extract_tables_devuelve_columnas_y_filas(self) -> None:
        html = """
        <table>
          <tr><th>Producto</th><th>Precio</th></tr>
          <tr><td>Laptop</td><td>1.200,00</td></tr>
          <tr><td>Mouse</td><td>25,50</td></tr>
        </table>
        """
        datasets = self.scraper.extract_tables(html)
        self.assertEqual(len(datasets), 1)
        ds = datasets[0]
        self.assertEqual(ds.columns, ["Producto", "Precio"])
        self.assertEqual(len(ds.rows), 2)
        self.assertEqual(ds.rows[0].fields["Producto"], "Laptop")
        self.assertEqual(ds.rows[0].fields["Precio"], "1.200,00")

    def test_extract_list_items_devuelve_texto(self) -> None:
        html = "<ul><li>Item uno</li><li>Item dos</li></ul>"
        ds = self.scraper.extract_list_items(html)
        self.assertEqual(ds.columns, ["texto", "url"])
        self.assertEqual(len(ds.rows), 2)
        self.assertEqual(ds.rows[0].fields["texto"], "Item uno")

    def test_export_csv_crea_archivo(self, tmp_path=None) -> None:
        import tempfile, os
        ds = ScrapedDataset(
            source_url="https://ejemplo.com",
            title="Test",
            columns=["a", "b"],
            rows=[DataRow(fields={"a": "1", "b": "2"})],
        )
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            path = f.name
        try:
            self.scraper.export_csv(ds, path)
            with open(path, encoding="utf-8") as f:
                contenido = f.read()
            self.assertIn("a,b", contenido)
            self.assertIn("1,2", contenido)
        finally:
            os.unlink(path)

    def test_export_json_crea_archivo(self) -> None:
        import tempfile, os, json
        ds = ScrapedDataset(
            source_url="https://ejemplo.com",
            title="Test",
            columns=["a"],
            rows=[DataRow(fields={"a": "1"})],
        )
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            self.scraper.export_json(ds, path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["title"], "Test")
            self.assertEqual(len(data["rows"]), 1)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
