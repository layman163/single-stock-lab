"""Offline, annual AAPL SIP experiments. Requires a populated local Stock Lab cache.

Use 'fit DIR' before 'test DIR'. Reads no API keys. Does not change web presets.
The training and verification windows each start from cash, separately by year.
"""
import argparse
from bisect import bisect_left, bisect_right
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/web"))
import bar_rules
import barstore
import intraday
import marketdata
import minute_store
import strategy_params
import technical
from stocklab.market import read_market
from stocklab.research import SCENARIOS

TRAIN = (2022, 2023, 2024, 2025)
TEST = 2026
END = "2026-12-28"
CASH = 10_000
BASELINE = strategy_params.CLASSICS
FRAMES = minute_store.PERIODS
FIELDS = ("ret", "dd", "orders", "fee_usd")
SCENES = ("base", "cost", "lag")


def candidates(key):
    """Preserve each recipe's member set, voting rule and meaning."""
    def recipe(values, weights=None):
        plan = BASELINE[key]
        members = []
        for i, (m, args) in enumerate(zip(plan["members"], values, strict=True)):
            params = dict(zip(m["params"], args, strict=True))
            member = dict(rule=m["rule"], params=params)
            if weights:
                member["weight"] = weights[i]
            members.append(member)
        name = plan["name"]
        if key == "combo10":
            name = "零一二三四五六七八九"[weights[0] // 10] + "成底仓加趋势"
        return dict(plan, members=members, name=name)

    ma = (30, 60, 120, 200, 250, 390, 500)
    if key == "combo5":
        for cross, macd in product(
            [(10, 30), (20, 60), (30, 120), (50, 200), (80, 250), (120, 390), (150, 500)],
            [(8, 17, 9), (12, 26, 9), (24, 52, 18), (48, 104, 36), (96, 208, 72)],
        ):
            yield recipe([cross, macd])
    if key == "combo6":
        for n, channel, weights in product(
            ma, [(20, 10), (55, 20), (120, 60), (250, 120), (390, 195)],
            [(60, 20, 20), (70, 10, 20), (80, 10, 10), (90, 5, 5)],
        ):
            yield recipe([(100,), (n,), channel], weights)
    if key == "combo7":
        for n, levels in product(
            ma, [(5, 70), (10, 70), (10, 90), (20, 90), (20, 95), (30, 98)]
        ):
            yield recipe([(n,), (2, *levels)])
    if key == "combo8":
        for n, band, rsi in product(
            ma, [(20, 2), (40, 2.5), (80, 2)],
            [(5, 30, 50), (7, 20, 70), (14, 30, 70), (14, 30, 80)],
        ):
            yield recipe([band, rsi, (n,)])
    if key == "combo9":
        for n, adx, cmf in product(
            ma, [(14, 20), (14, 30), (28, 25), (56, 20)],
            [(20, 5), (60, 0), (120, 5), (240, 10)],
        ):
            yield recipe([(n,), adx, cmf])
    if key == "combo10":
        for n, w in product(ma, (50, 60, 70, 80, 90)):
            yield recipe([(100,), (n,)], (w, 100 - w))


def grid():
    out = {key: list(candidates(key)) for key in BASELINE}
    for key, group in out.items():
        assert BASELINE[key] in group
        assert len({json.dumps(p, sort_keys=True) for p in group}) == len(group)
        for p in group:
            assert strategy_params.resolve(dict(strategy_params={key: p}), [key])[key] == p
    return out


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def write(file, data):
    with file.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)


