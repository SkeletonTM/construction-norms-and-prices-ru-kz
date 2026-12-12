#!/usr/bin/env python3
"""Regression tests for the catalog search CLI."""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import find  # noqa: E402


class SearchFilter(unittest.TestCase):
    def test_unchecked_card_is_hidden_without_all(self):
        with redirect_stdout(io.StringIO()) as output:
            code = find.main(["70407"])
        self.assertEqual(code, 1)
        self.assertIn("ничего не найдено", output.getvalue())

    def test_all_shows_unchecked_card(self):
        with redirect_stdout(io.StringIO()) as output:
            code = find.main(["70407", "--all"])
        self.assertEqual(code, 0)
        self.assertIn("catalog/kz/gost-r-70407-2022.yaml", output.getvalue())

    def test_explicit_status_shows_unchecked_card(self):
        with redirect_stdout(io.StringIO()) as output:
            code = find.main(["70407", "--status", "не_проверено"])
        self.assertEqual(code, 0)
        self.assertIn("catalog/kz/gost-r-70407-2022.yaml", output.getvalue())


if __name__ == "__main__":
    unittest.main()
