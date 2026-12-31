import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from near_duplicates import DECISIONS, screen


class NearDuplicateTests(unittest.TestCase):
    def test_same_content_even_after_revision_change(self):
        self.assertEqual({d["sourceClass"] for d in DECISIONS}, {"VWAPReversion", "WedgePattern"})
        for d in DECISIONS:
            row = {
                "path": d["path"],
                "sourceUrl": d["repository"] + "/blob/" + "f" * 40 + "/" + d["path"],
                "entry": "StocksXSignal_X" + d["sourceClass"],
                "sourceSha256": d["sourceSha256"],
            }
            self.assertTrue(screen(row).startswith("reject:"))
            self.assertIn(d["comparison"], screen(row))
            self.assertIsNone(screen(dict(row, entry="StocksXSignal_XDualThrust")))
            self.assertIsNone(screen(dict(row, path="other.py")))
            self.assertIsNone(screen(dict(row, sourceUrl="https://github.com/a/b/blob/c/d")))
            for sha in (None, "0" * 64):
                self.assertTrue(screen(dict(row, sourceSha256=sha)).startswith("manual-review:"))
            self.assertTrue(
                screen(dict(row, entry="alias", sourceClass=d["sourceClass"])).startswith("reject:")
            )
