#!/usr/bin/env python3
"""Archival price cards are history: their links must not gate CI.

probe_links must skip cards with status 'архив' entirely (not even
probe them). Active cards keep the old rules: 404/410 are errors,
bot-walls and outages are warnings.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_prices  # noqa: E402


def _card(cid, status, url):
    return {"id": cid, "status": status, "url": url, "source_page": None}


class PriceLinkChecks(unittest.TestCase):
    def test_archival_card_links_are_not_probed(self):
        cards = {"a": _card("a", "архив", "https://example.org/dead.pdf")}
        with patch.object(validate_prices, "link_status", return_value=(404, "")) as probe:
            checked, errors, warnings = validate_prices.probe_links(cards)
        self.assertEqual(probe.call_count, 0)
        self.assertEqual(checked, 0)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_active_card_dead_link_is_still_error(self):
        cards = {"a": _card("a", "актуален", "https://example.org/dead.pdf")}
        with patch.object(validate_prices, "link_status", return_value=(404, "")):
            checked, errors, warnings = validate_prices.probe_links(cards)
        self.assertEqual(checked, 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(warnings, [])

    def test_shared_url_probed_once_for_active_only(self):
        url = "https://example.org/shared.pdf"
        cards = {
            "old": _card("old", "архив", url),
            "new": _card("new", "актуален", url),
        }
        with patch.object(validate_prices, "link_status", return_value=(200, "")) as probe:
            checked, errors, warnings = validate_prices.probe_links(cards)
        self.assertEqual(checked, 1)
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
