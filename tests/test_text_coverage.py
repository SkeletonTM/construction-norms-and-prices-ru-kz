#!/usr/bin/env python3
"""kind=text coverage rule for working cards (ARAI parity step 1).

Rule is by class (status + kind in sources + notes marker), never by id
list and never by a live snapshot of which cards happen to lack text
today. Synthetic cards exercise each branch; the live catalog is only
checked through the same class rule.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate  # noqa: E402


def make_card(**over):
    card = {
        "_path": Path("catalog/kz/test-1-2000.yaml"),
        "_dir": "kz",
        "id": "test-1-2000",
        "kind": "ГОСТ",
        "number": "1-2000",
        "title": "Тестовый документ. Технические условия",
        "jurisdiction": "kz",
        "status": "действует",
        "scope": ["obshchie"],
        "sources": [{"url": "https://example.org/doc", "kind": "статус"}],
        "updated": "2026-12-12",
    }
    card.update(over)
    return card


class WorkingCardTextCoverage(unittest.TestCase):
    def check(self, card):
        errs, _warns = validate.check_card(card, {card["id"]: card})
        return errs

    def test_working_card_without_text_source_fails(self):
        errs = self.check(make_card())
        self.assertTrue(
            any("kind=текст" in e for e in errs),
            f"ожидалась ошибка покрытия kind=текст, получено: {errs}",
        )

    def test_working_card_with_text_source_passes(self):
        card = make_card(sources=[
            {"url": "https://example.org/doc", "kind": "статус"},
            {"url": "https://example.org/full.pdf", "kind": "текст"},
        ])
        self.assertFalse(any("kind=текст" in e for e in self.check(card)))

    def test_partially_active_card_without_text_also_fails(self):
        errs = self.check(make_card(status="частично_действует"))
        self.assertTrue(any("kind=текст" in e for e in errs))

    def test_paid_full_text_note_satisfies_rule(self):
        card = make_card(notes="Полный текст — платное издание КазСтандарта, здесь только статус.")
        self.assertFalse(any("kind=текст" in e for e in self.check(card)))

    def test_nonworking_status_does_not_require_text(self):
        for status in ("заменён", "отменён", "не_введён", "не_проверено"):
            card = make_card(status=status)
            if status == "заменён":
                card["superseded_by"] = "test-2-2001"
                other = make_card(id="test-2-2001", number="2-2001")
                other["_path"] = Path("catalog/kz/test-2-2001.yaml")
                other["supersedes"] = ["test-1-2000"]
                errs, _ = validate.check_card(card, {card["id"]: card, other["id"]: other})
            elif status == "не_проверено":
                card["todo"] = True
                errs = self.check(card)
            else:
                errs = self.check(card)
            self.assertFalse(
                any("kind=текст" in e for e in errs),
                f"статус {status} не должен требовать kind=текст: {errs}",
            )

    def test_no_aggregator_text_sources(self):
        # ARAI and similar corpora are pointer indexes, never kind=текст
        # sources (global constraint of the parity plan). Class rule by
        # host, not by card id.
        for bad_host in ("arai.build",):
            card = make_card(sources=[{"url": f"https://{bad_host}/x", "kind": "текст"}])
            errs = self.check(card)
            self.assertTrue(any("агрегатор" in e.lower() for e in errs), errs)

    def test_no_internal_provenance_codes_in_notes(self):
        # Internal work codes (project/task ids, pipeline names) are not
        # catalog content: notes state document purpose and registry
        # provenance only. Class rule over the notes text, not by card id.
        for junk in ("Запись добавлена из цикла wiring-schemes (СИ-31-2026-СС5): статус Действует",
                     "добавлено агентом в задаче TICKET-123"):
            card = make_card(notes=junk)
            errs = self.check(card)
            self.assertTrue(any("notes" in e.lower() and "внутренн" in e.lower() for e in errs), errs)

    def test_clean_notes_pass(self):
        card = make_card(notes="Статус Действует подтверждён бейджем protect.gost.ru 2026-12-15; "
                               "полный текст — платное официальное издание.")
        errs = self.check(card)
        self.assertFalse(any("notes" in e.lower() and "внутренн" in e.lower() for e in errs), errs)

    def test_live_catalog_satisfies_coverage_rule(self):
        cards, load_errors = validate.load_cards()
        self.assertEqual(load_errors, [])
        bad = []
        for card in cards.values():
            errs, _ = validate.check_card(card, cards)
            bad += [e for e in errs if "kind=текст" in e]
        self.assertEqual(bad, [], f"рабочие карточки без kind=текст: {bad[:10]}")


if __name__ == "__main__":
    unittest.main()
