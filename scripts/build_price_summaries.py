#!/usr/bin/env python3
"""Regenerate prices/summaries/*.md group blocks from price cards.

Summaries are generated artifacts: ``## Группы`` and ``## Что внутри`` are
derived from the card fields (supplier, category, date, format, groups,
url, checked). Other sections in a summary (e.g. ``## Архивная копия``
from add_archive_links.py, or hand-written notes) are preserved.

The earlier one-off extractor is gone from the repo; this generator only
renders what cards already state, so groups can never drift from cards
silently (test_price_lists enforces the equality).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PRICES = ROOT / "prices" / "kz"

FORMAT_LABEL = {}
ACCESS_LABEL = {}


def cell(v):
    return "не указана" if v in (None, "") else str(v)


def render(card):
    groups = card.get("groups") or []
    lines = [
        f"# {card['title']} - выжимка",
        "",
        f"- Поставщик: {card['supplier']}",
        f"- Категория: {card['category']}",
        f"- Дата: {cell(card.get('date'))}",
        f"- Формат: {str(card['format']).upper()}",
        f"- Источник: [{card['url']}]({card['url']})",
        f"- Проверено: {cell(card.get('checked'))}",
        f"- Карточка: [{card['id']}](../kz/{card['id']}.yaml)",
        "",
        "## Группы",
        "",
    ]
    if groups:
        lines += [f"- {g}" for g in groups]
        lines += [
            "",
            "## Что внутри",
            "",
            "Из файла/страницы извлечены перечисленные выше группы. Это структурная выжимка, "
            "а не пересказ цен: конкретные позиции и стоимость смотрите в первоисточнике.",
            "",
        ]
    else:
        lines += [
            "Структурированные группы в файле или на странице не распознаны.",
            "",
            "Откройте первоисточник: группы могут быть в таблицах без заголовков или требовать OCR.",
            "",
            "## Что внутри",
            "",
            "Текстовые группы не извлечены. В карточке сохранены только реквизиты и ссылка; "
            "не выдавайте этот раздел за полное содержание файла.",
            "",
        ]
    return "\n".join(lines)


TEMPLATE_INSIDE = (
    "Из файла/страницы извлечены перечисленные выше группы. Это структурная выжимка, "
    "а не пересказ цен: конкретные позиции и стоимость смотрите в первоисточнике."
)
TEMPLATE_INSIDE_EMPTY = (
    "Текстовые группы не извлечены. В карточке сохранены только реквизиты и ссылка; "
    "не выдавайте этот раздел за полное содержание файла."
)


def merge(old_text, rendered, card):
    """Regenerate header/groups; preserve hand-written section bodies.

    ``## Что внутри`` bodies that differ from the template sentences are
    treated as curated prose (estimate caveats, dead-link notes) and kept.
    """
    if not old_text:
        return rendered.rstrip() + "\n"
    custom_inside = ""
    parts = re.split(r"(?m)^(## .+)$", old_text)
    keep = []
    for i in range(1, len(parts), 2):
        title = parts[i].strip()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        if title == "## Группы":
            continue
        if title == "## Что внутри":
            text = body.strip()
            if text not in (TEMPLATE_INSIDE, TEMPLATE_INSIDE_EMPTY):
                custom_inside = text
            # extra paragraphs after the template sentence are curated too
            keep.append(("__INSIDE__", body))
            continue
        keep.append((title, body))
    if custom_inside:
        # use the curated body verbatim (it already contains its sentences)
        inside_block = "## Что внутри\n\n" + keep_body(keep).lstrip("\n")
        rendered = re.sub(
            r"## Что внутри\n.*?(?=\n## |\Z)", inside_block.rstrip() + "\n",
            rendered, flags=re.S,
        )
        rendered = rendered.rstrip() + "\n"
        extras = [t + b for t, b in keep if t != "__INSIDE__"]
        if extras:
            rendered = rendered.rstrip() + "\n\n" + "".join(extras).rstrip() + "\n"
        return rendered
    extras = [t + b for t, b in keep if t != "__INSIDE__"]
    out = rendered.rstrip() + "\n"
    if extras:
        out = out.rstrip() + "\n\n" + "".join(extras).rstrip() + "\n"
    return out


def keep_body(keep):
    for title, body in keep:
        if title == "__INSIDE__":
            return body
    return ""


def main(argv=None):
    changed = 0
    for path in sorted(PRICES.glob("*.yaml")):
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        sp = ROOT / (card.get("summary") or f"prices/summaries/{card['id']}.md")
        old = sp.read_text(encoding="utf-8") if sp.is_file() else ""
        sp.parent.mkdir(parents=True, exist_ok=True)
        new = merge(old, render(card), card)
        if new != old:
            sp.write_text(new, encoding="utf-8")
            changed += 1
    print(f"обновлено выжимок: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
