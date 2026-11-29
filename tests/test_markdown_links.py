#!/usr/bin/env python3
"""Regression test for relative Markdown links to repository files."""
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?(?:\[[^\]]*\])\(\s*(?:<([^>]+)>|([^\s)]+))")


def markdown_files():
    return sorted(path for path in ROOT.rglob("*.md") if ".git" not in path.parts)


def local_link_target(markdown_path, raw_target):
    parsed = urlsplit(raw_target)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    if parsed.path.startswith("//"):
        return None
    return (markdown_path.parent / unquote(parsed.path)).resolve()


class MarkdownLinks(unittest.TestCase):
    def test_relative_markdown_links_point_to_existing_files(self):
        broken = []
        for markdown_path in markdown_files():
            content = markdown_path.read_text(encoding="utf-8")
            # Fenced examples are code, not rendered Markdown links.
            content = re.sub(r"(?ms)^\s*```.*?^\s*```\s*$", "", content)
            for match in LINK_RE.finditer(content):
                raw_target = match.group(1) or match.group(2) or ""
                target = local_link_target(markdown_path, raw_target.strip())
                if target is None:
                    continue
                if not target.is_file():
                    broken.append(
                        f"{markdown_path.relative_to(ROOT)}: {raw_target} -> "
                        f"{target.relative_to(ROOT) if target.is_relative_to(ROOT) else target}"
                    )
        self.assertFalse(broken, "Broken relative Markdown links:\n" + "\n".join(broken))


if __name__ == "__main__":
    unittest.main()
