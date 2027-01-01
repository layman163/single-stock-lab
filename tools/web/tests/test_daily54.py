"""Check independently recorded whole shares, costs and disclosures."""

import csv
import hashlib
import io
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import import_daily54 as source
import verify_daily54 as batch


class Daily54(unittest.TestCase):
    def test_tapes(self):
        raw = batch.ORDERS.read_text()
        self.assertEqual(
            hashlib.sha256(raw.encode()).hexdigest(),
            "0d84e1f99acdad6fdc691833bbf5e2daa62d910e532e1101ef0d60d20e88697c",
        )
        data = {}
        for line in raw.splitlines():
            k, m, t = line.split(":")
            self.assertNotIn(m, data.setdefault(k, {}))
            data[k][m] = [float(x or 0) for x in t.split(",")]
        self.assertEqual(batch.verify(data), 39)
        rows = {
            r["sourceFunction"]: r
            for r in batch.bt.oss_catalog.load()["entries"]
            if r["id"] in data
        }
        self.assertEqual(set(rows), set(source.RULES))
        self.assertEqual(
            {k for k, r in rows.items() if not r["fills"]},
            {"ATRBreakoutStrategy", "MAVolumeStrategy", "SupportResistanceStrategy"},
        )
        self.assertEqual(sum(r["fills"] for r in rows.values()), 425)
        checks = [c for r in rows.values() for c in r["prefixChecks"].values()]
        self.assertEqual(sum(c["fills"] for c in checks), 1032)
        self.assertEqual(sum(c["rejected"] for c in checks), 0)
        seen = set()
        for name, row in rows.items():
            owner = source.A
            module, _, note = source.RULES[name]
            repo, commit, lic, author, spdx, framework = source.PROJECTS[owner]
            path = f"strategies/{module}_strategy.py"
            self.assertEqual(
                row["sourceUrl"], f"https://github.com/{owner}/{repo}/blob/{commit}/{path}"
            )
            self.assertEqual(
                (row["license"], row["author"], row["framework"]), (spdx, author, framework)
            )
            self.assertEqual(row["sourceSha256"], row["sourceFiles"][path])
            self.assertEqual(row["sourceFiles"]["LICENSE"], lic)
            self.assertEqual(set(row["sourceFiles"]), {path, *source.FILES})
            start, end = row["sourceLines"]
            self.assertIn(row["sourceUrl"] + f"#L{start}-L{end}", row["code"])
            self.assertNotIn("setcommission", row["code"])
            self.assertNotIn("set_slippage", row["code"])
            for phrase in [note, source.RISK, source.DISCLOSURES[name]]:
                self.assertIn(phrase, row["note"])
            signature = tuple(row["prefixChecks"][m]["directions"] for m in batch.bt.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            tapes = data[row["id"]]
            self.assertTrue(any(q for t in tapes.values() for q in t))
            self.assertTrue(all(q % 100 == 0 for t in tapes.values() for q in t if q > 0))
            if not row["fills"]:
                self.assertIn("仅探针有成交", row["note"])
            if name in ("CCIStrategy", "TurtleTradingStrategy"):
                count = sum(
                    self.trigger_count(name, batch.market(m, 768), t) for m, t in tapes.items()
                )
                self.assertEqual(count, 30 if name == "CCIStrategy" else 13)

    def trigger_count(self, name, req, tape):
        # Distinguish stop-only exits and wick-only entries from simpler catalog rules.
        highs = []
        typical = []
        deviation = []
        cci = []
        count = 0
        entry = None
        for b, q in zip(csv.DictReader(io.StringIO(req["prices"])), tape, strict=True):
            h, l, c = map(float, (b["High"], b["Low"], b["Close"]))
            if name == "TurtleTradingStrategy":
                if q > 0:
                    self.assertGreater(h, max(highs[-20:]))
                    count += int(c <= max(highs[-20:]))
                highs.append(h)
                continue
            typical.append((h + l + c) / 3)
            if len(typical) >= 20:
                delta = typical[-1] - math.fsum(typical[-20:]) / 20
                deviation.append(abs(delta))
                if len(deviation) >= 20:
                    cci.append(delta / (0.015 * math.fsum(deviation[-20:]) / 20))
            if q > 0:
                self.assertTrue(cci[-2] < -100 <= cci[-1])
                entry = c
            elif q < 0 and not (cci[-2] > 100 >= cci[-1]):
                self.assertLess(c, entry * 0.95)
                count += 1
        return count

    def test_minimum_order_and_partial_sell(self):
        self.assertEqual(batch.size_order("DMIStrategy", [200], 0, 10000), 100)
        self.assertEqual(batch.size_order("TrendStrengthStrategy", [200], 0, 10000), 0)
        self.assertEqual(
            batch.size_order("BollingerBandsStrategy", [99, 101] * 10, 125, 10000), -62
        )
        self.assertEqual(
            batch.size_order("BollingerBandsStrategy", [100] * 19 + [110], 125, 10000), -125
        )
        self.assertEqual(
            batch.size_order("MeanReversionStrategy", [100] * 19 + [80], 0, 100000), 1000
        )
        prices = "Open,High,Low,Close\n100,101,99,100\n110,111,109,110\n"
        trace = [[100, 10000, 0, 10000, 0, 0, 0, 0], [0, 10000, 0, 10000, 0, 0, 0, 1]]
        batch.account(prices, trace, 10000, 0.0005, "DMIStrategy")
        trace[-1][-1] = 0
        with self.assertRaises(ValueError):
            batch.account(prices, trace, 10000, 0.0005, "DMIStrategy")
