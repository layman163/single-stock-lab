"""Reconstruct cash and orders from the pinned *upstream* signal tapes."""

import csv
import hashlib
import json
import sys
import unittest
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from import_daily_systems import EXTENDED, MR, NEAR, PROJECTS, QR
from verify_causal_ports import digest, market, oss_catalog, run, studio


def ledger(prices, key, tape):
    prev = 0.0
    cash = 100000.0
    shares = qty = reject = 0
    fills = []
    curve = []
    for i, (bar, sig) in enumerate(zip(csv.DictReader(StringIO(prices)), tape, strict=True)):
        op = float(bar["Open"])
        close = float(bar["Close"])
        if qty:
            fee = abs(qty) * op * 0.0005
            if qty > 0 and cash < qty * 1.0005 * max(prev, op):
                reject += 1
            else:
                cash -= qty * op + fee
                shares += qty
                fills.append([i, qty, op, fee, "Market"])
        nav = cash + shares * close
        curve.append(nav)
        direction = {"+": 1, "-": -1, ".": 0}.get(sig, sig)
        if not key.isdigit():
            target = direction or shares
        elif key == "86":
            target = int(nav * direction / close)
        elif key == "80":
            target = int(nav * (direction / 9) / close)
        elif not direction:
            target = 0
        else:
            target = shares or int(cash / close)
        qty = target - shares
        prev = close
    return fills, curve, reject


class DailyTests(unittest.TestCase):
    def test_cache_never_substitutes_for_prefix_runs(self):
        import tempfile
        from unittest.mock import patch

        import verify_causal_ports as ports

        def simulate(row, request):
            n = len(request["prices"].splitlines()) - 1
            return {"fills": [], "equity": [100.0] * n, "rejected": 0}

        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(ports, "run", side_effect=simulate) as runner,
        ):
            row = {"id": "01", "entry": "example"}
            proof_dir = Path(root)
            checks = ports.check_prefix(row, proof_dir)
            self.assertEqual(checks, ports.check_prefix(row, proof_dir))
            self.assertEqual(runner.call_count, 18)
            files = list(proof_dir.iterdir())
            self.assertEqual(len(files), 3)
            files[0].write_text("{}")
            with self.assertRaisesRegex(ValueError, "Corrupt replay cache"):
                ports.check_prefix(row, proof_dir)

    def test_ledger(self):
        self.verify(None)

    def test_extended_rules(self):
        tapes = json.loads(Path(__file__).with_name("daily_tapes.txt").read_text())
        expected = {
            "adx_trend": (741, 728, 613),
            "trix_signal": (42, 39, 46),
            "supertrend_follow": (425, 434, 279),
            "kama_trend": (64, 67, 97),
            "keltner_break": (344, 318, 198),
        }
        self.assertEqual(set(EXTENDED), set(expected))
        rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        for key, counts in expected.items():
            row = rows["MiniBT_" + key]
            self.assertIn("Copyright (c) 2024-2026 VectorAlpha", row["code"])
            self.assertIn("bc3d292bdd8cdd00b44443a0a31a95f4826ac409", row["code"])
            self.assertGreater(row["fills"], 0)
            self.assertEqual(row["rejected"], 0)
            for mode, count in zip(("trend", "cycle", "shock"), counts, strict=True):
                tape = tapes[mode][key]
                self.assertEqual(len(tape), 768)
                self.assertEqual(tape.count("+") + tape.count("-"), count)
                self.assertEqual(row["prefixChecks"][mode]["rejected"], 0)

    def verify(self, proof_dir, extended_only=False):
        rows = {r["entry"]: r for r in oss_catalog.load()["entries"]}
        signals = json.loads(Path(__file__).with_name("daily_tapes.txt").read_text())
        self.assertEqual(set(signals), {"trend", "cycle", "shock"})
        for mode, tapes in signals.items():
            request = market(mode, 768)
            self.assertEqual(set(tapes), set(map(str, QR)) | set(MR))
            for key, tape in tapes.items():
                if extended_only and key not in EXTENDED:
                    continue
                if key in set(map(str, NEAR)):
                    continue
                with self.subTest(key=key, mode=mode):
                    quant = key.isdigit()
                    name = f"Quant100_{int(key):03d}" if quant else "MiniBT_" + key
                    row = rows[name]
                    owner = "Essa-Shakeel" if quant else "MiniBtMaster"
                    repo, rev, lic, author, spdx = PROJECTS[owner]
                    self.assertEqual(
                        row["sourceUrl"],
                        f"https://github.com/{owner}/{repo}/blob/{rev}/" + row["path"],
                    )
                    self.assertEqual(
                        (row["license"], row["sourceFiles"]["LICENSE"], row["author"]),
                        (spdx, lic, author),
                    )
                    self.assertIn(author, row["code"])
                    self.assertIn(
                        "Permission is hereby granted" if quant else "Copyright 2025-2026",
                        row["code"],
                    )
                    fills, curve, rejected = ledger(request["prices"], key, tape)
                    check = row["prefixChecks"][mode]
                    self.assertEqual(check["directions"], digest([(f[0], f[1] > 0) for f in fills]))
                    self.assertEqual(check["rejected"], rejected)
                    if proof_dir is not None:
                        identity = row["id"] + digest(request) + check["sha256"]
                        result = json.loads(
                            (proof_dir / hashlib.sha256(identity.encode()).hexdigest()).read_bytes()
                        )
                    elif studio.local_available():
                        result = run(row, request)
                    else:
                        continue
                    self.assertEqual(digest(result), check["sha256"])
                    self.assertEqual(result["rejected"], rejected)
                    self.assertEqual(result["cancelled"], 0)
                    for a, b in zip(fills, result["fills"], strict=True):
                        self.assertEqual(a[:3] + a[4:], b[:3] + b[4:])
                        self.assertAlmostEqual(a[3], b[3], delta=1e-7)
                    for a, b in zip(curve, result["equity"], strict=True):
                        self.assertAlmostEqual(a, b, delta=1e-6)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof-dir", type=Path, required=True)
    parser.add_argument("--extended-only", action="store_true")
    args = parser.parse_args()
    DailyTests().verify(args.proof_dir, args.extended_only)
    print("Selected daily signal tapes and cash ledgers match")
