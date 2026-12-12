#!/usr/bin/env python3
"""Step 5: agent norm-lookup protocol doc must exist and cover the loop."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "agent-norm-lookup.md"


class AgentProtocolDoc(unittest.TestCase):
    def test_doc_exists_and_covers_loop(self):
        self.assertTrue(DOC.is_file(), "docs/agent-norm-lookup.md отсутствует")
        text = DOC.read_text(encoding="utf-8")
        for needle in (
            "find.py",
            "kind=текст",
            "kind=архив",
            "extract_table.py",
            "check_text_links.py",
            "Цитата",          # verbatim-quote requirement
            "в корпусе по ссылке нет",  # honest not-found wording
            "status",          # status comes from the card, not summary
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
