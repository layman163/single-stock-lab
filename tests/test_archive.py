"""Exercise preflight, matched comparisons, corruption, interruption and clean replay."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.archive import list_runs
from stocklab.experiment import reproduce_experiment, run_experiment, verify_experiment
from stocklab.reports import aggregate
from stocklab.research import Study

PLAN = """
demo = true
rules = ["w75"]
scenarios = ["base","cost"]
periods = [[2021-12-31,2022-12-30],[2022-12-30,2024-12-31]]
holdout_from = 2022-12-30
rolling_months = 12
warmup_sessions = 150
"""


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / "trial"
        self.replay = self.root / "replay"
        self.cfg = self.root / "plan.toml"
        self.cfg.write_text(
            'demo=true\nrules=["w75"]\nperiods=[[2021-12-31,2022-01-14]]', encoding="utf8"
        )

    def test_complete_separation_and_identical_group_replay(self):
        self.cfg.write_text(PLAN, encoding="utf8")
        plan = run_experiment(self.cfg)
        self.assertEqual(plan["primary_comparisons"], 24)
        self.assertEqual(plan["comparisons"], 192)
        self.assertFalse(self.run.exists())
        r = run_experiment(self.cfg, self.run)
        self.assertEqual(len(r["results"]), 192)
        self.assertEqual(len(r["statistics"]), 16)
        for a in r["statistics"]:
            count = 39 if a["months"] and a["sample"] == "holdout" else 3
            self.assertEqual(a["accounts"], count)
            self.assertEqual(a["ahead"] + a["tied"] + a["behind"], count)
            self.assertEqual(a["profitable"] + a["losing"] + a["flat"], count)
            if a["rule"] == "hold":
                self.assertEqual(a["tied"], count)
                self.assertEqual(a["median_dd_improvement"], 0)
        for x in r["results"]:
            self.assertEqual(x["sample"] == "holdout", x["start"] >= plan["holdout_from"])
            if x["sample"] == "development":
                self.assertLessEqual(x["end"], plan["holdout_from"])
        self.assertEqual(verify_experiment(self.run, config=self.cfg)["groups"], 96)
        self.assertNotIn(self.root.name, (self.run / "manifest.json").read_text(encoding="utf8"))

    def test_pair_before_aggregating(self):
        rows = [
            dict(
                rule="sample",
                sample="main",
                scenario="base",
                months=0,
                orders=2,
                ret=r,
                dd=-0.2,
                excess=r - h,
                dd_improvement=d,
                open_losses=l,
            )
            for r, h, d, l in ((0.1, 0.2, 0.2, 1), (0.2, -0.4, -0.1, 0), (-0.5, -0.6, 0.2, 1))
        ]
        result = aggregate(rows)[0]
        self.assertAlmostEqual(result["median_excess"], 0.1)
        self.assertEqual(
            (result["profitable"], result["ahead"], result["smaller_dd"], result["both"]),
            (2, 2, 2, 1),
        )
        self.assertEqual(result["with_open_loss"], 2)

    def test_invalid_splits_and_windows_fail_preflight(self):
        for change in [
            'holdout_from="2023-01-03"',
            'holdout_from="2021-12-31"',
            "warmup_sessions=300",
            "warmup_sessions=true",
            "rolling_months=false",
            "rolling_months=0",
            "rolling_months=13",
        ]:
            key = change.split("=")[0]
            new = "\n".join(line for line in PLAN.splitlines() if not line.startswith(key))
            self.cfg.write_text(new + "\n" + change, encoding="utf8")
            with self.subTest(change=change), self.assertRaises(ValueError):
                run_experiment(self.cfg, self.run)
            self.assertFalse(self.run.exists())

    def test_group_damage_and_report_repair(self):
        first = run_experiment(self.cfg, self.run)
        for filename in ("daily.csv", "cycles.csv", "fills.csv", "summary.json", "complete.sha256"):
            path = self.run / "books" / "g0002" / filename
            original = path.read_bytes()
            path.write_bytes(b"interrupted")
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "g0002"):
                verify_experiment(self.run)
            with patch.object(
                Study, "compare", autospec=True, side_effect=Study.compare
            ) as compute:
                self.assertEqual(first, run_experiment(self.cfg, self.run, resume=True))
                self.assertEqual(compute.call_count, 1)
            self.assertEqual(path.read_bytes(), original)
        for name in ("report.md", "statistics.csv", "results.csv", "summary.json"):
            path = self.run / name
            path.write_bytes(b"replaced")
            with self.assertRaisesRegex(ValueError, name):
                verify_experiment(self.run)
            with patch.object(Study, "compare", side_effect=AssertionError):
                run_experiment(self.cfg, self.run, resume=True)
            self.assertTrue(verify_experiment(self.run)["verified"])

    def test_failed_run_resumes_after_one_completed_group(self):
        compare = Study.compare

        def fail_second(study, *args, **kwargs):
            if study.symbol == "DEMO2":
                raise KeyboardInterrupt
            return compare(study, *args, **kwargs)

        with patch.object(Study, "compare", fail_second), self.assertRaises(KeyboardInterrupt):
            run_experiment(self.cfg, self.run)
        self.assertFalse((self.run / "summary.json").exists())
        self.assertEqual(list(list_runs(self.root))[0]["state"], "partial")
        with self.assertRaisesRegex(ValueError, "integrity.json"):
            verify_experiment(self.run)
        with patch.object(Study, "compare", autospec=True, side_effect=compare) as compute:
            run_experiment(self.cfg, self.run, resume=True)
            self.assertEqual(compute.call_count, 2)
        self.assertTrue(reproduce_experiment(self.run, self.cfg, self.replay)["reproduced"])
        self.assertEqual(
            (self.run / "integrity.json").read_bytes(),
            (self.replay / "integrity.json").read_bytes(),
        )
        with self.assertRaises(FileExistsError):
            reproduce_experiment(self.run, self.cfg, self.replay)

    def test_verify_uses_only_data_and_names_changed_fields(self):
        signal = Path(__file__).resolve().parents[1] / "examples" / "ma200.py"
        run_experiment(self.cfg, self.run, custom=signal)
        with patch("stocklab.experiment.load_factory", side_effect=AssertionError):
            self.assertFalse(verify_experiment(self.run)["inputs_checked"])
            self.assertTrue(
                verify_experiment(self.run, config=self.cfg, custom=signal)["inputs_checked"]
            )
            run_experiment(self.cfg, self.run, custom=signal, resume=True)
        old = self.run / "signal.py.txt"
        old.write_text('raise AssertionError("do not execute")', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "signal snapshot"):
            verify_experiment(self.run)
        old.write_bytes(signal.read_bytes())
        self.cfg.write_text("demo=true\ncapital=2000\n", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "initial_base"):
            reproduce_experiment(self.run, self.cfg, self.replay, custom=signal)
        self.assertFalse(self.replay.exists())

    def test_invalid_entry_does_not_hide_valid_experiments(self):
        run_experiment(self.cfg, self.run)
        self.replay.mkdir()
        (self.replay / "manifest.json").write_bytes(b"{")
        self.assertEqual([r["state"] for r in list_runs(self.root)], ["invalid", "complete"])
        self.assertEqual([r["name"] for r in list_runs(self.root, symbol="UNKNOWN")], ["replay"])
        path = self.run / "manifest.json"
        info = json.loads(path.read_text(encoding="utf8"))
        info["initial_base"] = 5
        path.write_text(json.dumps(info), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "manifest"):
            verify_experiment(self.run)
