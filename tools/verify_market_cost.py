"""Linux CLI only. Compare market-cost-v1 with pinned Backtrader source in isolation."""

import argparse
import csv
import hashlib
import io
import json
import math
import subprocess
from pathlib import Path

import research_market_cost as model
from verify_system_sources import isolated, market

SOURCES = {
    "magic": (
        "magic-alt/stock",
        "c58679562aba64613efe06d6015de0be0d234a44",
        [
            "LICENSE",
            "src/backtest/engine.py",
            "src/bt_plugins/base.py",
            "src/bt_plugins/fees_cn.py",
            "src/strategies/backtrader_registry.py",
            "src/strategies/multifactor_backtrader_strategy.py",
            "src/strategies/donchian_backtrader_strategy.py",
            "src/strategies/bollinger_backtrader_strategy.py",
        ],
    ),
    "quant": (
        "wzp0514/quantp-public",
        "14d936e12bfc232db6fa2d8864a2f374c55ae6bc",
        [
            "LICENSE",
            "backtest/engine/bt_runner.py",
            "data/cleaner/a_share_constraints.py",
            "backtest/strategies/builtin/mean_revert.py",
            "config/settings.yaml",
            "backtest/strategies/experimental/resonance.py",
        ],
    ),
}
BT = "1.9.78.123"


def digest(obj):
    raw = json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def sources(args):
    files = {}
    pins = {}
    for name, (repo, rev, paths) in SOURCES.items():
        root = getattr(args, name)

        def read(path, root=root, rev=rev):
            return subprocess.check_output(
                ["git", "--no-replace-objects", "-C", str(root), "show", rev + ":" + path]
            ).decode()

        content = {path: read(path) for path in paths}
        if not content["LICENSE"].startswith("MIT License"):
            raise ValueError("License mismatch")
        pins[repo] = {
            "revision": rev,
            "sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in content.items()},
        }
        files.update({k: v for k, v in content.items() if k.endswith(".py")})
    if digest(pins) != "08a636d2c9672d5a5d8e5a8c57d32c0f2254e07ca51a26237f5329b15c0f38ee":
        raise ValueError("Unreviewed source bytes")
    return files, pins


