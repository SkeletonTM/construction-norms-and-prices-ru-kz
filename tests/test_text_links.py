#!/usr/bin/env python3
"""Unit tests for check_text_links body verification (step 2).

Synthetic fixtures only: no live network. The checker must distinguish
body-with-designation (ok), body-without-designation (discrepancy),
fetch errors/timeouts, and soft-host pages that are never probed.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_text_links as ctl  # noqa: E402


class BodyHit(unittest.TestCase):
    def test_designation_variants_hit(self):
        card = {"number": "4.02-01-2011"}
        for text in (
            "СН РК 4.02-01-2011 Отопление",
            "4.02 01 2011 text",
            "4.02–01–2011 text",
        ):
            with self.subTest(text=text):
                self.assertTrue(ctl.body_hit(card, text))

    def test_missing_designation_misses(self):
        card = {"number": "4.02-01-2011"}
        self.assertFalse(ctl.body_hit(card, "совсем другой документ 9.99-99-9999"))

    def test_int_number_does_not_crash(self):
        card = {"number": 405}
        self.assertTrue(ctl.body_hit(card, "приказ № 405 от 17 августа 2021"))
        self.assertFalse(ctl.body_hit(card, "приказ № 406"))


class CheckOne(unittest.TestCase):
    CARD = {"id": "x-1", "number": "1-2000", "sources": [
        {"url": "https://example.org/doc", "kind": "текст"},
    ]}

    def test_ok_when_body_has_designation(self):
        with patch.object(ctl.check_status, "fetch", return_value="<html>1-2000 текст</html>"):
            verdict, why = ctl.check_one(self.CARD, "https://example.org/doc")
        self.assertEqual(verdict, "ok")
        self.assertIn("designation present", why)

    def test_discrepancy_when_body_lacks_designation(self):
        with patch.object(ctl.check_status, "fetch", return_value="<html>чужой текст</html>"):
            verdict, _why = ctl.check_one(self.CARD, "https://example.org/doc")
        self.assertEqual(verdict, "discrepancy")

    def test_timeout_counts_as_error_not_discrepancy(self):
        with patch.object(ctl.check_status, "fetch", side_effect=TimeoutError("timed out")):
            verdict, why = ctl.check_one(self.CARD, "https://example.org/doc")
        self.assertEqual(verdict, "error")
        self.assertIn("TimeoutError", why)

    def test_soft_hosts_are_never_probed(self):
        for url in (
            "https://docs.cntd.ru/document/573697256",
            "https://web.archive.org/web/20200101000000id_/https://example.org/x",
        ):
            with self.subTest(url=url):
                with patch.object(ctl.check_status, "fetch") as fetch:
                    verdict, _why = ctl.check_one(self.CARD, url)
                fetch.assert_not_called()
                self.assertEqual(verdict, "skipped")


class ReportShape(unittest.TestCase):
    def test_report_counts_three_numbers(self):
        results = [
            ("ok", "a"), ("ok", "b"), ("discrepancy", "c"),
            ("error", "d"), ("skipped", "e"),
        ]
        rep = ctl.summarize(results)
        self.assertEqual(rep["checked"], 4)  # ok(2)+discrepancy(1)+error(1); skipped excluded
        self.assertEqual(rep["discrepancies"], 1)
        self.assertEqual(rep["errors"], 1)
        self.assertEqual(rep["ok"], 2)
        self.assertEqual(rep["skipped"], 1)


if __name__ == "__main__":
    unittest.main()
