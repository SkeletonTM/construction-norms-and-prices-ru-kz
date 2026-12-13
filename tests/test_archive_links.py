"""Archive-link rebuild must never silently drop a stored snapshot.

The weekly archive-links job re-derives every card's ``архив`` entries
from CDX. If CDX is unreachable / erroring for a URL (connection refused,
429 after retries), the old snapshot must be kept: dropping it would let
a transient outage erase verified links and commit the damage.

Pure functions only - no network: CDX/fetch are stubbed.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "add_archive_links", ROOT / "scripts" / "add_archive_links.py"
)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

SNAP = "https://web.archive.org/web/20200101000000id_/https://example.org/doc"
PRIMARY = "https://example.org/doc"


def _card():
    return {
        "id": "test-card",
        "sources": [
            {"url": PRIMARY, "kind": "статус"},
            {"url": SNAP, "kind": "архив"},
        ],
    }


class TestRebuildKeepsSnapshotOnCdxFailure(unittest.TestCase):
    def setUp(self):
        self._orig_cdx = mod.cdx_latest
        self._orig_snap_ok = mod.snapshot_ok

    def tearDown(self):
        mod.cdx_latest = self._orig_cdx
        mod.snapshot_ok = self._orig_snap_ok

    def test_cdx_error_keeps_existing_snapshot(self):
        mod.cdx_latest = lambda url: "ERROR"
        mod.snapshot_ok = lambda url, expect_pdf: True
        card = _card()
        changed, added, kept = mod.rebuild_card(card, dry=True)
        urls = [s["url"] for s in card["sources"]]
        self.assertIn(SNAP, urls)
        self.assertFalse(changed)

    def test_empty_cdx_keeps_existing_snapshot(self):
        mod.cdx_latest = lambda url: None
        mod.snapshot_ok = lambda url, expect_pdf: True
        card = _card()
        changed, added, kept = mod.rebuild_card(card, dry=True)
        urls = [s["url"] for s in card["sources"]]
        self.assertIn(SNAP, urls)
        self.assertFalse(changed)

    def test_newer_snapshot_replaces_old(self):
        mod.cdx_latest = lambda url: ("20260101000000", "text/html")
        mod.snapshot_ok = lambda url, expect_pdf: True
        card = _card()
        changed, added, kept = mod.rebuild_card(card, dry=True)
        urls = [s["url"] for s in card["sources"]]
        self.assertTrue(changed)
        self.assertEqual(len(added), 1)
        self.assertNotIn(SNAP, urls)
        self.assertIn(
            "https://web.archive.org/web/20260101000000id_/" + PRIMARY, urls
        )

    def test_failed_head_keeps_existing_snapshot(self):
        mod.cdx_latest = lambda url: ("20260101000000", "text/html")
        mod.snapshot_ok = lambda url, expect_pdf: False
        card = _card()
        changed, added, kept = mod.rebuild_card(card, dry=True)
        urls = [s["url"] for s in card["sources"]]
        self.assertIn(SNAP, urls)
        self.assertFalse(changed)


if __name__ == "__main__":
    unittest.main()
