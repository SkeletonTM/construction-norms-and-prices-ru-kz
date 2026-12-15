#!/usr/bin/env python3
"""Validate price-list cards under prices/kz and optionally probe their links."""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PRICES = ROOT / "prices"
CARDS = PRICES / "kz"

FORMATS = {"pdf", "xls", "xlsx", "doc", "docx", "html"}
STATUSES = {"актуален", "архив"}
ACCESS = {"free", "restricted"}
JURISDICTIONS = {"kz"}
CATEGORIES = {
    "ЖБИ и бетон",
    "Кровля и фасад",
    "Металлопрокат",
    "Кирпич и стеновые",
    "Пиломатериалы",
    "Изоляция",
    "Сухие смеси",
    "Инженерные системы",
    "Электрика",
    "Окна и двери",
    "Отделка",
    "Инструмент и крепёж",
    "Логистика",
    "Сметные цены",
    "Сводные прайс-листы",
    "Стройматериалы",
    "Разное",
}
REQUIRED = {
    "id", "supplier", "title", "category", "format", "date", "status",
    "access", "jurisdiction", "checked", "url", "summary", "groups",
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]*$")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
CHECKED_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_url(value) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urllib.parse.urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def check_card(card: dict, path: Path) -> list[str]:
    errors = []
    missing = REQUIRED - set(card)
    if missing:
        errors.append(f"нет обязательных полей: {', '.join(sorted(missing))}")
    cid = card.get("id")
    if cid != path.stem:
        errors.append(f"id {cid!r} не совпадает с именем файла {path.name!r}")
    if not isinstance(cid, str) or not ID_RE.match(cid):
        errors.append("id не соответствует ^[a-z0-9][a-z0-9.\\-]*$")
    if card.get("format") not in FORMATS:
        errors.append(f"неизвестный формат: {card.get('format')!r}")
    if card.get("status") not in STATUSES:
        errors.append(f"неизвестный статус: {card.get('status')!r}")
    if card.get("access") not in ACCESS:
        errors.append(f"неизвестный доступ: {card.get('access')!r}")
    if card.get("jurisdiction") not in JURISDICTIONS:
        errors.append(f"неизвестная юрисдикция: {card.get('jurisdiction')!r}")
    if card.get("category") not in CATEGORIES:
        errors.append(f"неизвестная категория: {card.get('category')!r}")
    if not is_url(card.get("url")):
        errors.append(f"url не http(s): {card.get('url')!r}")
    if card.get("source_page") is not None and not is_url(card.get("source_page")):
        errors.append(f"source_page не http(s): {card.get('source_page')!r}")
    summary = card.get("summary")
    expected_summary = f"prices/summaries/{cid}.md"
    if summary != expected_summary:
        errors.append(f"summary должен быть {expected_summary!r}: {summary!r}")
    elif not (ROOT / summary).is_file():
        errors.append(f"summary-файл не найден: {summary}")
    groups = card.get("groups")
    if not isinstance(groups, list) or not all(isinstance(g, str) and g.strip() for g in groups):
        errors.append(f"groups должен быть списком непустых строк: {groups!r}")
    elif len(groups) > 8:
        errors.append(f"groups: больше 8 групп ({len(groups)}); нужен верхнеуровневый список")
    elif len(groups) != len({g.lower() for g in groups}):
        errors.append("groups содержит повторы без учёта регистра")
    date = card.get("date")
    if date is not None and not (isinstance(date, str) and DATE_RE.match(date)):
        errors.append(f"date должен быть YYYY, YYYY-MM, YYYY-MM-DD или null: {date!r}")
    checked = card.get("checked")
    if not isinstance(checked, str) or not CHECKED_RE.match(checked):
        errors.append(f"checked должен быть YYYY-MM-DD: {checked!r}")
    if card.get("status") == "архив" and not date:
        errors.append("status: архив требует дату")
    return errors


def load_cards():
    cards = {}
    errors = []
    for path in sorted(CARDS.glob("*.yaml")):
        rel = path.relative_to(ROOT)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: не читается как YAML: {exc}")
            continue
        if not isinstance(data, dict):
            errors.append(f"{rel}: ожидался объект")
            continue
        for message in check_card(data, path):
            errors.append(f"{rel}: {message}")
        cid = data.get("id")
        if cid in cards:
            errors.append(f"{rel}: повтор id {cid!r}")
        else:
            cards[cid] = data
    return cards, errors


def link_status(url: str) -> tuple[int | None, str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124 Safari/537.36",
            "Accept": "*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, ""
    except urllib.error.HTTPError as exc:
        return exc.code, str(exc)
    except Exception as exc:  # noqa: BLE001 - network failures are warnings
        return None, type(exc).__name__ + ": " + str(exc)[:120]


def probe_links(cards: dict) -> tuple[int, list[str], list[str]]:
    """Probe links of active cards only.

    Archival cards are history: their URLs may legitimately die, and a
    dead historical link must not fail CI. Active cards keep the strict
    rules (404/410 are errors). A URL shared by an archival and an
    active card is probed once, for the active one.
    """
    urls = []
    for card in cards.values():
        if card.get("status") == "архив":
            continue
        for field in ("url", "source_page"):
            if card.get(field):
                urls.append((card["id"], field, card[field]))
    checked = 0
    errors = []
    warnings = []
    seen = set()

    def one(item):
        cid, field, url = item
        return cid, field, url, link_status(url)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        for cid, field, url, (status, note) in pool.map(one, urls):
            if url in seen:
                continue
            seen.add(url)
            checked += 1
            if status is None or status >= 500:
                warnings.append(f"{cid} {field}: временно недоступно ({status}): {url}")
            elif status in (404, 410):
                errors.append(f"{cid} {field}: {status}: {url}")
            elif status >= 400:
                warnings.append(f"{cid} {field}: {status} (бот-стена/доступ): {url}")
    return checked, errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--links", action="store_true")
    args = parser.parse_args()

    cards, errors = load_cards()
    if not cards:
        errors.append("нет карточек прайс-листов")
    urls = [c.get("url") for c in cards.values() if c.get("url")]
    if len(urls) != len(set(urls)):
        errors.append("есть повторяющиеся url")

    warnings = []
    checked = 0
    if args.links:
        checked, link_errors, link_warnings = probe_links(cards)
        errors += link_errors
        warnings += link_warnings

    print(f"прайс-листов: {len(cards)}")
    if args.links:
        print(f"проверено ссылок: {checked}")
    print(f"предупреждений: {len(warnings)}, ошибок: {len(errors)}")
    for warning in warnings[:20]:
        print("ПРЕДУПРЕЖДЕНИЕ:", warning, file=sys.stderr)
    for error in errors:
        print("ОШИБКА:", error, file=sys.stderr)
    if errors:
        return 1
    if args.strict and warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
