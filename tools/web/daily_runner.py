"""Isolated daily web worker. Only accepts validated settings and server-owned paths."""

from dataclasses import asdict
from pathlib import Path
import csv
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combinations
import intraday
import strategy_params
from stocklab import __version__
from stocklab.artifacts import digest, save
from stocklab.demo import generate
from stocklab.indicators import library_versions
from stocklab.market import read_market
from stocklab.research import SCENARIOS


def run(folder, output, settings):
    demo = settings["demo"]
    if demo:
        generate(folder / "sample")
        prices = folder / "sample" / "DEMO.csv"
        benchmark = prices.with_name("INDEX.csv")
    else:
        prices = folder / "prices.csv"
        benchmark = folder / "benchmark.csv"
    symbol, bars = read_market(prices)
    ref, index = read_market(benchmark) if benchmark.exists() else (None, ())
    if ref == symbol:
        raise ValueError("choose a distinct benchmark")
    dates = {b.day: i for i, b in enumerate(bars)}
    start = settings.get("start") or ("2021-12-31" if demo else bars[0].day)
    end = settings.get("end") or bars[-1].day
    if start not in dates or end not in dates or start >= end:
        raise ValueError("start and end must be two increasing session dates from the CSV")
    bars = bars[: dates[end] + 1]
    labels = [b.day for b in bars[dates[start] :]]
    params = settings["strategy_params"]
    indicators = settings.get("indicators", "builtin")
    market = next((p for k, p in strategy_params.leaves(params) if k == "market"), None)
    if market:
        index = [b for b in index if b.day <= end]
        if not set(labels).issubset(b.day for b in index):
            raise ValueError("benchmark missing a session")
        if market["mode"] == "bars":
            index = [(b.day, b.tr) for b in index]
    cfg = SCENARIOS[settings["scenario"]]
    capital = settings["capital"]
    diagnostics, decisions, chart = {}, [], {}
    books, results = intraday.compare(
        bars,
        dates[start],
        bars,
        index,
        tuple(params),
        capital,
        cfg,
        labels,
        params=params,
        daily_mode=True,
        diagnostics=diagnostics,
        decisions=decisions,
        chart=chart,
        indicators=indicators,
    )
    hashes = {"prices": digest(prices)}
    if ref:
        hashes["benchmark"] = digest(benchmark)
    meta = dict(
        version=__version__,
        demo=demo,
        symbol=symbol,
        exchange=None,
        indicators=indicators,
        libraries=library_versions(None, indicators),
        calendar_checked=False,
        benchmark=ref,
        start=start,
        end=end,
        initial_base=capital,
        initial_usd=capital,
        fx=1.0,
        anchor=None,
        scenario=settings["scenario"],
        assumptions=asdict(cfg),
        verified_full_interval=False,
        rolling_months=None,
        windows_per_rule=0,
        inputs_sha256=hashes,
        results=results,
        strategy_params=params,
        combination_status=diagnostics,
        **intraday.timing(params, None),
    )
    save(output, meta, books, [], None)
    combinations.write_decisions(output, params, decisions)
    # Keep the plot data in the temporary input directory, out of retained reports.
    (folder / "chart.json").write_text(
        json.dumps(chart, allow_nan=False, separators=(",", ":")), encoding="utf-8"
    )


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]), Path(sys.argv[2]), json.load(sys.stdin))
    except (ValueError, ArithmeticError, csv.Error, RuntimeError) as exc:
        print("stocklab: error: " + str(exc), file=sys.stderr)
        sys.exit(1)