def reference():
    confine()  # noqa: F821
    import logging
    import sys
    import textwrap
    import types

    import backtrader as bt
    import pandas as pd

    job = json.load(sys.stdin)
    if bt.__version__ != job["bt"]:
        raise ValueError("Backtrader version mismatch")
    src = job["files"]

    def lines(path, start, end):
        return textwrap.dedent("\n".join(src[path].splitlines()[start - 1 : end]))

    def module(name, body="", **inject):
        obj = types.ModuleType(name)
        sys.modules[name] = obj
        obj.__dict__.update(inject)
        exec(compile(body, name, "exec"), obj.__dict__)  # noqa: S102
        return obj

    module("plugins")
    registry = module("plugins.base", src["src/bt_plugins/base.py"])
    module("plugins.fees", src["src/bt_plugins/fees_cn.py"], __package__="plugins")
    don = module("don", src["src/strategies/donchian_backtrader_strategy.py"])
    boll = module("boll", src["src/strategies/bollinger_backtrader_strategy.py"])
    multi = module("multi", src["src/strategies/multifactor_backtrader_strategy.py"])
    qp = "backtest/engine/bt_runner.py"
    ma = "src/backtest/engine.py"
    for name in ("config", "data", "data.cleaner", "backtest", "backtest.engine"):
        module(name)
    module("config.log", get_logger=logging.getLogger)
    module("data.cleaner.a_share_constraints", src["data/cleaner/a_share_constraints.py"])
    module(
        "backtest.engine.bt_runner", lines(qp, 30, 224), bt=bt, logger=logging.getLogger("runner")
    )
    res = module("res", src["backtest/strategies/experimental/resonance.py"])
    mean = module("mean", src["backtest/strategies/builtin/mean_revert.py"])

    class Probe(bt.Strategy):
        params = (("a_share_mode", True), ("magic", False))

        def next(self):
            i = len(self) - 1
            if i == 1:
                self.close()
            elif i == 0:
                if self.p.magic:
                    self.buy()
                else:
                    self.buy(size=100)
            else:
                qty = job["script"].get(str(i), 0)
                if qty:
                    (self.buy if qty > 0 else self.sell)(size=abs(qty))

    class Unsupported(Exception):
        pass

    def run_one(key, bars):
        trace = [[d, 0, 0, "-", 0, 0.0, 0.0, 0, 0.0, 0.0] for d, *_ in bars]
        frame = pd.DataFrame(bars, columns=["date", "open", "high", "low", "close", "volume"])
        frame["date"] = pd.to_datetime(frame["date"])
        parent = {
            "donchian": don.DonchianStrategy,
            "multifactor": multi.MultiFactorSelectionStrategy,
            "bollinger": boll.BollingerStrategy,
            "quant_diagnostic": mean.MeanRevertStrategy,
            "quant_default": mean.MeanRevertStrategy,
            "quant_resonance": res.ResonanceStrategy,
        }.get(key, Probe)

        class Observed(parent):
            def record(self, sign, func, args, kwargs):
                if kwargs.get("exectype") not in (None, bt.Order.Market):
                    raise Unsupported((bt.Order.ExecTypes[kwargs["exectype"]], kwargs.get("size")))
                row = trace[len(self) - 1]
                if row[1]:
                    raise ValueError("Multiple orders")
                row[1] = sign
                order = func(*args, **kwargs)
                if order:
                    if order.exectype != bt.Order.Market:
                        raise ValueError("Expected market")
                    row[2] = order.created.size
                return order

            def buy(self, *args, **kwargs):
                return self.record(1, super().buy, args, kwargs)

            def sell(self, *args, **kwargs):
                return self.record(-1, super().sell, args, kwargs)

            def notify_order(self, order):
                super().notify_order(order)
                if order.status not in (order.Accepted, order.Submitted):
                    fill = order.executed
                    trace[len(self) - 1][3:7] = [
                        order.getstatusname(),
                        fill.size,
                        fill.price,
                        fill.comm,
                    ]

        class Journal(bt.Analyzer):
            def next(self):
                s = self.strategy
                trace[len(s) - 1][7:] = [s.position.size, s.broker.getcash(), s.broker.getvalue()]

        space = {
            "bt": bt,
            "cash": 100000.0,
            "initial_cash": 100000.0,
            "params": {},
            "slippage": 0.001,
            "load_fee": registry.load_fee,
            "load_sizer": registry.load_sizer,
            "df": frame,
            "stamp_duty": 0.0005,
            "symbol": "",
            "asset_type": "",
            "strategy_class": Observed,
            "a_share_mode": True,
            "strategy_params": {"stop_loss_pct": 0} if key == "quant_diagnostic" else {},
        }
        quant = key.startswith("quant")
        if quant:
            space["commission"] = 0.00025
            space["AShareCommission"] = sys.modules["backtest.engine.bt_runner"].AShareCommission
            exec(lines(qp, 324, 363) + "\n" + lines(qp, 374, 374), space)  # noqa: S102
        else:
            space["commission"] = 0.001
            exec(lines(ma, 376, 402), space)  # noqa: S102
            space["cerebro"].adddata(bt.feeds.PandasData(dataname=frame.set_index("date")))
            space["cerebro"].addstrategy(Observed, **({"magic": True} if parent == Probe else {}))
        cerebro = space["cerebro"]
        cerebro.addanalyzer(Journal)
        info = cerebro.broker.getcommissioninfo(cerebro.datas[0]).p
        rates = [
            info.commission,
            info.min_commission,
            getattr(info, "transfer_fee", 0),
            info.stamp_duty,
            cerebro.broker.p.slip_perc,
        ]
        try:
            exec(lines(qp, 395, 395) if quant else lines(ma, 506, 506), space)  # noqa: S102
        except Unsupported as exc:
            if key != "quant_default":
                raise
            return {"blocked": exc.args[0]}
        else:
            return {"rates": rates, "trace": trace}

    results = [run_one(key, bars) for key, bars in job["cases"]]
    print(json.dumps(results, allow_nan=False))


def compare(expected, actual):
    for i, (row, other) in enumerate(zip(expected, actual, strict=True)):
        for j, (x, y) in enumerate(zip(row, other, strict=True)):
            if x != y and not (j in (5, 6, 8, 9) and math.isclose(x, y, rel_tol=0, abs_tol=1e-8)):
                raise ValueError((i, j, row, other))


