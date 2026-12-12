#!/usr/bin/env python3
"""Regression tests for status and identity matching in check_status.py."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_status  # noqa: E402


class StatusChecks(unittest.TestCase):
    def test_row_matches_accepts_exact_kind_and_number(self):
        card = {"kind": "ГОСТ", "number": "2405-88"}
        row = {"doc": "ГОСТ 2405-88", "date": "01.01.1988", "status": "действует"}
        self.assertTrue(check_status.row_matches(card, row))

    def test_row_matches_rejects_different_kind_prefix(self):
        card = {"kind": "ГОСТ", "number": "2405-88"}
        row = {"doc": "ГОСТ Р 2405-88", "date": "01.01.1988", "status": "действует"}
        self.assertFalse(check_status.row_matches(card, row))

    def test_row_matches_rejects_longer_number(self):
        card = {"kind": "ГОСТ", "number": "2405-88"}
        row = {"doc": "ГОСТ 2405-880", "date": "01.01.1988", "status": "действует"}
        self.assertFalse(check_status.row_matches(card, row))

    def test_row_matches_accepts_title_after_number(self):
        card = {"kind": "ГОСТ", "number": "2405-88"}
        row = {"doc": "ГОСТ 2405-88 Приборы измерительные", "date": "01.01.1988", "status": "действует"}
        self.assertTrue(check_status.row_matches(card, row))

    def test_row_matches_accepts_parentheses_and_en_dash(self):
        card = {"kind": "ГОСТ", "number": "2405-88"}
        row = {"doc": "ГОСТ 2405–88 (Приборы измерительные)", "date": "01.01.1988", "status": "действует"}
        self.assertTrue(check_status.row_matches(card, row))

    def test_row_matches_accepts_gost_r_with_title(self):
        card = {"kind": "ГОСТ Р", "number": "2405-88"}
        row = {"doc": "ГОСТ Р 2405-88 Приборы", "date": "01.01.1988", "status": "действует"}
        self.assertTrue(check_status.row_matches(card, row))

    def test_acceptance_is_not_an_active_status(self):
        self.assertNotEqual(check_status.STATUS_WORDS.get("принят"), "действует")

    def test_prg_status_keeps_the_whole_phrase(self):
        page = (
            "<div>Информация о документе</div>"
            "<span>Статус:</span><span>Не действует</span>"
            "<span>Дата последнего изменения:</span>"
        )
        original = check_status.fetch
        check_status.fetch = lambda url, data=None, timeout=30: page
        try:
            info = check_status.prg_status(1)
        finally:
            check_status.fetch = original
        self.assertEqual(info["status"], "Не действует")

    def test_prg_doc_ids_accepts_case_and_slash_variants(self):
        card = {"sources": [
            {"url": "https://prg.kz/Document/?doc_id=35922550"},
            {"url": "https://prg.kz/document?doc_id=31222933"},
            {"url": "https://prg.kz/document/?doc_id=35464258"},
            {"url": "https://example.com/other"},
        ]}
        self.assertEqual(check_status.prg_doc_ids(card), [35922550, 31222933, 35464258])

    def test_prg_status_reads_active_with_intro_date(self):
        page = ("<div>Информация о документе</div>"
                "<span>Статус:</span><span>Действующий</span>"
                "<span>введен в действие с 06 ноября 2023</span>"
                "<span>Дата последнего изменения:</span>")
        original = check_status.fetch
        check_status.fetch = lambda url, data=None, timeout=30: page
        try:
            info = check_status.prg_status(1)
        finally:
            check_status.fetch = original
        self.assertEqual(info["status"], "Действующий")
        self.assertEqual(info["since"], "2023-11-06")

    def protect_info_for(self, page):
        original = check_status.fetch
        check_status.fetch = lambda url, data=None, timeout=30: page
        try:
            return check_status.protect_info("https://protect.gost.ru/x")
        finally:
            check_status.fetch = original

    def test_protect_info_reads_active_badge_and_date(self):
        page = (
            "<h1>ГОСТ Р 1-2020 Название</h1><span>Действует</span>"
            "<div>Дата введения в действие 01.02.2021</div>"
            "<div>Обозначение заменяемого - Обозначение заменяющего - "
            "Отменен в части -</div>"
        )
        info = self.protect_info_for(page)
        self.assertEqual(info["status"], "действует")
        self.assertEqual(info["introduced"], "2021-02-01")

    def test_protect_info_reads_replaced_badge(self):
        page = (
            "<h1>ГОСТ Р 1-2015 Название</h1><span>Заменен</span>"
            "<div>Дата введения в действие 01.03.2016</div>"
        )
        info = self.protect_info_for(page)
        self.assertEqual(info["status"], "заменён")
        self.assertEqual(info["introduced"], "2016-03-01")

    def test_compare_status_accepts_repealed_equivalence(self):
        card = {"status": "отменён"}
        self.assertIsNone(check_status.compare_status(card, "заменён"))

    def test_compare_status_accepts_partially_active(self):
        card = {"status": "частично_действует"}
        self.assertIsNone(check_status.compare_status(card, "действует"))


if __name__ == "__main__":
    unittest.main()
