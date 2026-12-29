"""Offline regression checks for verified account inspection and two-run comparisons."""

import csv
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.audit import inspect_account
from stocklab.artifacts import save
from stocklab.cli import main
from stocklab.diff import diff_experiments
from stocklab.experiment import run_experiment
from stocklab.research import summarize

PRICES = """Symbol,Date,Open,High,Low,Close,Volume,Split,Dividend,PayDate
AAA,2024-01-02,100,100,100,100,1000,1,0,
AAA,2024-01-03,100,101,90,90,1000,1,0,
AAA,2024-01-04,90,110,90,110,1000,1,1,2024-01-10
"""


class AuditTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "config.toml"
        self.left, self.right = self.root / "before", self.root / "after"
        self.out = self.root / "out"
        for symbol in ("AAA", "BBB"):
            (self.root / f"{symbol}.csv").write_text(PRICES.replace("AAA", symbol), encoding="utf8")
        self.run_plan(self.left)

    def run_plan(self, directory, *, reverse=False, rules='"hold"', extra="", **kwargs):
        prices = '["BBB.csv","AAA.csv"]' if reverse else '["AAA.csv","BBB.csv"]'
        self.cfg.write_text(f"prices={prices}\nrules=[{rules}]\n{extra}", encoding="utf8")
        return run_experiment(self.cfg, directory, **kwargs)

    def cli(self, *args, expected=0):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["experiment", *map(str, args)]), expected)
        return json.loads(output.getvalue())

    def test_inspect_reconciles_close_and_filters_future_information(self):
        def lookup(day):
            return inspect_account(self.left, "g0001", "hold", day=day)

        first = lookup("2024-01-02")
        self.assertEqual(first["fills"], [])
        self.assertIsNone(first["change"])
        self.assertIsNone(first["previous_equity"])
        buy = lookup("2024-01-03")
        self.assertEqual(buy["previous_equity"], 1_000_000)
        self.assertEqual(buy["change"], -99_495)
        self.assertEqual(buy["close"]["equity"], 900_505)
        self.assertEqual(buy["fills"][0]["signal"], "2024-01-02")
        self.assertEqual(buy["fills"][0]["fee"], 495)
        self.assertEqual(buy["fills"][0]["units"], 99)
        self.assertNotIn("open_at_end", buy)
        self.assertNotIn("terminal_usd", buy)
        final = self.cli("inspect", self.left, "--group", "g0001", "--rule", "hold")
        self.assertEqual(final["close"]["pending_div"], 9900)
        self.assertEqual(final["close"]["equity"], 1_108_405)
        self.assertEqual(final["open_at_end"][0]["pnl"], 108_405)
        self.assertEqual(final["fills"], [])
        self.assertEqual(final["drawdown"], 0)

    def test_invalid_days_and_account_names(self):
        with self.assertRaisesRegex(ValueError, "recorded session"):
            inspect_account(self.left, "g0001", "hold", day="2024-01-06")
        for group, rule in (("../extra", "hold"), ("g9999", "hold"), ("g0001", "wrong")):
            with self.assertRaisesRegex(ValueError, "unknown group or rule"):
                inspect_account(self.left, group, rule)

    def test_reordered_groups_compare_by_identity_and_dump_all_rows(self):
        self.run_plan(self.right, reverse=True)
        result = self.cli("diff", self.left, self.right, "--json", "--out", self.out, "--check")
        self.assertTrue(result["equivalent"])
        self.assertNotEqual(result["left_id"], result["right_id"])
        self.assertEqual(result["counts"]["unchanged"], 2)
        self.assertEqual(result, json.loads((self.out / "diff.json").read_text(encoding="utf8")))
        with (self.out / "diff.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["left_group"], "g0001")
        self.assertEqual(rows[0]["right_group"], "g0002")
        self.assertNotIn(self.root.name, json.dumps(result))
        self.assertIn("unchanged: 2", (self.out / "report.md").read_text(encoding="utf8"))
        with self.assertRaises(FileExistsError):
            diff_experiments(self.left, self.right, out=self.out)

    def test_absent_accounts_have_no_deltas(self):
        self.run_plan(self.right, rules='"w75"')
        forward = self.cli("diff", self.left, self.right, "--check", "--json", expected=1)
        self.assertEqual(forward["counts"]["right_only"], 2)
        self.assertEqual(forward["comparable"], 2)
        reverse = diff_experiments(self.right, self.left)
        self.assertEqual(reverse["counts"]["left_only"], 2)
        for row in reverse["accounts"]:
            self.assertEqual(row["ret_delta_pp"], 0 if row["rule"] == "hold" else None)

    def test_different_inputs_affect_only_the_corresponding_symbol(self):
        (self.root / "BBB.csv").write_text(
            PRICES.replace("AAA", "BBB").replace("110", "112"), encoding="utf8"
        )
        self.run_plan(self.right)
        result = diff_experiments(self.left, self.right)
        self.assertEqual(result["comparable"], 1)
        a, b = result["accounts"]
        self.assertEqual(a["state"], "unchanged")
        self.assertEqual(b["state"], "incompatible")
        self.assertEqual(b["conditions"], ["prices"])
        self.assertIn("ret", b["metrics"])
        self.assertIn("daily", b["ledgers"])
        self.assertIsNone(b["ret_delta_pp"])
        self.assertNotEqual(b["left_ret"], b["right_ret"])

    def test_capital_fx_and_source_are_checked_separately(self):
        self.run_plan(self.right, extra="capital=20000\nfx=2")
        result = diff_experiments(self.left, self.right)
        self.assertEqual(result["counts"]["incompatible"], 2)
        for row in result["accounts"]:
            self.assertEqual(row["conditions"], ["fx", "initial_base"])
            self.assertIsNone(row["fee_delta_usd"])
        code = self.root / "test.py"
        code.write_text("class Signal:\n    def on_close(self, bar): return 0\n", encoding="utf8")
        self.run_plan(self.root / "v1", signals={"example": code})
        code.write_bytes(code.read_bytes() + b"\n")
        self.run_plan(self.root / "v2", signals={"example": code})
        code.unlink()
        with patch("stocklab.experiment.load_factory", side_effect=AssertionError):
            result = diff_experiments(self.root / "v1", self.root / "v2")
            self.assertEqual(result["counts"]["unchanged"], 2)
            self.assertEqual(result["counts"]["incompatible"], 2)
            self.assertEqual(result["accounts"][0]["conditions"], ["signal"])
            inspect_account(self.root / "v1", "g0001", "example")

    def test_numeric_deltas_are_right_minus_left(self):
        def perturb(*args):
            stats = summarize(*args)
            stats["ret"] += 0.01
            stats["dd"] -= 0.02
            stats["fee_usd"] += 0.40
            stats["orders"] += 2
            return stats

        with patch("stocklab.experiment.summarize", perturb):
            self.run_plan(self.right)
        row = diff_experiments(self.left, self.right)["accounts"][0]
        self.assertEqual(row["state"], "changed")
        self.assertEqual(row["ledgers"], [])
        self.assertAlmostEqual(row["ret_delta_pp"], 1)
        self.assertAlmostEqual(row["dd_delta_pp"], -2)
        self.assertEqual(row["fee_delta_usd"], 0.4)
        self.assertEqual(row["orders_delta"], 2)

    def test_ledger_only_change_is_detected_even_when_metrics_are_identical(self):
        def different_serialization(folder, *args):
            save(folder, *args)
            path = folder / "fills.csv"
            path.write_bytes(path.read_bytes().replace(b",100.0,", b",100.00,"))

        with patch("stocklab.experiment.save", different_serialization):
            self.run_plan(self.right)
        result = diff_experiments(self.left, self.right)
        self.assertFalse(result["equivalent"])
        self.assertEqual(result["counts"]["changed"], 2)
        row = result["accounts"][0]
        self.assertEqual(row["metrics"], [])
        self.assertEqual(row["ledgers"], ["fills"])
        self.assertEqual(row["ret_delta_pp"], 0.0)

    def test_distinct_sample_and_horizon_never_pair_by_date_alone(self):
        config = (
            'demo=true\nrules=["hold"]\n'
            "periods=[[2021-12-31,2022-12-30],[2022-12-30,2023-12-29]]\n"
        )
        self.cfg.write_text(config, encoding="utf8")
        run_experiment(self.cfg, self.root / "periods")
        self.cfg.write_text(config + "rolling_months=12\n", encoding="utf8")
        run_experiment(self.cfg, self.root / "windows")
        paired = diff_experiments(self.root / "periods", self.root / "windows")
        self.assertEqual(paired["counts"]["unchanged"], 6)
        self.assertEqual(paired["counts"]["right_only"], 6)
        self.cfg.write_text(config + "holdout_from=2022-12-30\n", encoding="utf8")
        run_experiment(self.cfg, self.root / "split")
        split = diff_experiments(self.root / "periods", self.root / "split")
        self.assertEqual(split["comparable"], 0)
        self.assertEqual(split["counts"]["left_only"], 6)
        self.assertEqual(split["counts"]["right_only"], 6)

    def test_reject_damaged_run_even_if_only_another_account_was_requested(self):
        self.run_plan(self.right)
        (self.right / "books" / "g0002" / "daily.csv").write_bytes(b"incomplete")
        with self.assertRaisesRegex(ValueError, "damaged group g0002"):
            inspect_account(self.right, "g0001", "hold")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
            main(["experiment", "diff", str(self.left), str(self.right), "--out", str(self.out)])
        self.assertEqual(exc.exception.code, 2)
        self.assertFalse(self.out.exists())
