#!/usr/bin/env python3
"""Price-list cards stay valid and do not turn into a file store."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_prices  # noqa: E402


class PriceLists(unittest.TestCase):
    def test_cards_load_without_schema_errors(self):
        cards, errors = validate_prices.load_cards()
        self.assertEqual(errors, [], f"ошибки схемы прайс-листов: {errors[:10]}")
        self.assertGreater(len(cards), 0, "нет карточек прайс-листов")

    def test_urls_are_unique(self):
        cards, _ = validate_prices.load_cards()
        urls = [card["url"] for card in cards.values()]
        self.assertEqual(len(urls), len(set(urls)), "повторяющиеся url")

    def test_no_downloaded_price_files_in_repository(self):
        binaries = [
            path for path in (ROOT / "prices").rglob("*")
            if path.suffix.lower() in {".pdf", ".xls", ".xlsx", ".doc", ".docx"}
        ]
        self.assertEqual(binaries, [], f"в prices/ не должно быть файлов: {binaries[:5]}")

    def test_generated_index_matches_cards(self):
        cards, _ = validate_prices.load_cards()
        index_path = ROOT / "prices/index.json"
        self.assertTrue(index_path.is_file(), "prices/index.json не собран")
        import json

        index = json.loads(index_path.read_text(encoding="utf-8"))
        self.assertEqual(len(index), len(cards))
        self.assertEqual({row["id"] for row in index}, set(cards))
        self.assertTrue(all(row.get("summary") for row in index))
        self.assertTrue(all(isinstance(row.get("groups"), list) for row in index))

    def test_every_card_has_summary_file(self):
        cards, errors = validate_prices.load_cards()
        self.assertEqual(errors, [], f"ошибки схемы прайс-листов: {errors[:10]}")
        broken = [
            cid for cid, card in cards.items()
            if not (ROOT / card["summary"]).is_file()
        ]
        self.assertEqual(broken, [], f"нет выжимки для карточек: {broken[:10]}")

    def test_summary_groups_match_card(self):
        cards, errors = validate_prices.load_cards()
        self.assertEqual(errors, [], f"ошибки схемы прайс-листов: {errors[:10]}")
        for cid, card in cards.items():
            text = (ROOT / card["summary"]).read_text(encoding="utf-8")
            groups_block = text.split("## Группы", 1)[1].split("## Что внутри", 1)[0]
            listed = [
                line[2:].strip()
                for line in groups_block.splitlines()
                if line.startswith("- ")
            ]
            self.assertEqual(listed, card["groups"], f"{cid}: выжимка не совпадает с карточкой")


if __name__ == "__main__":
    unittest.main()
