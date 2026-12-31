"""Pinned release plans and original daily order streams, including negative tests."""

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import release_batch as batch
import verify_ampyfin as ampy
from import_ampyfin import CANDLES, COMMIT, FOLLOWUP, LICENSE, MIT, REPO, RULES, START
from verify_causal_ports import digest, market


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {
            "entries": [
                {
                    "id": k,
                    "entry": "Order" + k,
                    "status": "validated",
                    "params": {"period": 2},
                    "code": "print(3)",
                    "sourceSha256": "001",
                }
                for k in "abc"
            ],
            "verification": {"cash": 100},
        }
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "manifest.json"
        mock = patch.object(
            batch.strategy_hub,
            "originals",
            return_value=({"oss:" + k: {"hash": "frozen" + k} for k in "abc"}, None),
        )
        mock.start()
        self.addCleanup(mock.stop)
        self.plan = batch.freeze(self.catalog, ["a", "b", "c"])
        batch.save(self.path, self.plan)

    def test_plan_rejects_drift(self):
        self.assertEqual(batch.checked(self.path, self.catalog), self.plan)
        for field, value in (
            ("params", {}),
            ("code", "edited"),
            ("sourceSha256", "other"),
            ("status", "excluded"),
        ):
            with (
                self.subTest(field=field),
                patch.dict(self.catalog["entries"][1], {field: value}),
                self.assertRaises(ValueError),
            ):
                batch.checked(self.path, self.catalog)
        with (
            patch.object(batch, "runner_hash", return_value="changed"),
            self.assertRaises(ValueError),
        ):
            batch.checked(self.path, self.catalog)
        with patch.dict(self.catalog["verification"], {"cash": 110}), self.assertRaises(ValueError):
            batch.checked(self.path, self.catalog)
        self.plan["items"][0]["version"] = "stale"
        batch.save(self.path, self.plan)
        with self.assertRaises(ValueError):
            batch.checked(self.path, self.catalog)

    def test_no_omissions_or_double_counting(self):
        for ids in ([], ["a", "a"]):
            with self.assertRaises(ValueError):
                batch.freeze(self.catalog, ids)
        for ids in (["a", "b"], ["a", "b", "a"], ["a", "b", "z"]):
            with self.assertRaises(ValueError):
                batch.coverage("abc", [{"id": k} for k in ids])

    def test_shards_and_benchmark_reuse(self):
        def lane(task):
            stage, items, _manifest = task
            return {"stage": stage, "ok": True, "rows": [{"id": r["id"]} for r in items]}

        with patch.object(batch, "lane", lane):
            sample = {**self.plan, "items": self.plan["items"][:1]}
            probe = batch.run(sample, {"ui": 1}, self.path)
            result = batch.run(
                self.plan, {"ui": 2, "hub": 2, "http": 1}, self.path, prior=probe["lanes"]
            )
            self.assertTrue(result["ok"])
            for stage in ("ui", "hub", "http"):
                ids = [v["id"] for r in result["lanes"] if r["stage"] == stage for v in r["rows"]]
                self.assertEqual(sorted(ids), list("abc"))

    def test_failed_lane_is_not_accepted(self):
        with (
            patch.object(
                batch, "lane", return_value={"ok": False, "stage": "http", "error": "offline"}
            ),
            self.assertRaises(ValueError),
        ):
            batch.run(self.plan, {"http": 1}, self.path)
        self.assertFalse(json.loads(self.path.read_bytes())["ok"])