class Window:
    def __init__(self, frame, year):
        minutes = FRAMES[frame]
        self.slots = bar_rules.bars_per_day("USD", minutes)
        daily = barstore.get("AAPL", "sip")
        end = END if year == TEST else f"{year}-12-31"
        start = f"{year}-01-01"
        rows = [r for r in daily["rows"] if "2021-08-02" <= r[0] <= end]
        days = [r[0] for r in rows]
        self.lo = bisect_left(days, start)
        self.first = self.lo - math.ceil(501 / self.slots) - 2
        assert self.first >= 0 and 240 <= len(days) - self.lo <= 255
        assert (len(days) - self.lo) * self.slots <= 120_000
        self.days = days
        notes, factors = [], {}
        csv, _ = marketdata.as_csv("AAPL", rows, "USD", daily["pay"], days[self.lo],
                                   days[-1], notes, factors=factors)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "prices.csv"
            path.write_text(csv)
            _, self.daily = read_market(path)
        self.factors = factors
        with closing(sqlite3.connect(minute_store.DB_PATH.as_uri() + "?mode=ro", uri=True)) as db:
            data = list(db.execute(
                "SELECT day,prices FROM intraday WHERE symbol='AAPL' AND feed='Alpaca SIP' "
                "AND provider='Alpaca SIP' AND minutes=? AND day BETWEEN ? AND ? ORDER BY day",
                (minutes, days[self.first], days[-1]),
            ))
        if [r[0] for r in data] != days[self.first:]:
            raise ValueError(f"Missing AAPL SIP cache for {frame}, {year}")
        self.rows = [(r[0], *map(Decimal, r[1:5]), r[5]) for _, x in data for r in json.loads(x)]
        self.stamps = [r[0] for r in self.rows]
        assert self.stamps == sorted(set(self.stamps))
        self.offset = bisect_left(self.stamps, days[self.lo])
        self.labels = self.stamps[self.offset:]
        self.history = {}
        self.summary = dict(year=year, start=self.labels[0], end=self.labels[-1],
                            bars=len(self.labels), sessions=len(days) - self.lo, notes=notes,
                            digest=fingerprint([csv, data]))
        self.tape = self.series(260)[-len(self.labels):]

    def series(self, need):
        # Same per-component warm-up and total-return rebasing as intraday.run.
        first = self.lo - math.ceil(max(need, 260) / self.slots) - 2
        if first not in self.history:
            offset = bisect_left(self.stamps, self.days[first])
            self.history[first] = intraday.make_bars(self.rows[offset:], self.daily, self.factors)
        return self.history[first]

    def indicators(self, member):
        k, p = member["rule"], member["params"]
        history = self.series(max(technical.needed(k, p), p.get("exit", 0) + 1))
        assert len(history) - len(self.tape) >= technical.needed(k, p) - 1
        values = np.array(technical.signals(history, k, p)[-len(self.tape):], dtype=np.int8)
        # Zero retains the last direction within the replay, never before its start.
        last = np.maximum.accumulate(np.where(values, np.arange(len(values)) + 1, 0))
        return np.r_[np.int8(0), values][last] > 0


