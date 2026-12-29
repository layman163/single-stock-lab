"""Optional provider checks use only generated data and local calendar rules."""

import builtins
from contextlib import redirect_stdout
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from stocklab.cli import main
from stocklab.demo import generate
from stocklab.experiment import run_experiment
from stocklab.indicators import TALib
from stocklab.market import exchange_days, read_market
from stocklab.research import Study
from stocklab.rules import signals


class ProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        generate(self.root / "data")
        self.csv = self.root / "data" / "DEMO.csv"
        self.symbol, self.bars = read_market(self.csv)

    def test_do_not_silently_change_providers(self):
        # Swapping sys.modules can unload a newly imported native extension.
        # Block just the two optional imports and leave the module cache alone.
        original = builtins.__import__

        def missing(name, *args, **kwargs):
            if name in {"pandas_market_calendars", "talib"}:
                raise ImportError(name)
            return original(name, *args, **kwargs)

        with patch("builtins.__import__", missing):
            with self.assertRaisesRegex(RuntimeError, "research"):
                exchange_days("NYSE", "2023-02-03", "2023-02-07")
            with self.assertRaisesRegex(RuntimeError, "research"):
                Study(self.symbol, self.bars, indicators="talib")
        with self.assertRaisesRegex(ValueError, "indicators"):
            Study(self.symbol, self.bars, indicators="other")
        with self.assertRaisesRegex(ValueError, "either"):
            read_market(self.csv, calendar=set(), exchange="NYSE")
        with self.assertRaisesRegex(ValueError, "exchange"):
            read_market(self.csv, exchange="unknown")

    @unittest.skipUnless(find_spec("pandas_market_calendars"), "needs research extra")
    def test_exchange_gap_and_closed_session(self):
        checked = read_market(self.csv, exchange="NYSE")[1]
        self.assertEqual(checked[:-1], self.bars[:-1])
        self.assertEqual(checked[-1], self.bars[-1]._replace(month_end=True))
        self.assertEqual(
            exchange_days("NASDAQ", "2024-12-24", "2024-12-26"), {"2024-12-24", "2024-12-26"}
        )
        rows = self.csv.read_text(encoding="utf8").splitlines()
        self.csv.write_text("\n".join(r for r in rows if "2024-01-31" not in r), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "missing session 2024-01-31"):
            read_market(self.csv, exchange="NYSE")
        # Add a Saturday before the first valid session.
        self.csv.write_text(
            "\n".join([rows[0], rows[1].replace("2021-01-04", "2021-01-02"), *rows[1:]]),
            encoding="utf8",
        )
        with self.assertRaisesRegex(ValueError, "outside calendar 2021-01-02"):
            read_market(self.csv, exchange="NYSE")

    @unittest.skipUnless(find_spec("talib"), "needs research extra")
    def test_talib_lookbacks_and_prefixes(self):
        for rule in ("cross", "ma200", "macd", "rsi", "band", "channel", "pullback"):
            with self.subTest(rule=rule):
                states = signals(self.bars, rule, indicators="talib")
                self.assertTrue(all(type(v) is int for v in states))
                for size in (2, 34, 199, 500):
                    self.assertEqual(
                        states[:size], signals(self.bars[:size], rule, indicators="talib")
                    )
                if rule != "macd":
                    self.assertEqual(states, signals(self.bars, rule))
        self.assertEqual(TALib([1.0] * 25).rsi(14)[-1], 50)
        import talib
        import numpy as np

        hist = talib.MACD(np.array([b.tr for b in self.bars]))[2]
        self.assertEqual(
            signals(self.bars, "macd", indicators="talib"),
            [0 if i < 34 else 1 if h > 0 else -1 for i, h in enumerate(hist)],
        )

    @unittest.skipUnless(
        find_spec("pandas_market_calendars") and find_spec("talib"), "needs research extra"
    )
    def test_cli_batch_and_resume(self):
        cfg = self.root / "research.toml"
        out = self.root / "results"
        config = 'demo=true\nrules=["ma200"]\nexchange="NYSE"\nindicators="talib"\n'
        cfg.write_text(config, encoding="utf8")
        with redirect_stdout(StringIO()) as log:
            main(
                [
                    "demo",
                    "--indicators",
                    "talib",
                    "--exchange",
                    "NYSE",
                    "--rules",
                    "ma200",
                    "--json",
                ]
            )
        single = json.loads(log.getvalue())
        batch = run_experiment(cfg, out)
        self.assertIn("TA-Lib", batch["libraries"])
        self.assertIn("pandas-market-calendars", batch["libraries"])
        self.assertEqual(single["libraries"], batch["libraries"])
        self.assertEqual(batch, run_experiment(cfg, out, resume=True))
        with patch("stocklab.experiment.library_versions", return_value={"TA-Lib": "changed"}):
            with self.assertRaisesRegex(ValueError, "changed"):
                run_experiment(cfg, out, resume=True)
        cfg.write_text(config.replace("talib", "builtin"), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "changed"):
            run_experiment(cfg, out, resume=True)
