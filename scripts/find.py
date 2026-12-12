#!/usr/bin/env python3
"""Find catalog cards by number, title, scope, status — and by words.

Step 3 (ARAI parity): free-word queries also search notes and the card
summary text (docs/summaries/<id>.md via the card's `summary` field)
with light Russian stemming and designer-synonym expansion, ranked
title > notes > summary. Number/id substring search is unchanged, so
existing CLI behavior (tests/test_search.py) is preserved. This is
metadata+summary search, NOT full-text search of the norm bodies
(those texts are not in this repo by license).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"

# Designer jargon -> normative phrasing. Keys are lowercase query phrases;
# values are extra phrases tried against the same haystacks.
SYNONYMS = {
    "пожарный проезд": ["подъезд пожарной техники", "ширина проезда", "пожарная техника"],
    "пожарный подъезд": ["подъезд пожарной техники", "ширина проезда"],
    "видеонаблюдение": ["охранное телевидение", "система видеонаблюдения", "камеры наблюдения"],
    "камеры": ["видеокамеры", "телекамеры", "охранное телевидение"],
    "освещение": ["освещенность", "естественное освещение", "искусственное освещение"],
    "отопление": ["системы отопления", "теплоснабжение"],
    "вентиляция": ["системы вентиляции", "воздухообмен"],
}

# summary text may be injected by tests as card["summary_text"]; cached file
# contents live here keyed by repo-relative path.
_SUMMARY_CACHE = {}


def stem(word: str) -> str:
    """Light Russian suffix strip: good enough for word-form matching."""
    w = word.lower().strip(".,;:()«»\"")
    # -ция stems: вентиляции/вентиляция/вентиляцией share one stem only if
    # the soft -и- after ц is normalized away.
    if w.endswith("ции") or w.endswith("цию") or w.endswith("цией"):
        w = w[:-1]
    for suf in ("иями", "ями", "ами", "ого", "его", "ому", "ему", "ой", "ый", "ая", "яя",
                "ым", "ом", "ах", "ях", "ия", "ие", "ий", "ое", "ее", "ые",
                "у", "ю", "а", "я", "и", "ы", "е", "о", "й"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def _words(text: str):
    return [stem(t) for t in re.findall(r"[0-9A-Za-zА-Яа-яЁё.\-]+", text or "") if t.strip()]


def expand_query(query: str):
    q = (query or "").strip()
    out = [q]
    low = q.lower()
    for phrase, variants in SYNONYMS.items():
        if phrase in low:
            out.extend(variants)
    # dedupe, keep order
    seen, res = set(), []
    for e in out:
        if e and e not in seen:
            seen.add(e)
            res.append(e)
    return res


def _summary_text(card):
    injected = card.get("summary_text") or ""
    if injected:
        return injected
    rel = card.get("summary") or ""
    if not rel or " " in rel or rel.startswith("Текст"):
        return ""
    if rel not in _SUMMARY_CACHE:
        p = ROOT / rel
        _SUMMARY_CACHE[rel] = p.read_text(encoding="utf-8") if p.is_file() else ""
    return _SUMMARY_CACHE[rel]


def _field_score(card, query):
    """3=title hit, 2=notes, 1=summary, 0=none; number/id exact-ish = 3."""
    if not query:
        return 0
    variants = expand_query(query)
    num = str(card.get("number") or "").lower()
    cid = str(card.get("id") or "").lower()
    fields = [
        (3, " ".join(str(card.get(f, "")) for f in ("id", "kind", "number", "title", "edition"))),
        (2, str(card.get("notes") or "")),
        (1, _summary_text(card)),
    ]
    best = 0
    for weight, text in fields:
        low = text.lower()
        stems = set(_words(text))
        for v in variants:
            lv = v.lower()
            if lv and lv in low:
                best = max(best, weight)
                continue
            for w in _words(v):
                if len(w) >= 4 and w in stems:
                    best = max(best, weight)
                    break
    # Preserve legacy semantics explicitly: a spaceless number query must
    # still hit (e.g. "402012011" style is not required, but raw substring is).
    needle = query.lower().replace(" ", "")
    hay = "".join(str(card.get(f, "")) for f in ("id", "kind", "number", "title", "notes", "edition")).lower().replace(" ", "")
    if needle and needle in hay:
        best = max(best, 3)
    return best


def matches(card, query, scope, status, jurisdiction, kind):
    if scope and scope not in (card.get("scope") or []):
        return False
    if status and card.get("status") != status:
        return False
    if jurisdiction and card.get("jurisdiction") != jurisdiction:
        return False
    if kind and card.get("kind") != kind:
        return False
    if not query:
        return True
    return _field_score(card, query) > 0


def ranked(cards, query):
    if not query:
        return list(cards)
    scored = [(c, _field_score(c, query)) for c in cards]
    scored = [(c, s) for c, s in scored if s > 0]
    scored.sort(key=lambda cs: -cs[1])
    return [c for c, _s in scored]


def load():
    cards = []
    for path in sorted(CATALOG.glob("*/*.yaml")):
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        card["_path"] = str(path.relative_to(ROOT))
        cards.append(card)
    return cards


def main(argv=None):
    parser = argparse.ArgumentParser(description="Поиск по каталогу нормативных документов")
    parser.add_argument("query", nargs="?", default="", help="номер, название или id")
    parser.add_argument("--scope", help="раздел: ov, vk, ss, pozh, gochs, obshchie (полный список в _schema.md)")
    parser.add_argument("--status", help="статус: действует, частично_действует, заменён, отменён, не_введён, не_проверено")
    parser.add_argument("--jurisdiction", help="ru, kz или both")
    parser.add_argument("--kind", help="ГОСТ, СП, СН РК, СП РК, НТП РК, Постановление, Р, ПУЭ")
    parser.add_argument("--all", action="store_true", help="включать заменённые и не проверенные документы")
    args = parser.parse_args(argv)

    cards = load()
    hits = [
        c
        for c in cards
        if matches(c, args.query, args.scope, args.status, args.jurisdiction, args.kind)
    ]
    if not args.all and not args.status:
        hits = [c for c in hits if c.get("status") not in ("заменён", "не_проверено")]
    hits = ranked(hits, args.query)

    if not hits:
        print("ничего не найдено")
        return 1

    for card in hits:
        print(f"{card['kind']} {card['number']} — {card['title']}")
        bits = [card["status"], card.get("jurisdiction", "")]
        if card.get("edition"):
            bits.append(card["edition"])
        if card.get("superseded_by"):
            bits.append(f"заменён на {card['superseded_by']}")
        print(f"    {'; '.join(b for b in bits if b)}")
        print(f"    {card['_path']}")
    print(f"\nнайдено: {len(hits)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