class Screen:
    """Reuse the real ledger. Skip inactive intraday bars, then restore every mark."""

    def __init__(self, window):
        self.window = window
        bars = window.tape
        self.close = np.array([round(b.close * 10**8) for b in bars], dtype=np.int64)
        self.keep = np.zeros(len(bars), dtype=bool)
        self.keep[0] = self.keep[-1] = True
        for i in range(1, len(bars)):
            if bars[i].day != bars[i-1].day:
                self.keep[i-1:i+1] = True
        self.levels = {}

    def decisions(self, plan):
        if plan is None:
            return np.array([0]), [1]
        weights = plan["method"] == "weighted"
        total = np.zeros(len(self.keep), dtype=np.int16)
        for m in plan["members"]:
            ident = m["rule"], tuple(m["params"].items())
            if ident not in self.levels:
                self.levels[ident] = self.window.indicators(m)
            total += self.levels[ident] * m.get("weight", 1)
        if not weights:
            total = (total >= plan.get("threshold", 1)).astype(np.int8)
        ix = np.flatnonzero(np.diff(total, prepend=0))
        if weights:
            assert sum(m["weight"] for m in plan["members"]) == 100
            return ix, [t / 100 if t else -1 for t in total[ix].tolist()]
        return ix, [1 if t else -1 for t in total[ix]]

    def measure(self, actions, scenario):
        indices, states = actions
        cfg = SCENARIOS[scenario]
        # Preserve the decision, execution, and all intermediate prices, plus
        # both sides of every settlement boundary, even on non-trading days.
        keep = self.keep.copy()
        for step in range(cfg.extra_delay + 2):
            keep[(indices + step).clip(max=len(keep)-1)] = True
        cuts = np.flatnonzero(keep)
        signals = [0] * len(cuts)
        for i, state in zip(np.searchsorted(cuts, indices).tolist(), states, strict=True):
            signals[i] = state
        tape = self.window.tape
        book = intraday.replay([tape[i] for i in cuts.tolist()], signals, "combo",
                               CASH * 100, cfg)
        # Reprice all skipped closes, including the worst intraday drawdown.
        spans = np.diff(cuts, append=len(keep))
        shares = np.repeat([m.shares for m in book.path], spans)
        cash = np.repeat([m.equity - m.exposure for m in book.path], spans)
        equity = cash + (shares * self.close + 500_000) // 1_000_000
        assert np.array_equal(equity[cuts], [m.equity for m in book.path])
        return dict(ret=float(equity[-1] / equity[0] - 1),
                    dd=float(np.min(equity / np.maximum.accumulate(equity)) - 1),
                    orders=len(book.fills), fee_usd=sum(f.fee for f in book.fills)/100)


def metric(m):
    return {k: m[k] for k in FIELDS}


def official(window, frame, plans, scenario):
    """Unabridged replay via the web comparison engine for final verification."""
    names = ("hold", *plans)
    params = strategy_params.resolve(dict(timeframe=frame, strategy_params=plans), names)
    work = window.series(260)
    requirements = {slot: max(technical.needed(k, p), p.get("exit", 0) + 1)
                    for slot, k, p in strategy_params.components(params)}
    _, outcome = intraday.compare(
        work, len(work) - len(window.tape), window.daily, (), names, CASH, SCENARIOS[scenario],
        window.labels, params=params, slots=window.slots, history_for=lambda slot: window.series(requirements[slot]),
    )
    return {k: metric(m) for k, m in outcome.items()}


def screen(frame, year, folder):
    window = Window(frame, year)
    calc = Screen(window)
    outcome = {"hold": [calc.measure(calc.decisions(None), "base")]}
    for key, group in grid().items():
        outcome[key] = [calc.measure(calc.decisions(plan), "base") for plan in group]
        print(frame, year, key, len(group), flush=True)
    write(folder / f"{frame}-{year}.json", dict(data=window.summary, outcome=outcome))


def aggregate(years):
    # A geometric mean of independent years, not a single continuous trade.
    return dict(ret=math.expm1(sum(math.log1p(x["ret"]) for x in years) / len(years)),
                dd=min(x["dd"] for x in years), orders=sum(x["orders"] for x in years))


def utility(m):
    return math.log1p(m["ret"]) + 0.5 * m["dd"]


def win(m, hold):
    return m["ret"] > hold["ret"] and m["dd"] > hold["dd"]


def rank(m, hold):
    return win(m, hold), utility(m), -m["orders"]


def shortlist(folder, frame):
    tables = [json.loads((folder / f"{frame}-{y}.json").read_text()) for y in TRAIN]
    baseline = aggregate([t["outcome"]["hold"][0] for t in tables])
    result = {}
    for k, group in grid().items():
        scores = [aggregate([t["outcome"][k][i] for t in tables]) for i in range(len(group))]
        order = sorted(range(len(group)), key=lambda i: rank(scores[i], baseline), reverse=True)
        chosen = list(dict.fromkeys(order[:6] + [group.index(BASELINE[k])]))
        result[k] = {i: group[i] for i in chosen}
    return result


