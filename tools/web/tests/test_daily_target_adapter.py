"""The source signal stays independent of the Studio portfolio policy."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from daily_target_adapter import DAILY, ON_CHANGE, DailyTarget


class DailyTargetTests(unittest.TestCase):
    def test_reject_missing_capabilities(self):
        for requirement in (
            "minute_bars",
            "cross_asset",
            "margin",
            "limit",
            "intrabar_path",
            "price_slippage",
            "external_signal",
            "adjusted_turnover",
        ):
            with (
                self.subTest(requirement=requirement),
                self.assertRaisesRegex(ValueError, requirement),
            ):
                DailyTarget("daily", frozenset({requirement}))
        with self.assertRaisesRegex(ValueError, "intraday"):
            DailyTarget("intraday", frozenset())
        with self.assertRaisesRegex(ValueError, "identifier"):
            DAILY.build("Bad Name", "X", "return 0")

    def test_real_equity_and_rejected_weight(self):
        logic, wrapper = DAILY.build("Example", "X", "return .5")
        self.assertEqual(ON_CHANGE.build("Example", "X", "return .5")[0], logic)
        for adapter, want in ((DAILY, [5, 4, -4]), (ON_CHANGE, [5, -4])):
            # Exercise only the locally generated wrapper, never external code.
            emitted = []
            weights = iter([0.5, 0.5, -0.5])
            ctx = {
                "bt": SimpleNamespace(Strategy=object),
                "DailySignal": lambda weights=weights: SimpleNamespace(
                    step=lambda *bar: next(weights)
                ),
            }
            exec(adapter.studio("Example"), ctx)  # noqa: S102
            obj = ctx["Example"]()
            obj.data = SimpleNamespace(
                datetime=SimpleNamespace(date=lambda i: None),
                open=[10],
                high=[10],
                low=[10],
                close=[10],
                volume=[1],
            )
            obj.order_target_size = lambda target, emitted=emitted: emitted.append(target)
            for cash in (100, 99, 99):
                obj.broker = SimpleNamespace(getvalue=lambda cash=cash: cash)
                obj.next()
            self.assertEqual(emitted, want)
            self.assertEqual(wrapper, DAILY.studio("Example"))

    def test_catalog_wrappers_match_unchanged_published_bytes(self):
        import import_daily62 as src
        import verify_daily62 as verifier

        entries = verifier.bt.oss_catalog.load()["entries"]
        for name, (_, _, _, _, body) in src.RULES.items():
            (row,) = [
                r
                for r in entries
                if r["framework"] in {p[-1] for p in src.PROJECTS.values()}
                and r["entry"].endswith("_" + name)
            ]
            logic, strategy = DAILY.build(row["entry"], name, body)
            self.assertTrue(row["code"].endswith(f"{logic}\n{strategy}\n"))
