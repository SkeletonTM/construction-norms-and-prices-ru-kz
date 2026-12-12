#!/usr/bin/env python3
"""Keep documentation in sync with validation constants."""
import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate  # noqa: E402


def kinds_literal_values():
    tree = ast.parse((ROOT / "scripts/validate.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "KINDS" for t in node.targets
        ):
            return [e.value for e in node.value.elts if isinstance(e, ast.Constant)]
    raise AssertionError("KINDS assignment not found")


def scope_help_string():
    tree = ast.parse((ROOT / "scripts/find.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
            if not any(isinstance(a, ast.Constant) and a.value == "--scope" for a in node.args):
                continue
            for kw in node.keywords:
                if kw.arg == "help" and isinstance(kw.value, ast.Constant):
                    return kw.value.value
    raise AssertionError("--scope help not found")


class DocsConsistency(unittest.TestCase):
    def test_schema_scope_table_matches_validator(self):
        text = (ROOT / "_schema.md").read_text(encoding="utf-8")
        section = text.split("### Разделы (`scope`)", 1)[1].split("\n## ", 1)[0]
        codes = set(re.findall(r"^\| `([a-z]+)` \|", section, re.M))
        self.assertEqual(
            codes, validate.SCOPES,
            f"таблица scope не совпадает с SCOPES: {sorted(codes ^ validate.SCOPES)}",
        )

    def test_index_builder_statuses_match_validator(self):
        text = (ROOT / "scripts/build_index.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        order = None
        mark_keys = None
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            names = {target.id for target in node.targets if isinstance(target, ast.Name)}
            if "STATUS_ORDER" in names and isinstance(node.value, ast.List):
                order = [item.value for item in node.value.elts if isinstance(item, ast.Constant)]
            if "STATUS_MARK" in names and isinstance(node.value, ast.Dict):
                mark_keys = {key.value for key in node.value.keys if isinstance(key, ast.Constant)}
        self.assertIsNotNone(order, "STATUS_ORDER not found in build_index.py")
        self.assertIsNotNone(mark_keys, "STATUS_MARK not found in build_index.py")
        self.assertEqual(set(order), validate.STATUSES)
        self.assertEqual(len(order), len(set(order)), "STATUS_ORDER contains duplicates")
        self.assertEqual(mark_keys, validate.STATUSES)

    def test_schema_status_table_matches_validator(self):
        text = (ROOT / "_schema.md").read_text(encoding="utf-8")
        section = text.split("## Статусы", 1)[1].split("\n## ", 1)[0]
        statuses = set(re.findall(r"^\| `([^`]+)` \|", section, re.M))
        self.assertEqual(
            statuses, validate.STATUSES,
            f"таблица статусов не совпадает с STATUSES: {sorted(statuses ^ validate.STATUSES)}",
        )

    def test_find_scope_help_has_no_unknown_code(self):
        help_text = scope_help_string()
        tokens = set(re.findall(r"\b[a-z][a-z0-9]*\b", help_text))
        self.assertNotIn("tz", tokens, f"в --scope help есть неизвестный код: {help_text}")
        self.assertIn("_schema.md", help_text)
        self.assertTrue(tokens & validate.SCOPES, f"в --scope help нет примеров кодов: {help_text}")

    def test_known_duplicate_kz_number_keeps_distinct_cards(self):
        cards, errors = validate.load_cards()
        self.assertEqual(errors, [], f"ошибки загрузки карточек: {errors}")
        matches = [
            card for card in cards.values()
            if card.get("jurisdiction") == "kz"
            and card.get("kind") == "СН РК"
            and card.get("number") == "3.02-20-2011"
        ]
        self.assertEqual(
            {card["id"] for card in matches},
            {"sn-rk-3.02-20-2011-smart-control", "sn-rk-3.02-20-2011-cultural-venues"},
        )
        self.assertEqual(
            {card["title"] for card in matches},
            {"Системы интеллектуального управления зданиями. Нормы проектирования", "Культурно-зрелищные учреждения"},
        )

    def test_kinds_literal_has_no_duplicates(self):
        values = kinds_literal_values()
        self.assertEqual(len(values), len(set(values)), f"KINDS содержит дубликаты: {values}")

    def test_schema_kind_list_matches_validator(self):
        text = (ROOT / "_schema.md").read_text(encoding="utf-8")
        row = next(line for line in text.splitlines() if line.startswith("| `kind` |"))
        documented = set(re.findall(r"`([^`]+)`", row)) - {"kind"}
        self.assertEqual(
            documented, set(validate.KINDS),
            f"список kind в _schema.md не совпадает с validate.KINDS: {sorted(documented ^ set(validate.KINDS))}",
        )


    def test_every_card_has_summary_file(self):
        cards, errors = validate.load_cards()
        self.assertEqual(errors, [], f"ошибки загрузки карточек: {errors}")
        broken = [cid for cid, card in cards.items()
                  if not card.get('summary') or not (ROOT / card['summary']).is_file()]
        self.assertFalse(broken, f"нет краткого содержания для карточек: {broken[:10]}")

    def test_no_duplicate_source_urls(self):
        cards, errors = validate.load_cards()
        self.assertEqual(errors, [], f"ошибки загрузки карточек: {errors}")
        duplicated = []
        for cid, card in cards.items():
            urls = [src.get("url") for src in card.get("sources") or [] if src.get("url")]
            if len(urls) != len(set(urls)):
                duplicated.append(cid)
        self.assertFalse(duplicated, f"повторяются URL источников: {duplicated[:10]}")

    def test_guides_cover_every_scope(self):
        text = (ROOT / "docs/guides.md").read_text(encoding="utf-8")
        for code in validate.SCOPES:
            self.assertIn(f'id="guide-{code}"', text, f"docs/guides.md missing scope guide: {code}")

    def test_guides_list_only_active_cards(self):
        text = (ROOT / "docs/guides.md").read_text(encoding="utf-8")
        cards, errors = validate.load_cards()
        self.assertEqual(errors, [], f"ошибки загрузки карточек: {errors}")
        leaked = [
            cid for cid, card in cards.items()
            if card.get("status") in ("заменён", "отменён", "не_введён", "не_проверено")
            and f"/{cid}.yaml" in text
        ]
        self.assertFalse(leaked, f"docs/guides.md содержит недействующие карточки: {leaked[:10]}")


if __name__ == "__main__":
    unittest.main()