def stress(frame, year, folder, finalists):
    window = Window(frame, year)
    saved = json.loads((folder / f"{frame}-{year}.json").read_text())
    assert window.summary == saved["data"]
    calc = Screen(window)
    selected = {}
    for k, group in {"hold": {0: None}, **finalists}.items():
        selected[k] = {}
        for i, plan in group.items():
            actions = calc.decisions(plan)
            row = {"base": saved["outcome"][k][i]}
            row.update({s: calc.measure(actions, s) for s in SCENES[1:]})
            selected[k][i] = row
    return selected


def select(frame, annual):
    group = grid()
    def scores(key, i):
        return {s: aggregate([a[key][i][s] for a in annual]) for s in SCENES}
    hold = scores("hold", 0)
    selected = {}
    for key, plans in group.items():
        def score(i):
            m = scores(key, i)
            u = sum(w * utility(m[s]) for s, w in zip(SCENES, (0.6, 0.2, 0.2), strict=True))
            return win(m["base"], hold["base"]), u, -m["base"]["orders"]
        best = max(annual[0][key], key=score)
        selected[key] = dict(index=best, n=len(plans), params=plans[best], train=scores(key, best),
                             old=scores(key, plans.index(BASELINE[key])))
    return dict(hold=hold, selected=selected, annual=annual)


def fit(folder, workers):
    folder.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(screen, frame, y, folder) for frame in FRAMES for y in TRAIN]
        for job in as_completed(jobs):
            job.result()
        finalists = {f: shortlist(folder, f) for f in FRAMES}
        jobs = {f: [pool.submit(stress, f, y, folder, finalists[f]) for y in TRAIN]
                for f in FRAMES}
        chosen = {f: select(f, [job.result() for job in tasks]) for f, tasks in jobs.items()}
    locked = dict(grid=fingerprint(grid()), capital=CASH, train=TRAIN, test=TEST, end=END,
                  baseline=BASELINE, results=chosen)
    write(folder / "locked.json", locked)
    print("locked", fingerprint(locked), flush=True)


def evaluate(frame, year, folder, choices):
    window = Window(frame, year)
    new = {k: row["params"] for k, row in choices["selected"].items()}
    if year in TRAIN:
        saved = json.loads((folder / f"{frame}-{year}.json").read_text())
        assert saved["data"] == window.summary
        fast = choices["annual"][TRAIN.index(year)]
        check = official(window, frame, new, "base")
        for k, m in check.items():
            index = 0 if k == "hold" else choices["selected"][k]["index"]
            assert m == fast[k][str(index)]["base"], (frame, year, k, m, fast[k][str(index)])
        return dict(sample=window.summary, verified=check)
    result = dict(sample=window.summary)
    for group, plans in (("tuned", new), ("previous", BASELINE)):
        result[group] = {s: official(window, frame, plans, s) for s in SCENES}
    return result


def test(folder, workers):
    locked = json.loads((folder / "locked.json").read_text())
    assert locked["grid"] == fingerprint(grid()) and locked["baseline"] == BASELINE
    assert (locked["capital"], locked["train"], locked["test"], locked["end"]) == (
        CASH, list(TRAIN), TEST, END
    )
    verified = {f: {} for f in FRAMES}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(evaluate, f, y, folder, locked["results"][f]): (f, y)
                for f in FRAMES for y in (TEST, *TRAIN)}
        for job in as_completed(jobs):
            f, y = jobs[job]
            verified[f][y] = job.result()
            print("verified", f, y, flush=True)
    write(folder / "verified.json", dict(locked=fingerprint(locked), periods=verified))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=["fit", "test"])
    cli.add_argument("directory", type=Path)
    cli.add_argument("--workers", type=int, default=5)
    args = cli.parse_args()
    (fit if args.phase == "fit" else test)(args.directory, args.workers)
