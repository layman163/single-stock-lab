import csv
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from stocklab.cli import main
from stocklab.demo import generate
from stocklab.experiment import run_experiment
from stocklab.market import read_calendar, read_market
from stocklab.research import Study

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def cli(*args):
    output = StringIO()
    with redirect_stdout(output):
        main(list(map(str, args)))
    return output.getvalue()


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "runs" / "batch"
        self.cfg = self.root / "plan.toml"
        self.cfg.write_text('prices = ["data/DEMO.csv"]\nrules = ["w75"]\n', encoding="utf8")
        self.data = self.root / "data"
        generate(self.data)
        self.price = self.data / "DEMO.csv"
        self.index = self.data / "INDEX.csv"

    def test_compare_uses_same_baseline_as_cli(self):
        study = Study(*read_market(self.price))
        raw = json.loads(cli("run", self.price, "--rules", "w75", "--json"))
        self.assertEqual(list(study.compare(["w75"])), list(raw["results"]))
        self.assertEqual(list(study.compare(["w75"], include_hold=False)), ["w75"])
        self.assertEqual(list(study.compare()), ["hold", "w75", "ma200", "vol"])

    def test_reference_catches_missing_month_end(self):
        rows = self.price.read_text(encoding="utf8").splitlines()
        self.price.write_text("\n".join(r for r in rows if "2024-01-31" not in r), encoding="utf8")
        self.assertFalse(json.loads(cli("data", "validate", self.price))["calendar_checked"])
        with self.assertRaisesRegex(ValueError, "missing session 2024-01-31"):
            read_market(self.price, calendar=read_calendar(self.index))
        with self.cfg.open("a", encoding="utf8") as f:
            f.write('calendar = "data/INDEX.csv"\n')
        with self.assertRaisesRegex(ValueError, "missing session"):
            run_experiment(self.cfg, self.out)
        self.assertFalse(self.out.exists())

    def test_demo_ledger_groups_and_report(self):
        args = ["experiment", "run", EXAMPLES / "research.toml"]
        plan = json.loads(cli(*args, "--dry-run"))
        self.assertEqual(plan["comparisons"], 36)
        cli(*args, "--out", self.out)
        summary = json.loads((self.out / "summary.json").read_text(encoding="utf8"))
        self.assertEqual(summary["id"], plan["id"])
        self.assertEqual(len(summary["results"]), 36)
        with (self.out / "results.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 36)
        groups = {}
        for r in summary["results"]:
            groups.setdefault(r["group"], {})[r["rule"]] = r
        self.assertEqual(len(groups), 12)
        for group in groups.values():
            for r in group.values():
                self.assertAlmostEqual(r["excess"], r["ret"] - group["hold"]["ret"])
        self.assertIn("complete", cli("experiment", "list", self.out.parent))
        self.assertIn(
            (self.out / "report.md").read_text(encoding="utf8"),
            cli("experiment", "compare", self.out),
        )

    def test_resume_only_recalculates_damaged_group(self):
        with self.cfg.open("a", encoding="utf8") as f:
            f.write('scenarios = ["base","cost"]\n')
        original = run_experiment(self.cfg, self.out)
        with self.assertRaises(FileExistsError):
            run_experiment(self.cfg, self.out)
        damaged = self.out / "books" / "g0002" / "daily.csv"
        expected = damaged.read_bytes()
        damaged.write_bytes(b"partial")
        (self.out / "summary.json").unlink()
        self.assertIn("partial", cli("experiment", "list", self.out.parent))
        with patch.object(Study, "compare", autospec=True, side_effect=Study.compare) as calculate:
            self.assertEqual(run_experiment(self.cfg, self.out, resume=True), original)
            self.assertEqual(calculate.call_count, 1)
            self.assertEqual(calculate.call_args.kwargs["scenario"], "cost")
        self.assertEqual(damaged.read_bytes(), expected)
        with self.price.open("a", encoding="utf8") as stream:
            stream.write("\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            run_experiment(self.cfg, self.out, resume=True)

    def test_custom_opt_in_and_no_execution_on_preview(self):
        custom = self.root / "rule.py"
        custom.write_text("raise RuntimeError('should not run')", encoding="utf8")
        plan = run_experiment(self.cfg, custom=custom)
        self.assertEqual(plan["rules"], ["hold", "w75", "custom"])
        self.assertNotIn(self.root.name, json.dumps(plan))
        result = run_experiment(self.cfg, self.out, custom=EXAMPLES / "ma200.py")
        self.assertEqual(result["results"][-1]["rule"], "custom")
        self.assertTrue((self.out / "signal.py.txt").is_file())

    def test_bad_config_fails_before_writing(self):
        for setting in (
            'scenario="lag"',
            'prices=["data/DEMO.csv","data/DEMO.csv"]',
            'periods=[["2024-01-01","2024-01-02"]]',
            'custom="untrusted.py"',
        ):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                prefix = "" if setting.startswith("prices=") else 'prices=["data/DEMO.csv"]\n'
                self.cfg.write_text(prefix + setting, encoding="utf8")
                run_experiment(self.cfg, self.out)
        self.assertFalse(self.out.exists())