class AmpyTests(unittest.TestCase):
    def test_pinned_provenance_and_all_original_orders(self):
        rows = {
            r["entry"][5:]: r
            for r in batch.oss_catalog.load()["entries"]
            if r["framework"] == "AmpyFin"
        }
        self.assertEqual(len(RULES), 49)
        self.assertEqual(len(FOLLOWUP), 24)
        self.assertFalse(RULES.keys() & FOLLOWUP.keys())
        self.assertEqual(len(CANDLES), 3)
        self.assertFalse(CANDLES.keys() & (RULES.keys() | FOLLOWUP.keys()))
        self.assertEqual(set(rows), set(RULES) | set(FOLLOWUP) | set(CANDLES))
        self.assertEqual(len({r["fingerprint"] for r in rows.values()}), len(rows))
        requests = {m: market(m, 768) for m in ampy.MODES}
        for key, row in rows.items():
            self.assertEqual(row["sourceUrl"], f"{REPO}/blob/{COMMIT}/" + row["path"])
            self.assertEqual(row["sourceFiles"][LICENSE], MIT)
            self.assertEqual(row["author"], "Yeon Lee")
            self.assertEqual(row["license"], "MIT")
            self.assertIn("Permission is hereby granted", row["code"])
            self.assertIn("Copyright (c) 2024 Yeon Lee", row["code"])
            names = {f.name for f in ast.parse(row["code"]).body if isinstance(f, ast.FunctionDef)}
            self.assertEqual(
                names,
                {key + "_indicator", "simulate_strategy"} if key.isupper() else {key + "_strategy"},
            )
        tapes = (
            ampy.orders()
            | ampy.orders(FOLLOWUP, ampy.FOLLOWUP_TAPES)
            | ampy.orders(CANDLES, ampy.CANDLE_TAPES)
        )
        seen = set()
        for key in sorted(rows):
            signature = tuple(tuple(tapes[key, mode]) for mode in ampy.MODES)
            self.assertNotIn(signature, seen)
            seen.add(signature)
            if key in FOLLOWUP or key in CANDLES:
                self.assertEqual(
                    {
                        f[1] > 0
                        for mode in ampy.MODES
                        for f in ampy.ledger(requests[mode], tapes[key, mode])["fills"]
                    },
                    {True, False},
                    key,
                )
        for (key, mode), tape in tapes.items():
            with self.subTest(key=key, mode=mode):
                self.assertFalse(any(tape[: START.get(key, 1) - 1]))
                result = ampy.ledger(requests[mode], tape)
                check = rows[key]["prefixChecks"][mode]
                self.assertEqual(len(result["fills"]), check["fills"])
                self.assertEqual(result["rejected"], check["rejected"])
                self.assertEqual(
                    digest([(f[0], f[1] > 0) for f in result["fills"]]), check["directions"]
                )

    def test_candle_comparisons_fail_closed(self):
        with self.assertRaises(ValueError):
            ampy.selection(True, True)
        with self.assertRaises(ValueError):
            ampy.orders(CANDLES, ampy.FOLLOWUP_TAPES)
        with (
            patch.object(ampy, "isolated", return_value={}),
            self.assertRaisesRegex(ValueError, "Incomplete"),
        ):
            ampy.check_candles({})

        def nested(worker, job):
            return {a + "/" + b: [0, 10, 20] for a, b in job["pairs"]}

        with (
            patch.object(ampy, "isolated", side_effect=nested),
            self.assertRaisesRegex(ValueError, "overlap"),
        ):
            ampy.check_candles({})

    def test_sparse_candle(self):
        data = ampy.orders(CANDLES, ampy.CANDLE_TAPES)
        fills = [ampy.ledger(market(m, 768), data["CDLTASUKIGAP", m])["fills"] for m in ampy.MODES]
        self.assertEqual([len(f) for f in fills], [1, 0, 5])
        self.assertTrue(any(f[1] < 0 for f in fills[2]))

    def test_reject_swapped_batches(self):
        with self.assertRaises(ValueError):
            ampy.orders(FOLLOWUP, ampy.TAPES)
        with self.assertRaises(ValueError):
            ampy.orders(RULES, ampy.FOLLOWUP_TAPES)

    def test_no_missing_or_extra_warmup(self):
        data = {m: {"tape": [0] * 768, "errors": []} for m in ampy.MODES}
        ampy.validate_upstream("rsi", data)
        with self.assertRaises(ValueError):
            ampy.validate_upstream("momentum", data)
        data["trend"]["errors"] = [[5, "cannot convert float NaN to integer"]]
        with self.assertRaises(ValueError):
            ampy.validate_upstream("rsi", data)

    def test_full_ledger_checks_quantity_and_equity(self):
        expected = ampy.ledger(market("cycle", 5), [4, -2, 0, 0, 0])
        changed = json.loads(json.dumps(expected))
        changed["fills"][0][1] += 1
        with self.assertRaises(ValueError):
            ampy.compare(expected, changed)
        with self.assertRaises(ValueError):
            ampy.compare(expected, {**expected, "equity": [0] * 5})
