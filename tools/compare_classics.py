"""Research-only AAPL daily comparison. No network, accounts, or live signals.

Run from the checkout with .venv/bin/python tools/compare_classics.py fit DIR
and then .venv/bin/python tools/compare_classics.py test DIR. The second stage
replays only the locked selections, and refuses changed input data or settings.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/web"))
import intraday
import marketdata
import server
import strategy_params
from stocklab.market import exchange_days, read_market
from stocklab.research import SCENARIOS

# Immutable pre-tuning baseline for reproducing the comparison, independent of UI defaults.
ORIGINAL = {
    "combo5": dict(
        name="双均线与MACD", method="all",
        members=[
            dict(rule="cross", params=dict(fast=20, slow=60)),
            dict(rule="macd", params=dict(fast=12, slow=26, signal=9)),
        ],
    ),
    "combo6": dict(
        name="长均线通道突破", method="all",
        members=[
            dict(rule="ma200", params=dict(period=200)),
            dict(rule="channel", params=dict(entry=55, exit=20)),
        ],
    ),
    "combo7": dict(
        name="顺势回调 RSI(2)", method="all",
        members=[
            dict(rule="ma200", params=dict(period=200)),
            dict(rule="rsi", params=dict(period=2, buy=10, sell=70)),
        ],
    ),
    "combo8": dict(
        name="布林带超跌反弹", method="all",
        members=[
            dict(rule="band", params=dict(period=20, multiplier=2)),
            dict(rule="rsi", params=dict(period=14, buy=30, sell=50)),
        ],
    ),
    "combo9": dict(
        name="量价趋势三选二", method="vote", threshold=2,
        members=[
            dict(rule="ma200", params=dict(period=50)),
            dict(rule="adx", params=dict(period=14, threshold=25)),
            dict(rule="cmf", params=dict(period=20, threshold=5)),
        ],
    ),
    "combo10": dict(
        name="六成底仓加趋势", method="weighted",
        members=[
            dict(rule="hold", weight=60, params=dict(allocation=100)),
            dict(rule="ma200", weight=40, params=dict(period=200)),
        ],
    ),
}
START, SPLIT, END = "2020-12-31", "2025-12-31", "2026-12-28"
CASH = 10_000
TRAIN = ("base", "cost", "lag")
CHECK = (*TRAIN, "combined")
FIELDS = ("ret", "dd", "orders", "fee_usd", "terminal_usd", "exposure")


def snapshot():
    data = json.loads((ROOT / "cache/daily/AAPL.json").read_text())
    assert data["symbol"] == "AAPL" and data["currency"] == "USD"
    rows = [r for r in data["rows"] if "2019-01-14" <= r[0] <= END]
    assert [r[0] for r in rows] == sorted(exchange_days("NASDAQ", "2019-01-14", END))
    return dict(rows=rows, pay=data["pay"], provider=data["provider"])


def prices(data, start, end):
    rows = [(r[0], *map(Decimal, r[1:5]), *r[5:]) for r in data["rows"] if r[0] <= end]
    notes = []
    csv_text, _ = marketdata.as_csv("AAPL", rows, "USD", data["pay"], start, end, notes)
    return csv_text, notes


def candidates(key):
    """Small coarse grids. Never use later prices or return paths to build candidates."""
    def member(rule, **params):
        return dict(rule=rule, params=params)

    def config(method, members, weights=()):
        p = dict(name=ORIGINAL[key]["name"], method=method, members=members)
        if weights:
            p["members"] = [dict(m, weight=w) for m, w in zip(members, weights, strict=True)]
        if method == "vote":
            p["threshold"] = 2
        return p

    def pairs(a, b):
        yield config("all", [a, b])
        yield config("any", [a, b])
        yield config("weighted", [a, b], (50, 50))
        yield config("weighted", [member("hold", allocation=100), a, b], (60, 20, 20))

    windows = (20, 50, 100, 150, 200, 250)
    if key == "combo5":
        for (a, b), (x, y, z) in product(
            [(5, 20), (10, 50), (20, 60), (20, 100), (30, 150), (50, 200)],
            [(8, 17, 9), (12, 26, 9), (19, 39, 9), (24, 52, 18)],
        ):
            yield from pairs(member("cross", fast=a, slow=b), member("macd", fast=x, slow=y, signal=z))
    elif key == "combo6":
        for n, (a, b) in product(windows, [(20, 10), (55, 10), (55, 20), (55, 55), (100, 50)]):
            yield from pairs(member("ma200", period=n), member("channel", entry=a, exit=b))
    elif key == "combo7":
        for n, (a, b) in product(windows, [(5, 50), (5, 90), (10, 70), (10, 90), (20, 80), (20, 90)]):
            yield from pairs(member("ma200", period=n), member("rsi", period=2, buy=a, sell=b))
    elif key == "combo8":
        for n, width, r, (a, b) in product(
            (10, 20, 30), (1.5, 2), (5, 14), [(30, 50), (30, 70), (40, 70)]
        ):
            band = member("band", period=n, multiplier=width)
            rsi = member("rsi", period=r, buy=a, sell=b)
            yield from pairs(band, rsi)
            yield config("any", [band, rsi, member("ma200", period=200)])
    elif key == "combo9":
        for n, adx, cmf, threshold in product(
            windows, (20, 25, 30), (20, 60), (0, 5, 10)
        ):
            yield config("vote", [
                member("ma200", period=n), member("adx", period=14, threshold=adx),
                member("cmf", period=cmf, threshold=threshold),
            ])
    elif key == "combo10":
        for n, w in product((10, *windows), (30, 40, 50, 60, 70, 80, 90)):
            yield config("weighted", [member("hold", allocation=100), member("ma200", period=n)], (w, 100-w))


def won(s, b):
    return s["ret"] > b["ret"] and s["dd"] > b["dd"]


def rank(results, benchmark):
    # Negative drawdowns: larger means shallower. Avoid rewarding a cash-only account.
    b, h = results["base"], benchmark["base"]
    wins = sum(won(results[k], benchmark[k]) for k in TRAIN)
    score = sum(w * (math.log1p(results[k]["ret"]) + 0.5 * results[k]["dd"])
                for k, w in zip(TRAIN, (0.6, 0.2, 0.2), strict=True))
    return (won(b, h), b["dd"] > h["dd"], wins, score, -b["orders"])


def metrics(result):
    return {field: result[field] for field in FIELDS}


def screen(job):
    key, price_file = job
    _, bars = read_market(price_file)
    assert bars[-1].day == SPLIT
    offset = next(i for i, bar in enumerate(bars) if bar.day == START)
    labels = [b.day for b in bars[offset:]]
    grid = list(candidates(key))
    original = ORIGINAL[key]
    assert original in grid
    assert len(grid) == len({json.dumps(p, sort_keys=True) for p in grid})
    # Share signal calculations across candidates. Every book uses the web ledger.
    ids = strategy_params.COMBOS
    results = []
    benchmark = {}
    for start in range(0, len(grid), len(ids)):
        batch = grid[start:start+len(ids)]
        config = {slot: dict(p, name=slot) for slot, p in zip(ids, batch)}
        names = ("hold", *config)
        params = strategy_params.resolve(dict(strategy_params=config), names)
        scores = [{} for _ in batch]
        for scenario in TRAIN:
            _, values = intraday.compare(
                bars, offset, bars, (), names, CASH, SCENARIOS[scenario], labels,
                params=params, daily_mode=True,
            )
            benchmark[scenario] = metrics(values["hold"])
            for i, slot in enumerate(config):
                scores[i][scenario] = metrics(values[slot])
        results.extend(dict(params=p, metrics=m, rank=rank(m, benchmark)) for p, m in zip(batch, scores))
    winner = max(results, key=lambda row: row["rank"])
    return key, dict(count=len(grid), wins=sum(r["rank"][0] for r in results),
                     winner=winner, original=results[grid.index(original)], benchmark=benchmark,
                     trials=results)


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def save(path, data):
    with path.open("x", encoding="utf8") as out:
        json.dump(data, out, ensure_ascii=False, allow_nan=False, indent=2)


def fit(directory, data):
    directory.mkdir(parents=True, exist_ok=False)
    price_file = directory / "train.csv"
    csv_text, notes = prices(data, START, SPLIT)
    price_file.write_text(csv_text, encoding="utf8")
    selected = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for key, outcome in pool.map(screen, [(key, price_file) for key in ORIGINAL]):
            trials = outcome.pop("trials")
            selected[key] = outcome
            save(directory / (key + ".json"), trials)
            print(key, outcome["wins"], "/", outcome["count"], outcome["winner"], flush=True)
    frozen = dict(start=START, split=SPLIT, end=END, capital=CASH, data=digest(data),
                  notes=notes, baseline=ORIGINAL, selected=selected)
    save(directory / "frozen.json", frozen)
    print("locked", digest(frozen))


def test(directory, data):
    frozen = json.loads((directory / "frozen.json").read_text())
    assert (START, SPLIT, END, CASH) == tuple(frozen[k] for k in ("start", "split", "end", "capital"))
    assert frozen["data"] == digest(data) and frozen["baseline"] == ORIGINAL
    plans = frozen["selected"]
    cases = {"original": ORIGINAL, "fitted": {k: v["winner"]["params"] for k,v in plans.items()}}
    results = {}
    spans = {"development": (START, SPLIT), "holdout": (SPLIT, END),
             "early": (START, "2022-12-30"), "late": ("2022-12-30", SPLIT),
             "continuous": (START, END)}
    with tempfile.TemporaryDirectory() as folder:
        server.RUNS = Path(folder)
        for label, (start, end) in spans.items():
            csv_text, notes = prices(data, start, end)
            item = results[label] = dict(start=start, end=end, notes=notes)
            for scenario in CHECK if label in ("development", "holdout") else ("base",):
                row = item[scenario] = {}
                for variant, params in cases.items():
                    run = server.run(dict(start=start, end=end, prices=csv_text, capital=CASH,
                                          rules=list(params), strategy_params=params, scenario=scenario))
                    meta = run["meta"]
                    assert meta["strategy_params"]["hold"] == {"allocation":100}
                    assert all(s["first_ready"] == start for s in meta["combination_status"].values())
                    values = {k: metrics(v) for k, v in meta["results"].items()}
                    row[variant] = values
                    assert values["hold"] == row["original"]["hold"]
                    if label == "development" and scenario in TRAIN:
                        for k in params:
                            target = "winner" if variant == "fitted" else "original"
                            assert values[k] == plans[k][target]["metrics"][scenario]
                print(label, scenario, [(k,round(s['ret']*100,2),round(s['dd']*100,2))
                                        for k,s in row["fitted"].items()])
    save(directory / "tested.json", dict(lock=digest(frozen), results=results))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=("fit", "test"))
    ap.add_argument("directory", type=Path)
    args = ap.parse_args()
    (fit if args.stage == "fit" else test)(args.directory, snapshot())
