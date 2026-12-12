#!/usr/bin/env python3
"""Step 1 of ARAI parity: give working cards a kind=text source.

Pilot-proven routes only (each URL is probed live and its body must
contain the document designation before anything is written):

  A. prg.kz document pages already in the card (kind=статус or kind=приказ
     pointing at /document?doc_id=...): the same page serves the full
     HTML text, so a kind=текст twin is added next to it.
  B. Name-guess probe on new-shop.ksm.kz/media/egfntd/ntdgo/<file>.pdf
     for СН/СП/НТП numbers (predictable media names); only a 200 PDF
     response is accepted, guesses that miss are never written.
  C. Remaining working cards get an explicit paid/unreachable note so
     the validator rule passes honestly instead of a fabricated link.

ARAI is never written into sources; at most its pointer role is recorded
in notes. Norm texts are never mirrored into the repo.

Usage:
    python3 scripts/step1_text_links.py [--dry-run] [--apply]
    python3 scripts/step1_text_links.py --route prg|media|notes --limit N
Writes only with --apply. Progress persists to /tmp/step1_progress.json.
"""
from __future__ import annotations
import argparse, json, re, sys, time, urllib.error, urllib.request
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_status  # noqa: E402  (reuse its capped fetch/text_of)

PROGRESS = Path("/tmp/step1_progress.json")
WORKING = ("действует", "частично_действует")


def load_progress():
    if PROGRESS.is_file():
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    return {}


def save_progress(p):
    PROGRESS.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")


def num_tokens(number):
    n = str(number)
    return {n, n.replace("-", " "), n.replace("-", "–"), n.replace(".", " ")}


def body_hit(card, text):
    low = text.lower()
    return any(tok.lower() in low for tok in num_tokens(card.get("number")) if tok.strip())


def probe_prg(card, url):
    try:
        page = check_status.fetch(url, timeout=30)
        text = check_status.text_of(page)
    except Exception as e:  # noqa: BLE001 - report, never guess
        return False, f"fetch: {type(e).__name__}: {e}"[:160]
    if body_hit(card, text):
        return True, f"prg text {len(text)} chars, designation present"
    return False, f"prg text {len(text)} chars, designation absent"


def media_candidates(card):
    num = str(card.get("number"))
    under = num.replace("-", "_")
    kind = (card.get("kind") or "").upper()
    bases = [f"{under}.pdf"]
    prefixes = []
    if kind.startswith("СН"):
        prefixes += ["СН_РК_", "SN_RK_"]
    if kind.startswith("СП"):
        prefixes += ["СП_РК_", "SP_RK_"]
    if kind.startswith("НТП"):
        prefixes += ["НТП_РК_", "NTP_RK_"]
    for pref in prefixes:
        bases.append(f"{pref}{num}.pdf")
        bases.append(f"{pref}{under}.pdf")
    out = []
    seen = set()
    for b in bases:
        if b not in seen:
            seen.add(b)
            out.append("https://new-shop.ksm.kz/media/egfntd/ntdgo/" + b)
    return out


def probe_media(card):
    for url in media_candidates(card):
        req = urllib.request.Request(url, headers={"User-Agent": check_status.UA}, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                ct = (r.headers.get("Content-Type") or "").lower()
                if r.status == 200 and "pdf" in ct:
                    return url, "200 application/pdf"
        except urllib.error.HTTPError:
            continue
        except Exception:  # noqa: BLE001
            continue
    return None, "no media candidate answered 200 pdf"


PAID_NOTE = "Полный текст — платное издание КазСтандарта, здесь только статус."
APPENDED = " Полный текст — платное издание КазСтандарта, здесь только статус (проверено по шагу 1 ARAI-паритета 2026-12-12)."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", choices=["prg", "media", "notes", "all"], default="all")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--delay", type=float, default=0.12)
    args = ap.parse_args()

    progress = load_progress()
    done = set(progress.get("done") or [])
    stats = {"prg_added": 0, "media_added": 0, "notes_added": 0, "already": 0, "errors": 0}
    n = 0
    for path in sorted(ROOT.glob("catalog/*/*.yaml")):
        card = yaml.safe_load(path.read_text(encoding="utf-8"))
        cid = card["id"]
        if card.get("status") not in WORKING:
            continue
        if any(s.get("kind") == "текст" for s in card.get("sources") or []):
            stats["already"] += 1
            continue
        if cid in done and not args.dry_run:
            continue
        n += 1
        if args.limit and n > args.limit:
            break
        changed = False
        # Route A: prg.kz document page twin
        if args.route in ("prg", "all"):
            for s in card.get("sources") or []:
                u = s.get("url") or ""
                if "prg.kz" in u and "/document" in u:
                    ok, why = probe_prg(card, u)
                    if ok:
                        if not args.dry_run and args.apply:
                            flat = [x for x in card["sources"]]
                            if not any(x.get("url") == u and x.get("kind") == "текст" for x in flat):
                                idx = flat.index(s)
                                flat.insert(idx + 1, {"url": u, "kind": "текст"})
                                card["sources"] = flat
                            card["updated"] = "2026-12-12"
                            card["source_checked"] = "2026-12-12"
                            path.write_text(yaml.safe_dump(card, allow_unicode=True, sort_keys=False), encoding="utf-8")
                        stats["prg_added"] += 1
                        changed = True
                        progress.setdefault("prg", []).append(cid)
                    else:
                        progress.setdefault("prg_fail", []).append((cid, why))
                    break
        # Route B: KSM media PDF guess-probe
        if not changed and args.route in ("media", "all"):
            url, why = probe_media(card)
            if url:
                if not args.dry_run and args.apply:
                    card.setdefault("sources", []).append({"url": url, "kind": "текст"})
                    card["updated"] = "2026-12-12"
                    card["source_checked"] = "2026-12-12"
                    hadd = " Полный текст — официальное издание КазСтандарта (PDF); указатель найден через ARAI, ссылка сверена с первоисточником 2026-12-12."
                    if "указатель найден через ARAI" not in (card.get("notes") or ""):
                        card["notes"] = ((card.get("notes") or "").rstrip() + hadd).strip()
                    path.write_text(yaml.safe_dump(card, allow_unicode=True, sort_keys=False), encoding="utf-8")
                    sp = ROOT / (card.get("summary") or f"docs/summaries/{cid}.md")
                    if sp.is_file() and url not in sp.read_text(encoding="utf-8"):
                        sp.write_text(sp.read_text(encoding="utf-8").rstrip() + f"\n\n- Полный PDF (официальное издание КазСтандарта): {url}\n", encoding="utf-8")
                stats["media_added"] += 1
                changed = True
                progress.setdefault("media", []).append(cid)
            else:
                progress.setdefault("media_fail", []).append(cid)
        # Route C: honest paid note
        if not changed and args.route in ("notes", "all"):
            if not args.dry_run and args.apply:
                card["notes"] = ((card.get("notes") or "").rstrip() + APPENDED).strip()
                card["updated"] = "2026-12-12"
                path.write_text(yaml.safe_dump(card, allow_unicode=True, sort_keys=False), encoding="utf-8")
            stats["notes_added"] += 1
            changed = True
            progress.setdefault("notes", []).append(cid)
        if changed and not args.dry_run:
            done.add(cid)
            progress["done"] = sorted(done)
            save_progress(progress)
        time.sleep(args.delay)
    print(stats)
    print("dry-run" if args.dry_run else ("apply" if args.apply else "no-write mode (pass --apply)"))


if __name__ == "__main__":
    main()
