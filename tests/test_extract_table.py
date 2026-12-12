#!/usr/bin/env python3
"""Synthetic tests for extract_table (step 4): colspan/rowspan handling."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_table as et  # noqa: E402

HTML = """
<html><head><title>Таблица 3</title></head><body>
<h2>Ширина проездов</h2>
<table>
  <tr><th colspan="2">Категория здания</th><th>Ширина, м</th></tr>
  <tr><td rowspan="2">Жилые</td><td>до 9 этажей</td><td>3,5</td></tr>
  <tr><td>свыше 9 этажей</td><td>4,2</td></tr>
  <tr><td>Прочие</td><td>—</td><td>6,0</td></tr>
</table>
</body></html>
"""


class ExtractTables(unittest.TestCase):
    def test_colspan_and_rowspan_expand_to_grid(self):
        tables = et.extract_tables(HTML)
        self.assertEqual(len(tables), 1)
        rows = tables[0]
        self.assertEqual(rows[0], ["Категория здания", "Категория здания", "Ширина, м"])
        self.assertEqual(rows[1], ["Жилые", "до 9 этажей", "3,5"])
        self.assertEqual(rows[2], ["Жилые", "свыше 9 этажей", "4,2"])
        self.assertEqual(rows[3], ["Прочие", "—", "6,0"])

    def test_markdown_escapes_pipes_and_keeps_header(self):
        md = et.to_markdown(et.extract_tables(HTML), title="Ширина проездов", source="https://example.org/t")
        self.assertIn("Источник: https://example.org/t", md)
        self.assertIn("| Категория здания | Категория здания | Ширина, м |", md)
        self.assertIn("| --- | --- | --- |", md)
        self.assertIn("| Жилые | свыше 9 этажей | 4,2 |", md)

    def test_no_table_returns_empty_list(self):
        self.assertEqual(et.extract_tables("<p>нет таблиц</p>"), [])


if __name__ == "__main__":
    unittest.main()