def run(args):
    files, pins = sources(args)
    fixtures = {"edge": model.probe()}
    for mode in ("trend", "cycle", "shock"):
        rows = csv.DictReader(io.StringIO(market(mode, 768)["prices"]))
        fixtures[mode] = [
            [r["Date"], *(float(r[x]) for x in ("Open", "High", "Low", "Close", "Volume"))]
            for r in rows
        ]
    config = {
        "trace_fields": [
            "date",
            "intent",
            "submitted",
            "status",
            "filled",
            "price",
            "fee",
            "shares",
            "cash",
            "equity",
        ],
        "default_parameters": {
            "donchian": [20, 10, 14, 20],
            "bollinger": [20, 2, "pierce", "mid", 14, 30],
            "multifactor": [20, 60, 20, 20, 20, 60, 0, 14, 2],
            "quant_mean_revert": [20, 2],
            "quant_resonance": [
                10,
                30,
                14,
                35,
                1.5,
                20,
                3,
                True,
                60,
                False,
                None,
                True,
                0.05,
                False,
            ],
        },
        "version": model.VERSION,
        "backtrader": BT,
        "cash": model.CASH,
        "execution": "next_open",
        "kind": "market",
        "profiles": {k: v.describe() for k, v in model.RULES.items()},
        "script": model.SCRIPT,
        "quant_diagnostic": {"a_share_mode": True, "stop_loss_pct": 0},
        "source": pins,
        "code": {
            p.name: hashlib.sha256(p.read_text().encode()).hexdigest()
            for p in map(Path, (__file__, model.__file__))
        },
        "inputs": {k: digest(v) for k, v in fixtures.items()},
    }
    report = {"config": config, "snapshot": digest(config), "cases": []}
    cases = [("quant_default", fixtures["shock"])]
    labels = []
    for mode, bars in fixtures.items():
        for key in model.RULES:
            if key.endswith("_probe") != (mode == "edge"):
                continue
            labels.extend([mode] * 3)
            cases.extend(
                (key, bars[:n]) for n in ([10, 4, 7] if mode == "edge" else [768, 257, 513])
            )
    results = isolated(
        reference, {"files": files, "cases": cases, "script": model.SCRIPT, "bt": BT}
    )
    report["quant_default"] = results.pop(0)
    if report["quant_default"] != {"blocked": ["Stop", 0]}:
        raise ValueError(report["quant_default"])
    for i, ((key, bars), ref) in enumerate(zip(cases[1:], results, strict=True)):
        params = model.RULES[key]
        if ref["rates"] != [
            params.commission,
            params.minimum,
            params.transfer,
            params.stamp,
            params.slip,
        ]:
            raise ValueError(ref["rates"])
        trace = model.replay(key, bars)
        if (
            key != "quant_resonance"
            and i % 3 == 0
            and not any(row[3] == "Completed" for row in trace)
        ):
            raise ValueError("Inactive full trace")
        compare(trace, ref["trace"])
        if i % 3 == 0:
            full = trace
            original = ref["trace"]
        else:
            compare(full[: len(bars)], trace)
            compare(original[: len(bars)], ref["trace"])
        report["cases"].append(
            {
                "key": key,
                "mode": labels[i],
                "upstream": ref["trace"],
                "bars": len(bars),
                "input": digest(bars),
                "reference": digest(ref["trace"]),
                "fills": sum(r[3] == "Completed" for r in trace),
                "margin": sum(r[3] == "Margin" for r in trace),
                "fees": sum(r[6] for r in trace),
                "equity": trace[-1][-1],
                "trace": trace,
            }
        )
    for key in model.RULES:
        if not any(c["key"] == key and c["fills"] for c in report["cases"]):
            raise ValueError(("Inactive", key))
    report["inputs"] = fixtures
    report["evidence"] = digest(report)
    with args.output.open("x") as stream:
        json.dump(report, stream, allow_nan=False)
    print(report["snapshot"], report["evidence"], len(results), "comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("magic", "quant", "output"):
        parser.add_argument(arg, type=Path)
    run(parser.parse_args())
