import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from near_duplicates import DECISIONS, screen


class NearDuplicateTests(unittest.TestCase):
    def test_same_content_even_after_revision_change(self):
        self.assertEqual(
            {d["sourceClass"] for d in DECISIONS if "sourceClass" in d},
            {
                "VWAPReversion",
                "WedgePattern",
                "SupertrendCooldownStrategy",
                "KeltnerBreakoutStrategy",
            },
        )
        for d in DECISIONS:
            field = "sourceFunction" if "sourceFunction" in d else "sourceClass"
            row = {
                "path": d["path"],
                "sourceUrl": d["repository"] + "/blob/" + "f" * 40 + "/" + d["path"],
                "entry": d.get("entries", ["StocksXSignal_X" + d[field]])[0],
                "sourceSha256": d["sourceSha256"],
            }
            self.assertTrue(screen(row).startswith("similar:"))
            self.assertIn(d["comparison"], screen(row))
            self.assertIsNone(screen(dict(row, entry="StocksXSignal_XDualThrust")))
            self.assertIsNone(screen(dict(row, path="other.py")))
            self.assertIsNone(screen(dict(row, sourceUrl="https://github.com/a/b/blob/c/d")))
            for sha in (None, "0" * 64):
                self.assertTrue(screen(dict(row, sourceSha256=sha)).startswith("manual-review:"))
            self.assertTrue(
                screen(dict(row, entry="alias", **{field: d[field]})).startswith("similar:")
            )

    def test_liang_alias_and_sibling_in_same_module(self):
        d = next(d for d in DECISIONS if d.get("sourceFunction") == "atr_strategy")
        row = {
            "sourceUrl": d["repository"] + "/blob/" + d["commit"] + "/" + d["path"],
            "path": d["path"],
            "sourceSha256": d["sourceSha256"],
        }
        self.assertTrue(screen(dict(row, entry="LiangDaily_Latr")).startswith("similar:"))
        self.assertIsNone(
            screen(dict(row, entry="LiangDaily_Lewma", sourceFunction="ewma_strategy"))
        )
