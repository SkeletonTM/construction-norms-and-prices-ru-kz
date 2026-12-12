#!/usr/bin/env python3
"""Extract HTML tables to Markdown, preserving colspan/rowspan grids.

Agent helper (step 4): raw HTML tables are unreadable as-is; this tool
expands merged cells into a rectangular grid (spanned text repeated in
covered positions) and prints Markdown with the source URL/title.
Stdlib only (html.parser). Input is a URL or a local HTML/PDF-free file;
nothing fetched is ever written into this repo.

Usage:
    python3 scripts/extract_table.py <url-or-file> [--max-tables N] [--out FILE]
"""
from __future__ import annotations
import argparse, sys, urllib.request
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_status  # noqa: E402


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._table = None
        self._row = None
        self._cell = None
        self._cell_span = (1, 1)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            try:
                cs = max(1, int(a.get("colspan") or 1))
            except ValueError:
                cs = 1
            try:
                rs = max(1, int(a.get("rowspan") or 1))
            except ValueError:
                rs = 1
            self._cell = []
            self._cell_span = (cs, rs)
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = " ".join("".join(self._cell).split())
            cs, rs = self._cell_span
            self._row.append((text, cs, rs))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None


def expand_grid(raw_table):
    """Expand (text, colspan, rowspan) rows into a rectangular grid."""
    grid = []
    carries = {}  # col -> [text, rows_left]
    for raw_row in raw_table:
        row = []
        col = 0
        cells = list(raw_row)
        ci = 0
        max_col = max((max(carries.keys()) + 1) if carries else 0, 0)
        # first pass: width from carries + this row's spans (approx upper bound)
        while ci < len(cells) or any(c >= col for c in carries):
            if col in carries:
                text, left = carries[col]
                row.append(text)
                if left <= 1:
                    del carries[col]
                else:
                    carries[col] = [text, left - 1]
                col += 1
                continue
            if ci >= len(cells):
                break
            text, cs, rs = cells[ci]
            ci += 1
            for k in range(cs):
                row.append(text)
                if rs > 1:
                    carries[col + k] = [text, rs - 1]
            col += cs
        grid.append(row)
    width = max((len(r) for r in grid), default=0)
    return [r + [""] * (width - len(r)) for r in grid]


def extract_tables(html_text):
    parser = TableParser()
    parser.feed(html_text or "")
    return [expand_grid(t) for t in parser.tables if t]


def _esc(cell):
    return str(cell).replace("|", "\\|").replace("\n", " ")


def to_markdown(tables, title="", source=""):
    lines = []
    if title:
        lines += [f"# {title}", ""]
    if source:
        lines += [f"Источник: {source}", ""]
    for i, grid in enumerate(tables, 1):
        if not grid:
            continue
        if len(tables) > 1:
            lines += [f"## Таблица {i}", ""]
        width = max(len(r) for r in grid)
        for ri, row in enumerate(grid):
            cells = [_esc(c) for c in (list(row) + [""] * (width - len(row)))]
            lines.append("| " + " | ".join(cells) + " |")
            if ri == 0:
                lines.append("| " + " | ".join(["---"] * width) + " |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def fetch_url(url):
    return check_status.fetch(url, timeout=30)


def main(argv=None):
    ap = argparse.ArgumentParser(description="HTML-таблицы в Markdown (colspan/rowspan сохраняются сеткой)")
    ap.add_argument("source", help="URL или локальный HTML-файл")
    ap.add_argument("--title", default="")
    ap.add_argument("--max-tables", type=int, default=0)
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    if args.source.startswith(("http://", "https://")):
        html_text = fetch_url(args.source)
        src_label = args.source
    else:
        html_text = Path(args.source).read_text(encoding="utf-8", errors="replace")
        src_label = args.source
    tables = extract_tables(html_text)
    if args.max_tables:
        tables = tables[: args.max_tables]
    title = args.title or (_page_title(html_text) if args.source.startswith(("http://", "https://")) else "")
    md = to_markdown(tables, title=title, source=src_label)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    return 0


def _page_title(html_text):
    import re
    m = re.search(r"<title[^>]*>(.*?)</title>", html_text or "", re.S | re.I)
    if not m:
        return ""
    return " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split())[:200]


if __name__ == "__main__":
    sys.exit(main())
