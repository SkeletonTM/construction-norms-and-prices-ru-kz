#!/usr/bin/env python3
"""Build prices/README.md and prices/index.json from YAML cards."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PRICES = ROOT / "prices"
CARDS = PRICES / "kz"

FORMAT_LABEL = {
    "pdf": "PDF",
    "xls": "XLS",
    "xlsx": "XLSX",
    "doc": "DOC",
    "docx": "DOCX",
    "html": "HTML",
}
ACCESS_LABEL = {"free": "свободно", "restricted": "ограничено"}


def load() -> list[dict]:
    cards = []
    for path in sorted(CARDS.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["_path"] = str(path.relative_to(ROOT))
        cards.append(data)
    return cards


def sort_key(card: dict):
    date = card.get("date") or ""
    return (card.get("category", ""), not bool(date), _neg_date(date), card.get("supplier", ""), card.get("title", ""))


def _neg_date(date: str) -> str:
    # Descending date order without converting to a datetime (partial dates allowed).
    return "".join(chr(0x10FFFF - ord(ch)) for ch in date)


def cell(value) -> str:
    return str(value or "-").replace("|", "\\|")


def main() -> int:
    cards = load()
    if not cards:
        print(f"нет карточек: {CARDS}", file=sys.stderr)
        return 1

    cards.sort(key=sort_key)
    actual = sum(1 for c in cards if c.get("status") == "актуален")
    archive = sum(1 for c in cards if c.get("status") == "архив")
    restricted = sum(1 for c in cards if c.get("access") == "restricted")

    index = []
    for card in cards:
        index.append(
            {
                "id": card["id"],
                "supplier": card["supplier"],
                "title": card["title"],
                "category": card["category"],
                "format": card["format"],
                "date": card.get("date"),
                "status": card.get("status"),
                "access": card.get("access"),
                "url": card["url"],
                "source_page": card.get("source_page"),
                "summary": card.get("summary"),
                "groups": card.get("groups", []),
                "path": card["_path"],
            }
        )
    (PRICES / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# Прайс-листы и сметы Казахстана",
        "",
        "Сгенерировано из YAML-карточек командой `python3 scripts/build_price_index.py`. "
        "Правьте карточки, а не этот файл.",
        "",
        f"Всего: **{len(cards)}** - актуальных: **{actual}**, архивных: **{archive}**; "
        f"с ограниченным доступом: **{restricted}**.",
        "",
        "Ссылки ведут на первоисточники. PDF и таблицы в репозитории не хранятся. "
        "Архивные прайсы и сметы помечены отдельно и не предназначены для текущих расчётов. "
        "Выжимки по группам - в `prices/summaries/`.",
        "",
    ]

    by_category: dict[str, list[dict]] = {}
    for card in cards:
        by_category.setdefault(card["category"], []).append(card)

    for category, group in sorted(by_category.items()):
        lines += [
            f"## {category} ({len(group)})",
            "",
            "| Поставщик | Прайс-лист | Группы | Дата | Формат | Доступ | Карточка |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for card in group:
            title = card["title"].replace("|", "\\|")
            url = card["url"].replace(")", "%29").replace("(", "%28")
            date = cell(card.get("date"))
            fmt = FORMAT_LABEL.get(card["format"], card["format"].upper())
            access = ACCESS_LABEL.get(card.get("access"), cell(card.get("access")))
            status = " (архив)" if card.get("status") == "архив" else ""
            groups = [str(g).replace("|", "\\|") for g in (card.get("groups") or [])]
            groups_cell = "; ".join(groups[:3]) + (f"; +{len(groups) - 3}" if len(groups) > 3 else "")
            if not groups_cell:
                groups_cell = "-"
            lines.append(
                f"| {cell(card['supplier'])} | [{title}](<{url}>){status} | {groups_cell} | {date} | {fmt} | {access} | "
                f"[карточка](kz/{card['id']}.yaml) · [выжимка](summaries/{card['id']}.md) |"
            )
        lines.append("")

    lines += [
        "## Источники",
        "",
        "- [Dozor](https://dozor.kz/prays-list/) - розничные и акционные прайс-листы.",
        "- [SADI.KZ](https://sadi.kz/Price/PriceOffers) - сводные предложения поставщиков стройматериалов.",
        "- [PRG](https://prg.kz/) - официальные сметные цены и прейскуранты Казахстана; доступ по подписке.",
        "",
        "Проверка ссылок: `python3 scripts/validate_prices.py --links`.",
        "",
    ]
    (PRICES / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"прайс-листов: {len(cards)}; актуальных: {actual}; архивных: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
