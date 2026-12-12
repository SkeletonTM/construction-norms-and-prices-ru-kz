#!/usr/bin/env python3
"""Verify kind=text links by BODY, not by status code (ARAI parity step 2).

For every card source of kind `текст` (and optionally `архив`), fetch the
page through check_status.fetch (capped chunked read) and check that the
stripped body contains the document designation (kind + number variants).
A 200 challenge shell without the designation is a discrepancy, not ok.

Report is always three numbers plus ok/skipped split:
  проверено = ok + discrepancies + errors (actually fetched)
  расхождений = fetched bodies without the designation
  таймаутов/ошибок = fetch exceptions (never summarized as verified)
Soft hosts (docs.cntd.ru, web.archive.org) are never probed and counted
as skipped. PDF text sources are checked by HEAD content-type only when
the URL ends in .pdf (body designation check needs a PDF text layer;
documented limitation, not hidden).

Usage:
    python3 scripts/check_text_links.py [--kind текст] [--delay S] [--limit N] [--only SUB]
Exit code: 0 when discrepancies==0 and errors==0, else 1.
"""
from __future__ import annotations
import argparse, sys, time, urllib.error, urllib.request
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_status  # noqa: E402

SOFT_HOSTS = {"docs.cntd.ru", "web.archive.org"}


def _host(url):
    import urllib.parse
    try:
        return (urllib.parse.urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def designation_tokens(card):
    num = str(card.get("number") or "")
    kind = str(card.get("kind") or "")
    toks = set()
    for v in (num, num.replace("-", " "), num.replace("-", "–"), num.replace(".", " ")):
        v = v.strip()
        if v:
            toks.add(v)
            if kind:
                toks.add(f"{kind} {v}")
    return toks


def body_hit(card, text):
    if not text:
        return False
    low = text.lower()
    return any(tok.lower() in low for tok in designation_tokens(card) if tok.strip())


def probe_pdf_head(url):
    req = urllib.request.Request(url, headers={"User-Agent": check_status.UA}, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ct = (r.headers.get("Content-Type") or "").lower()
            return ("ok" if (r.status == 200 and "pdf" in ct) else "discrepancy"), f"HEAD {r.status} {ct[:40]}"
    except urllib.error.HTTPError as e:
        return "discrepancy", f"HEAD HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        return "error", f"{type(e).__name__}: {e}"[:120]


def check_one(card, url):
    if _host(url) in SOFT_HOSTS:
        return "skipped", "soft host, not probed"
    if url.lower().endswith(".pdf"):
        return probe_pdf_head(url)
    try:
        page = check_status.fetch(url, timeout=25)
    except Exception as e:  # noqa: BLE001
        return "error", f"{type(e).__name__}: {e}"[:160]
    text = check_status.text_of(page)
    if body_hit(card, text):
        return "ok", f"designation present, {len(text)} chars"
    return "discrepancy", f"designation absent, {len(text)} chars"


def summarize(results):
    rep = {"checked": 0, "ok": 0, "discrepancies": 0, "errors": 0, "skipped": 0}
    for verdict, _why in results:
        if verdict == "ok":
            rep["ok"] += 1
        elif verdict == "discrepancy":
            rep["discrepancies"] += 1
        elif verdict == "error":
            rep["errors"] += 1
        elif verdict == "skipped":
            rep["skipped"] += 1
    rep["checked"] = rep["ok"] + rep["discrepancies"] + rep["errors"]
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check kind=text links by body designation")
    ap.add_argument("--kind", default="текст", help="source kind to check (текст, архив, ...)")
    ap.add_argument("--delay", type=float, default=0.1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="substring filter for card id")
    args = ap.parse_args(argv)

    results = []
    n = 0
    for path in sorted(ROOT.glob("catalog/*/*.yaml")):
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        if args.only and args.only not in card["id"]:
            continue
        for src in card.get("sources") or []:
            if src.get("kind") != args.kind:
                continue
            url = src.get("url") or ""
            n += 1
            if args.limit and n > args.limit:
                print("limit reached")
                rep = summarize(results)
                print(f"проверено: {rep['checked']}, расхождений: {rep['discrepancies']}, таймаутов/ошибок: {rep['errors']} (ok: {rep['ok']}, пропущено soft: {rep['skipped']})")
                return 0 if (rep["discrepancies"] == 0 and rep["errors"] == 0) else 1
            verdict, why = check_one(card, url)
            results.append((verdict, why))
            if verdict != "ok":
                print(f"{verdict.upper()}: {card['id']} {url} — {why}", flush=True)
            time.sleep(args.delay)
    rep = summarize(results)
    print(f"проверено: {rep['checked']}, расхождений: {rep['discrepancies']}, таймаутов/ошибок: {rep['errors']} (ok: {rep['ok']}, пропущено soft: {rep['skipped']})")
    return 0 if (rep["discrepancies"] == 0 and rep["errors"] == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
