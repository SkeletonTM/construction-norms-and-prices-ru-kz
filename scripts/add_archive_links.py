#!/usr/bin/env python3
"""Add independent Wayback snapshots next to primary sources in catalog cards.

For every card source URL, ask the Wayback CDX API for the newest
capture with HTTP 200. When a capture exists and a HEAD-equivalent probe of
the snapshot URL succeeds, append a source entry of kind `архив` right after
the original source in the card, and mirror the link into the card summary
under a generated "## Архивная копия" block.

The primary source always stays first-class: an archive link is a fallback
for when the primary site is unavailable, never a replacement. Demo and
paywalled pages (e.g. prg.kz document views) have no usable full-text
snapshot; they are reported and left untouched.

Usage:
    python3 scripts/add_archive_links.py [--limit N] [--dry-run] [--delay S]
Writes only with no --dry-run. Idempotent: existing `архив` entries that
already point at the same Wayback URL are kept, stale ones refreshed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
CDX = "https://web.archive.org/cdx/search/cdx"
SNAPSHOT = "https://web.archive.org/web/{ts}id_/{url}"

PDF_RE = re.compile(r"\.pdf($|\?)", re.I)

# Only document-bearing URLs get an archive twin. Search forms and registry
# landing pages snapshot fine but do not contain the document text, so an
# `архив` link to them would be a false promise of independence.
SKIP_PATTERNS = [
    re.compile(r"ecat\.fcgi", re.I),          # stroyinf search form
    re.compile(r"protect\.gost\.ru/(gost|sp)(\?|$)", re.I),  # registry listings; /details/ is fine
    re.compile(r"new-shop\.ksm\.kz/catalog/$", re.I),
]


def archivable(url):
    return not any(p.search(url) for p in SKIP_PATTERNS)


def fetch(url, timeout=40, head=False, retries=4):
    """GET/HEAD with backoff on 429/5xx. CDX rate-limits bursts hard: a 429 is
    a 'retry later', never a 'no snapshot' verdict."""
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={"User-Agent": UA, "Accept-Language": "ru"},
            method="HEAD" if head else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.headers.get("Content-Type") or "", resp.read() if not head else b""
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429 or e.code >= 500:
                wait = min(60, 5 * (2 ** attempt))
                if e.code == 429:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    if ra and ra.isdigit():
                        wait = max(wait, min(120, int(ra)))
                print(f"  {e.code} on CDX/fetch, retry in {wait}s (attempt {attempt + 1}/{retries})", flush=True)
                time.sleep(wait)
                continue
            raise
        except Exception as e:
            last = e
            time.sleep(min(30, 2 * (2 ** attempt)))
    raise last


def cdx_latest(url):
    """Newest (timestamp, mimetype) capture with status 200, or None."""
    q = CDX + "?" + urllib.parse.urlencode(
        {
            "url": url,
            "output": "json",
            "fl": "timestamp,statuscode,mimetype",
            "filter": "statuscode:200",
            "limit": "1",
            "from": "20150101",
            "sort": "descending",
        }
    )
    try:
        _status, _ct, body = fetch(q)
        rows = json.loads(body.decode("utf-8", "replace"))
    except Exception as e:
        print(f"  CDX FAIL for {url}: {type(e).__name__}: {str(e)[:120]}", flush=True)
        return "ERROR"
    if not rows or len(rows) < 2:
        return None
    ts, _code, mime = (rows[1] + ["", "", ""])[:3]
    if not ts:
        return None
    return ts, mime


def snapshot_ok(snapshot_url, expect_pdf):
    """HEAD the snapshot; require 200 and (for .pdf sources) a PDF body type."""
    try:
        status, ctype, _ = fetch(snapshot_url, timeout=30, head=True)
    except Exception:
        return False
    if status != 200:
        return False
    if expect_pdf and "pdf" not in ctype.lower():
        return False
    return True


def archive_url_for(url):
    hit = cdx_latest(url)
    if hit == "ERROR" or not hit:
        return None
    ts, mime = hit
    expect_pdf = bool(PDF_RE.search(url))
    snap = SNAPSHOT.format(ts=ts, url=url)
    if not snapshot_ok(snap, expect_pdf):
        return None
    return snap


def is_archive_src(src):
    return (src or {}).get("kind") == "архив"


def rebuild_card(card, dry):
    """Return (changed, added) for one card dict in memory.

    Existing ``архив`` entries are kept unless a *verified* replacement
    snapshot is found for the same primary URL. A CDX outage or a failed
    HEAD is never a reason to drop a stored snapshot - otherwise a
    transient network problem silently erases verified links.
    """
    sources = card.get("sources") or []
    if not sources:
        return False, [], []
    existing = {}
    for s in sources:
        if not is_archive_src(s):
            continue
        m = re.match(r"^https?://web\.archive\.org/web/\d+[a-z_]*/(.+)$", s.get("url") or "")
        if m:
            existing[m.group(1)] = s["url"]
    base = [s for s in sources if not is_archive_src(s)]
    out = []
    added = []
    kept = []
    for src in base:
        out.append(src)
        url = src.get("url") or ""
        if not url.startswith("http") or not archivable(url):
            continue
        snap = archive_url_for(url)
        if snap:
            out.append({"url": snap, "kind": "архив"})
            added.append(snap)
        elif url in existing:
            out.append({"url": existing[url], "kind": "архив"})
            kept.append(existing[url])
    card["sources"] = out
    changed = out != sources
    return changed, added, kept


def summary_block(card_id, snap_urls):
    lines = ["## Архивная копия", ""]
    for u in snap_urls:
        lines.append(f"- [архив Wayback]({u})")
    return "\n".join(lines) + "\n"


def update_summary(card, snap_urls):
    sp = ROOT / (card.get("summary") or f"docs/summaries/{card['id']}.md")
    if not sp.is_file():
        return False
    text = sp.read_text(encoding="utf-8")
    if not snap_urls:
        # remove a stale generated block if present
        new = re.sub(r"\n## Архивная копия\n(?:- \[архив Wayback\]\([^\n]*\)\n?)+\n?", "\n", text)
        if new != text:
            sp.write_text(new, encoding="utf-8")
            return True
        return False
    block = "\n" + summary_block(card["id"], snap_urls)
    if "## Архивная копия" in text:
        new = re.sub(
            r"\n## Архивная копия\n(?:- \[архив Wayback\]\([^\n]*\)\n?)+",
            block.rstrip("\n"),
            text,
            count=1,
        )
    else:
        new = text.rstrip() + "\n" + block
    if new != text:
        sp.write_text(new, encoding="utf-8")
        return True
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="Add Wayback archive links to catalog cards")
    ap.add_argument("--limit", type=int, default=0, help="process at most N cards (0 = all)")
    ap.add_argument("--dry-run", action="store_true", help="print plan only, write nothing")
    ap.add_argument("--delay", type=float, default=0.25, help="pause between CDX queries, sec")
    ap.add_argument("--only", default="", help="substring filter for card id")
    args = ap.parse_args(argv)

    paths = sorted(CATALOG.glob("*/*.yaml"))
    n_cards = n_changed = n_links = 0
    for path in paths:
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        if args.only and args.only not in card["id"]:
            continue
        n_cards += 1
        if args.limit and n_cards > args.limit:
            break
        before = list(card.get("sources") or [])
        changed, added, kept = rebuild_card(card, args.dry_run)
        time.sleep(args.delay)
        if added:
            n_links += len(added)
        if changed:
            n_changed += 1
            print(f"{card['id']}: +{len(added)} архивн.")
            if not args.dry_run:
                path.write_text(
                    yaml.safe_dump(card, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )
                if added or any(is_archive_src(s) for s in before):
                    # summaries list new snapshots first, then kept ones
                    update_summary(card, added + kept)
    print(f"карточек проверено: {n_cards}, изменено: {n_changed}, добавлено архивн. ссылок: {n_links}")
    if args.dry_run:
        print("dry-run: файлы не записаны")
    return 0


if __name__ == "__main__":
    sys.exit(main())
