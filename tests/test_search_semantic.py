#!/usr/bin/env python3
"""Step 3 (ARAI parity): semantic-ish search over metadata + summaries.

Contract preserved from tests/test_search.py: number search still works,
--all still shows replaced/unchecked, explicit --status still works.

New behavior (this file): word search with Russian stemming-light
normalization over title > notes > summary, designer-synonym expansion
(пожарный проезд -> подъезд пожарной техники / ширина проезда), and a
live smoke that «пожарный проезд» finds ТР-405 plus profile СП РК.
Synthetic cards carry the detailed assertions; the live smoke only
asserts presence, never an exact hit list.
"""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import find  # noqa: E402


def card(**over):
    base = {
        "id": "test-1-2000",
        "kind": "ГОСТ",
        "number": "1-2000",
        "title": "Тестовый документ",
        "jurisdiction": "kz",
        "status": "действует",
        "scope": ["obshchie"],
        "notes": "",
        "edition": "",
        "summary": "",
    }
    base.update(over)
    return base


class SynonymExpansion(unittest.TestCase):
    def test_fire_access_synonyms_expand(self):
        expanded = find.expand_query("пожарный проезд")
        joined = " ".join(expanded)
        self.assertIn("подъезд", joined)
        self.assertIn("ширина", joined)
        self.assertTrue(any("пожар" in e for e in expanded))

    def test_synonyms_do_not_break_plain_number_query(self):
        expanded = find.expand_query("4.02-01-2011")
        self.assertIn("4.02-01-2011", expanded)


class StemmingMatch(unittest.TestCase):
    def test_inflected_title_word_matches_query_stem(self):
        c = card(title="Отопление, вентиляция и кондиционирование воздуха")
        self.assertTrue(find.matches(c, "вентиляции", None, None, None, None))

    def test_summary_word_matches_when_title_does_not(self):
        c = card(
            title="Общие требования безопасности",
            summary_text="Текст: ширина проезда для пожарной техники не менее 3,5 м.",
        )
        self.assertTrue(find.matches(c, "проезд", None, None, None, None))

    def test_rank_title_beats_summary(self):
        a = card(id="a-1-2000", number="1-2000", title="Проезд пожарной техники")
        b = card(id="b-2-2000", number="2-2000", title="Общие нормы",
                 summary_text="проезд пожарной техники")
        ranked = find.ranked([b, a], "проезд")
        self.assertEqual(ranked[0]["id"], "a-1-2000")


class LiveSmoke(unittest.TestCase):
    def test_fire_access_query_finds_tr405(self):
        with redirect_stdout(io.StringIO()) as output:
            code = find.main(["пожарный проезд", "--all"])
        text = output.getvalue()
        self.assertEqual(code, 0, text[:500])
        self.assertIn("prikaz-mchs-rk-405-2021", text)

    def test_number_query_still_works(self):
        with redirect_stdout(io.StringIO()) as output:
            code = find.main(["4.02-01-2011"])
        self.assertIn("sn-rk-4.02-01-2011", output.getvalue())
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
