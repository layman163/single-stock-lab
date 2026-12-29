"""The extension API must observe only completed events on its own leg."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.cli import main, parse_signals
from stocklab.demo import generate
from stocklab.experiment import reproduce_experiment, run_experiment, verify_experiment
from stocklab.market import read_market
from stocklab.research import Study, select_rules
from stocklab.rules import check_name

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "ma200.py"


class SignalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        generate(self.root / "data")
        self.study = Study(*read_market(self.root / "data" / "DEMO.csv"))
        self.cfg = self.root / "plan.toml"
        self.cfg.write_text('prices=["data/DEMO.csv"]\nrules=["hold"]\n', encoding="utf8")
        self.out = self.root / "batch"

    def test_multiple_sources_cli_and_archive(self):
        with redirect_stdout(StringIO()) as log:
            main(
                [
                    "demo",
                    "--rules",
                    "ma200",
                    "--custom",
                    str(EXAMPLE),
                    "--signal",
                    f"a={EXAMPLE}",
                    "--signal",
                    f"b={EXAMPLE}",
                    "--json",
                    "--out",
                    str(self.root / "single"),
                ]
            )
        obj = json.loads(log.getvalue())
        self.assertEqual(list(obj["results"]), ["hold", "ma200", "custom", "a", "b"])
        for label in ("custom", "a", "b"):
            self.assertEqual(obj["results"][label], obj["results"]["ma200"])
        paths = dict(a=EXAMPLE, b=EXAMPLE)
        r = run_experiment(self.cfg, self.out, signals=paths, custom=EXAMPLE)
        self.assertEqual(r["rules"], ["hold", "custom", "a", "b"])
        self.assertNotIn(str(self.root), json.dumps(r))
        self.assertIn("signal/b", r["inputs_sha256"])
        self.assertTrue(
            reproduce_experiment(
                self.out, self.cfg, self.root / "new", signals=paths, custom=EXAMPLE
            )["reproduced"]
        )
        (self.out / "signal-b.py.txt").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "snapshot changed"):
            verify_experiment(self.out)

    def test_missing_or_duplicate_names(self):
        for value in (
            "hold",
            "stage",
            "all",
            "custom",
            "../unsafe",
            "x-y",
            "",
            "3",
            "Capital",
            "x" * 32,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check_name(value)
        for value in (["aaa"], ["aaa="], ["x=a.py", "x=b.py"]):
            with self.assertRaises(ValueError):
                parse_signals(value)
        self.assertEqual(select_rules(["hold"], strategies={"test": 1}), ("hold", "test"))
        with self.assertRaises(ValueError):
            run_experiment(self.cfg, self.out, signals={"hold": EXAMPLE})
        self.assertFalse(self.out.exists())

    def test_callbacks_respect_warmup_fills_lag_and_boundaries(self):
        observations = []

        class Recorder:
            def __init__(self):
                self.captured = []
                observations.append(self.captured)
                self.view = None

            def on_account(self, view):
                self.view = view

            def on_close(self, bar):
                self.captured.append((bar.day, self.view))
                return 1

        bars = self.study.bars
        for scenario, fill_index in [("base", 1), ("combined", 2)]:
            observations.clear()
            result = self.study.compare(
                ["hold"],
                start=bars[5].day,
                end=bars[14].day,
                scenario=scenario,
                strategies={"recorder": Recorder},
            )
            book = result["recorder"]
            self.assertEqual(book.path, result["hold"].path)
            trace = observations[0]
            self.assertEqual([day for day, view in trace], [b.day for b in bars[:15]])
            self.assertTrue(all(view is None for _, view in trace[:5]))
            for i, (day, view) in enumerate(trace[5:]):
                self.assertEqual(view.mark.day, day)
                self.assertEqual(view.mark, book.path[i])
                self.assertEqual(view.fill, book.fills[0] if i == fill_index else None)
                self.assertEqual(view.open_cycle is None, i < fill_index)
            with self.assertRaises(AttributeError):
                trace[-1][1].mark.shares = 123

    def test_feedback_changes_next_order_and_keeps_signals_separate(self):
        class AfterFill:
            def on_account(self, view):
                self.snapshot = view

            def on_close(self, bar):
                v = self.snapshot
                if v.rounds:
                    return 0
                if v.fill:
                    return -1
                return 1

        a = self.study.compare(["hold"], strategies={"one": AfterFill, "two": AfterFill})
        self.assertEqual(a["one"].path, a["two"].path)
        self.assertEqual(a["one"].rounds, 1)
        self.assertEqual(len(a["one"].fills), 2)
        buy, sell = a["one"].fills
        self.assertEqual(buy.day, sell.signal)
        self.assertGreater(sell.day, buy.day)
        self.assertNotEqual(a["one"].path, a["hold"].path)

    def test_preview_and_verification_do_not_import_sources(self):
        source = self.root / "private.py"
        source.write_text("raise AssertionError('never execute')", encoding="utf8")
        self.assertIn("sample", run_experiment(self.cfg, signals={"sample": source})["rules"])
        run_experiment(self.cfg, self.out, signals={"sample": EXAMPLE})
        with patch("stocklab.experiment.load_factory", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "inputs_sha256"):
                verify_experiment(self.out, config=self.cfg, signals={"sample": source})

    def test_prefix_checks_distinguish_enter_from_rebalance(self):
        outcomes = iter([1, 1.0])

        class Ambiguous:
            def __init__(self):
                self.state = next(outcomes)

            def on_close(self, bar):
                return self.state

        with self.assertRaisesRegex(ValueError, "deterministic"):
            self.study.compare(["hold"], strategy=Ambiguous)
