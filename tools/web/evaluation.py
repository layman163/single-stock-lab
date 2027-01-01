"""Bounded local strategy evaluation, with independent books and one price benchmark."""

from dataclasses import dataclass
import hashlib
import json
import math
import re
import secrets
import statistics
import tempfile
from datetime import date, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from threading import Event, Lock, Thread

import evaluation_v2
import diagnostics
import intraday
import bar_rules
import technical
import marketdata
import strategy_params
import studio
import oss_catalog
from stocklab.demo import generate
from stocklab.market import iso, read_market
from stocklab.research import SCENARIOS

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
REPORTS = HERE.parents[1] / "runs" / "evaluation"
VERSION = 1  # The persisted schema stays readable by the existing client.
METHOD_VERSION = "1.3"
MIN_SESSIONS = 60
MAX_GAP_DAYS = 14
WEIGHTS = {"return": 25, "risk": 20, "robustness": 20, "holdout": 15, "stress": 10, "reliability": 10}
NATIVE_NAMES = {
    "hold": "买入持有", "w50": "50% 再平衡", "w75": "75% 再平衡",
    "w90": "90% 再平衡", "stage": "分批投入", "core": "核心卫星",
    "month": "月度趋势", "market": "大盘择时", "mom": "动量",
    "vol": "目标波动率", "trendvol": "趋势控波", **intraday.PERIOD_NAMES,
}


class EvaluationError(ValueError):
    pass


class CoverageError(EvaluationError):
    """Only generated dates and counts go in a public-facing coverage explanation."""


def catalog():
    stocks = json.loads((STATIC / "representative-stocks.json").read_text(encoding="utf8"))
    oss = oss_catalog.load(STATIC)
    native = [{"id": key, "title": NATIVE_NAMES.get(key, key), "engine": "native"}
              for key in strategy_params.SCHEMA if key != "hold"]
    native += [{"id": key, "title": spec["name"], "engine": "native"}
               for key, spec in strategy_params.CLASSICS.items()]
    entries = {row["id"]: row for row in oss["entries"]
               if row["status"] in ("validated", "no_trades") and row.get("code")}
    public = [{"id": key, "title": row["title"], "engine": "studio",
               "framework": row.get("framework", ""), "status": row["status"], "isolated": True}
              for key, row in entries.items()]
    return {"stocks": stocks["stocks"], "native": native, "opensource": public,
            "studio": studio.available(), "weights": WEIGHTS}, entries


def windows(start, split, end, rolling):
    result = [("full", "全区间", start, end),
              ("research", "研究段", start, (date.fromisoformat(split) - timedelta(days=1)).isoformat()),
              ("holdout", "留出段", split, end)]
    if rolling:
        # Calendar-aligned two-year windows with a one-year step, including only complete windows.
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        def year(day, increment):
            try:
                return day.replace(year=day.year + increment)
            except ValueError:
                return day.replace(year=day.year + increment, day=28)
        for i in range(20):
            left = year(first, i)
            right = year(first, i + 2) - timedelta(days=1)
            if right > last:
                break
            result.append((f"roll{i+1}", f"滚动 {left.year}–{right.year}", left.isoformat(), right.isoformat()))
    return result


def validate(req, *, snapshot=None):
    public, sources = snapshot if snapshot is not None else catalog()
    native_ids = {x["id"]: x["title"] for x in public["native"]}
    selected = req.get("strategies")
    if not isinstance(selected, list) or not 1 <= len(selected) <= 200:
        raise EvaluationError("请选择 1–200 条策略。")
    strategies = []
    seen = set()
    for item in selected:
        if not isinstance(item, dict):
            raise EvaluationError("策略格式无效。")
        engine, key = item.get("engine"), item.get("id")
        if not isinstance(key, str) or not isinstance(engine, str) or (engine, key) in seen:
            raise EvaluationError("策略不能重复。")
        seen.add((engine, key))
        if engine == "native" and (key in native_ids or key in strategy_params.COMBOS):
            overrides = {"strategy_params": {key: item["params"]}} if "params" in item else {}
            params = strategy_params.resolve(overrides, (key,))[key]
            strategies.append(dict(engine=engine, id=key, title=params.get("name", native_ids.get(key, key)), params=params))
        elif engine == "studio" and key in sources:
            if not public["studio"]:
                raise EvaluationError("当前环境没有 Python 隔离执行器。请在支持 Studio 的 Linux 环境运行。")
            row = sources[key]
            strategies.append(dict(engine=engine, id=key, title=row["title"], params=row.get("params") or {},
                                   code=row["code"], entry=row["entry"], modules=row.get("modules") or {},
                                   source=row.get("sourceUrl"), code_sha256=hashlib.sha256(row["code"].encode()).hexdigest()))
        elif engine == "studio" and key.startswith("saved:") and len(key) <= 200:
            if not public["studio"]:
                raise EvaluationError("当前环境没有 Python 隔离执行器。")
            code, entry, title = item.get("code"), item.get("entry"), item.get("title")
            params, modules = item.get("params", {}), item.get("modules", {})
            if (not isinstance(code, str) or not code.strip() or len(code.encode()) > 128 * 1024
                    or not isinstance(entry, str) or not 1 <= len(entry) <= 128
                    or not isinstance(title, str) or not 1 <= len(title) <= 120
                    or not isinstance(params, dict) or len(params) > 64
                    or not isinstance(modules, dict) or len(modules) > 32
                    or not all(isinstance(v, str) for v in modules.values())
                    or len(json.dumps([params, modules], ensure_ascii=False).encode()) > 256 * 1024):
                raise EvaluationError("已保存 Python 策略格式或大小无效。")
            strategies.append(dict(engine=engine, id=key, title=title, params=params, code=code,
                                   entry=entry, modules=modules,
                                   code_sha256=hashlib.sha256(code.encode()).hexdigest(),
                                   modules_sha256={k: hashlib.sha256(v.encode()).hexdigest() for k, v in modules.items()}))
        else:
            raise EvaluationError("存在不可运行或未知的策略。")
    source = req.get("source", "ticker")
    symbols = req.get("symbols")
    if source == "demo":
        symbols = ["DEMO"]
    elif source == "ticker":
        if not isinstance(symbols, list) or not 1 <= len(symbols) <= 10:
            raise EvaluationError("请选择 1–10 只股票。")
        try:
            symbols = [marketdata.normalize(s)[0] for s in symbols]
        except marketdata.QuoteError as exc:
            raise EvaluationError(str(exc)) from None
        if len(set(symbols)) != len(symbols):
            raise EvaluationError("股票不能重复。")
    else:
        raise EvaluationError("请选择真实行情或合成演示。")
    try:
        start, split, end = (iso(req[name]) for name in ("start", "split", "end"))
        if not start < split < end or (date.fromisoformat(end) - date.fromisoformat(start)).days > 7305:
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise EvaluationError("请输入递增的开始、留出起始、结束日期，最长 20 年。") from None
    capital, stake = req.get("capital", 100000), req.get("stake", 1)
    if type(capital) is not int or not 100 <= capital <= 1000000000:
        raise EvaluationError("初始资金须为 100–10 亿整数。")
    if type(stake) is not int or not 1 <= stake <= 1000000000:
        raise EvaluationError("Python 默认股数须为正整数。")
    rolling = req.get("rolling", True)
    if type(rolling) is not bool:
        raise EvaluationError("滚动窗口选项无效。")
    periods = windows(start, split, end, rolling)
    # Base + cost on both engines; lag is a native-only scenario. Limit isolated worker launches.
    native_count = sum(s["engine"] == "native" for s in strategies)
    studio_count = len(strategies) - native_count
    cells = len(symbols) * len(periods)
    if cells * native_count * 3 > 12000 or (cells * 2 + len(symbols)) * studio_count > 20000:
        raise EvaluationError("任务过大：原生最多 12000 个情景、Python 最多 20000 次执行。请减少策略、股票或关闭滚动窗口。")
    return dict(source=source, symbols=symbols, start=start, split=split, end=end,
                capital=capital, stake=stake, rolling=rolling, periods=periods, strategies=strategies)


def load_data(plan, symbol, need_reference):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        if plan["source"] == "demo":
            generate(folder / "demo")
            prices = (folder / "demo" / "DEMO.csv").read_text(encoding="utf8")
            reference = (folder / "demo" / "INDEX.csv").read_text(encoding="utf8") if need_reference else None
            quote = {"provider": "合成演示（非真实股票）", "currency": "USD", "notes": []}
        else:
            request = dict(ticker=symbol, start=plan["start"], end=plan["end"])
            try:
                body, quote, _ = marketdata.load(dict(request, rules=["market"] if need_reference else []))
            except marketdata.QuoteError:
                if not need_reference:
                    raise
                body, quote, _ = marketdata.load(request)
                quote["notes"] = [*quote.get("notes", []), "大盘基准不可用；仅依赖它的策略会失败。"]
            prices, reference = body["prices"], body.get("benchmark")
        price_file = folder / "input.csv"
        price_file.write_text(prices, encoding="utf8")
        actual, bars = read_market(price_file)
        if actual != symbol:
            raise EvaluationError("行情代码与请求不一致。")
        ref = ()
        if reference:
            ref_file = folder / "reference.csv"
            ref_file.write_text(reference, encoding="utf8")
            _, ref = read_market(ref_file)
        provenance = {k: quote.get(k) for k in ("provider", "currency", "notes", "cached", "fetched")}
        provenance["prices_sha256"] = hashlib.sha256(prices.encode()).hexdigest()
        provenance["reference_sha256"] = hashlib.sha256(reference.encode()).hexdigest() if reference else None
        return bars, ref, prices, provenance


def curve_metrics(values, capital, fills, turnover, rejected=0, short_bars=0):
    if not values or not all(math.isfinite(x) for x in values) or values[0] <= 0:
        raise EvaluationError("权益曲线无效。")
    # Never hide insolvency or nonpositive equity by skipping returns.
    daily = [b / a - 1 for a, b in zip(values, values[1:])] if min(values) > 0 else []
    vol = statistics.stdev(daily) * math.sqrt(252) if len(daily) > 1 else 0
    downside = math.sqrt(statistics.mean([min(0, x)**2 for x in daily]) * 252) if daily else None
    peak, dd = capital, 0.0
    for value in values:
        peak = max(peak, value)
        dd = min(dd, value / peak - 1)
    return dict(ret=values[-1] / capital - 1, dd=dd,
                sharpe=statistics.mean(daily) * 252 / vol if vol else None,
                downside=downside, volatility=vol if daily else None,
                turnover=turnover, fills=fills, rejected=rejected, short_bars=short_bars,
                insolvent=min(values) <= 0)


SCORED = ("base", "cost")
BENCHMARK = "split-normalized price hold, second open, whole shares, scenario fee"


def price_hold(bars, capital, scenario):
    """One price-only control for all adapters. Never fed back to a strategy."""
    factor = 1
    closes = []
    for bar in reversed(bars):
        closes.append(bar.close / factor)
        factor *= bar.split
    closes.reverse()
    price = bars[1].op / math.prod(b.split for b in bars[2:])
    debit = price * (1 + SCENARIOS[scenario].fee_bp / 10000)
    units = math.floor(capital / debit)
    values = [capital] + [capital - units * debit + units * c for c in closes[1:]]
    turnover = units * price / max(1, statistics.mean(values))
    return values, curve_metrics(values, capital, int(units > 0), turnover)


def prefix_equal(values, fills, prefix, earlier, n):
    # The terminal bar may trigger end-of-run behavior in either adapter.
    return (len(prefix) == n and
            all(type(x) in (int, float) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-5)
                for x, y in zip(prefix[:-1], values[:n-1], strict=True)) and
            [f for f in earlier if f[0] < n-1] == [f for f in fills if f[0] < n-1])


def native_trace(strategy, plan, bars, reference, scenario, *, warmup=True):
    cfg = SCENARIOS[scenario]
    names = ("hold", strategy["id"])
    params = strategy_params.resolve({"strategy_params": {strategy["id"]: strategy["params"]}}, names)
    labels = [b.day for b in bars]
    market = next((p for k, p in strategy_params.leaves(params) if k == "market"), None)
    ref = ()
    if market:
        # The evaluator starts cold in every window. Keep all index sessions
        # inside it, including ones on which the stock may not have traded.
        ref = tuple(b for b in reference if labels[0] <= b.day <= labels[-1])
        check_reference(labels, {b.day for b in ref})
        if market["mode"] == "bars":
            ref = tuple((b.day, b.tr) for b in ref)
    # No entries before the minimum source history exists. Distinguish insufficient
    # warm-up from an intentional cash position; the latter is still a valid result.
    for name, p in strategy_params.leaves({strategy["id"]: params[strategy["id"]]}):
        clock = bar_rules.cadence(name, p, 1)
        if clock:
            ready = clock.earliest_fill(name, 0, cfg.extra_delay) < len(bars)
        elif name in intraday.PERIOD_NAMES:
            ready = len(bars) > technical.needed(name, p) + cfg.extra_delay
        elif name in ("month", "core", "market", "mom", "vol", "trendvol"):
            tape = ref if name == "market" else bars
            decision_bars = tape[:max(0, len(tape)-1-cfg.extra_delay)]
            ends = [i for i, b in enumerate(decision_bars) if b.month_end]
            required = p.get("samples", 0) if name != "mom" else p["steps"] + 1
            ready = len(ends) >= required and bool(ends)
            if name in ("vol", "trendvol"):
                ready = ready and ends[-1] >= p["vol_window"] if ends else False
        else:
            ready = True
        if warmup and not ready:
            raise EvaluationError(f"{name} 暖机历史不足，不能将无成交视为策略表现。")
    books, results = intraday.compare(bars, 0, bars, ref, names, plan["capital"], cfg, labels,
                                     params=params, daily_mode=True, slip_bp=plan.get("_slip_bp", 0))
    key = strategy["id"]
    book = books[key]
    if "_books" in plan:
        plan["_books"].append(book)
    dates = {day: i for i, day in enumerate(labels)}
    fills = [(dates[f.day], f.units, f.price, f.fee) for f in book.fills]
    from stocklab.ledger import quote
    if any(quote(abs(q), price, cfg.fee_bp)[1] != fee for _, q, price, fee in fills):
        raise EvaluationError("实际成交手续费与指定费率不一致，成本压力不可用。")
    return [p.equity / 100 for p in book.path], fills, results[key]["turnover"]


def native_case(strategy, plan, bars, reference, scenario, *, audit=False):
    books = []
    values, fills, turnover = native_trace(strategy, dict(plan, _books=books), bars, reference, scenario)
    metrics = curve_metrics(values, plan["capital"], len(fills), turnover)
    baseline, control = price_hold(bars, plan["capital"], scenario)
    if plan.get("v2"):
        evaluation_v2.enrich(metrics, values, baseline, [b.day for b in bars], plan["capital"])
    if audit:
        labels = [b.day for b in bars]
        metrics["diagnostics"] = diagnostics.diagnose(values, baseline, lambda: diagnostics.native_book(books[0], labels))
        if "_capture" in plan:
            plan["_capture"](labels, values, fills)
        n = len(bars) * 2 // 3
        try:
            # A cold prefix may legitimately still be waiting for warm-up.
            prefix, earlier, _ = native_trace(strategy, plan, bars[:n],
                tuple(b for b in reference if b.day <= bars[n-1].day), scenario, warmup=False)
            same = prefix_equal(values, fills, prefix, earlier, n)
            metrics["prefix_audit"] = "consistent" if same else "mismatch"
        except (ValueError, TypeError, IndexError, ArithmeticError, RuntimeError):
            metrics["prefix_audit"] = "error"
    return metrics, control


def studio_case(strategy, plan, prices, bars, scenario, *, audit=False, execute=None):
    result = studio.handle(dict(action="run", code=strategy["code"], entry=strategy["entry"],
                                modules=strategy["modules"], params=strategy["params"],
                                cash=plan["capital"], stake=plan["stake"], fee=SCENARIOS[scenario].fee_bp / 100,
                                source="csv", prices=prices, start=bars[0].day, end=bars[-1].day, years=0), execute=execute)
    equity, fills = result["equity"], result["fills"]
    turnover = sum(abs(f[1] * f[2]) for f in fills) / max(1, statistics.mean(equity))
    baseline, control = price_hold(bars, plan["capital"], scenario)
    result_metrics = curve_metrics(equity, plan["capital"], len(fills), turnover, result["rejected"], result["shortBars"])
    fee_rate = SCENARIOS[scenario].fee_bp / 10000
    if any(not math.isclose(f[3], abs(f[1] * f[2]) * fee_rate, abs_tol=1e-7, rel_tol=1e-7)
           for f in fills):
        raise EvaluationError("实际成交手续费与指定费率不一致，成本压力不可用。")
    labels = [b.day for b in bars]
    if labels != [row[0] for row in result["rows"]]:
        raise EvaluationError("Python 回放日期未对齐。")
    if plan.get("v2"):
        evaluation_v2.enrich(result_metrics, equity, baseline, labels, plan["capital"])
    if audit:
        result_metrics["diagnostics"] = diagnostics.diagnose(equity, baseline, lambda: diagnostics.studio_book(
            equity, fills, [r[4] for r in result["rows"]], plan["capital"]))
        if "_capture" in plan:
            plan["_capture"](labels, equity, fills)
        # Re-run on the exact normalized prefix, not a re-adjusted history.
        # End-of-series behavior on the final prefix bar is not compared.
        n = len(equity) * 2 // 3
        try:
            prefix = (execute or studio.sandbox)(dict(action="run", code=strategy["code"], entry=strategy["entry"],
                                         modules=strategy["modules"], params=strategy["params"],
                                         cash=plan["capital"], stake=plan["stake"], fee=SCENARIOS[scenario].fee_bp / 10000,
                                         symbol=result["symbol"], rows=result["rows"][:n]))
            values, prefix_fills = prefix.get("equity"), prefix.get("fills")
            same = (isinstance(values, list) and isinstance(prefix_fills, list)
                    and prefix_equal(equity, fills, values, prefix_fills, n))
            result_metrics["prefix_audit"] = "consistent" if same else "mismatch"
        except studio.WorkerUnavailable:
            raise
        except (ValueError, TypeError, IndexError, ArithmeticError, RuntimeError):
            result_metrics["prefix_audit"] = "error"
    return result_metrics, control


@dataclass(frozen=True)
class Adapter:
    isolated: bool
    diagnostics: tuple
    accounting: str
    basis: str

    @property
    def scenarios(self):
        return SCORED + self.diagnostics

    def run(self, strategy, plan, tape, reference, prices, scenario, *, audit, execute):
        if scenario not in self.scenarios:
            raise EvaluationError("此执行器不支持该情景。")
        if self.isolated:
            return studio_case(strategy, plan, prices, tape, scenario, audit=audit, execute=execute)
        return native_case(strategy, plan, tape, reference, scenario, audit=audit)


ADAPTERS = {
    "native": Adapter(False, ("lag",), "含现金股息，按分记账，受规则仓位和资金约束。", "实际股数含股息"),
    "studio": Adapter(True, (), "仅价格收益，区间内拆股折算，按实际委托成交，可能拒单。", "折算股数仅价格"),
}


def adapter(strategy):
    return ADAPTERS[strategy["engine"]]


def clip(x):
    return round(max(0, min(100, x)), 2)


def median(rows, key):
    values = [x[key] for x in rows if x.get(key) is not None]
    return statistics.median(values) if values else None


def summarize(rows, strategy, expected=None, *, required=None):
    """Absolute benchmark-relative rubric; never rank an incomplete or no-fill batch."""
    expected = len(rows) if expected is None else expected
    # Only required scenarios determine eligibility. Keep diagnostic errors visible.
    scored = [r for r in rows if r["scenario"] in SCORED]
    invalid_baselines = sum(
        "baseline" in r and not baseline_valid(r["baseline"]) for r in scored
    )
    valid = [r for r in rows if r["status"] == "ok" and baseline_valid(r["baseline"])]
    base = [r for r in valid if r["scenario"] == "base"]
    full = [r for r in base if r["window"] == "full"]
    holdout = [r for r in base if r["window"] == "holdout"]
    # Full windows overlap the research, holdout, and rolling windows: do not
    # count them twice for robustness. Rolling results are diagnostic, not independent samples.
    robustness = [r for r in base if r["window"] in ("research", "holdout")]
    rolling = [r for r in base if r["window"].startswith("roll")]
    # Reliability uses the same disjoint sample as robustness. The full
    # period, rolling periods and cost replays repeat those observations.
    sample = dict(
        completed=len(robustness),
        no_fill=sum(not r["metrics"]["fills"] for r in robustness),
        rejected=sum(r["metrics"]["rejected"] for r in robustness),
    )

    def win_rate(data):
        return sum(r["excess"] > 1e-9 for r in data) / len(data) if data else None

    by_key = {(r["symbol"], r["window"], r["scenario"]): r for r in valid}
    cost_delta, delay_delta = [], []
    for r in base:
        if r["window"] != "full":
            continue
        for scenario, output in (("cost", cost_delta), ("lag", delay_delta)):
            peer = by_key.get((r["symbol"], r["window"], scenario))
            if peer:
                output.append(peer["excess"] - r["excess"])
    no_fills = sum(r["metrics"]["fills"] == 0 for r in base)
    errors = len(rows) - len(valid)
    diagnostic_errors = sum(r["scenario"] not in SCORED for r in rows) - sum(
        r["scenario"] not in SCORED for r in valid)
    not_run = expected - len(rows)
    scoring_rows = [r for r in valid if r["scenario"] in SCORED]
    rejected = sum(r["metrics"]["rejected"] for r in scoring_rows)
    insolvent = any(r["metrics"]["insolvent"] for r in scoring_rows)
    prefix_checks = [r["metrics"].get("prefix_audit") for r in full]
    prefix_failures = sum(status != "consistent" for status in prefix_checks)
    missing = not_run if required is None else required - len(scored)
    eligible = (expected > 0 and errors == diagnostic_errors and not missing and full and holdout and robustness and
                len(cost_delta) == len(full) and
                not insolvent and not prefix_failures and any(r["metrics"]["fills"] for r in full) and
                any(r["metrics"]["fills"] for r in holdout))
    out = dict(engine=strategy["engine"], id=strategy["id"], title=strategy["title"],
               basis=adapter(strategy).basis,
               diagnostic_errors=diagnostic_errors, expected=expected, completed=len(valid), errors=errors, not_run=not_run,
               base_completed=len(base), no_fill=no_fills, rejected=rejected,
               reliability_sample=sample, invalid_baselines=invalid_baselines,
               insolvent=insolvent, prefix_checks=len(prefix_checks), prefix_failures=prefix_failures,
               eligible=bool(eligible), score=None, dimensions=None,
               median_excess=median(full, "excess"), worst_excess=min((r["excess"] for r in full), default=None),
               median_return=median(full, "ret"), median_dd=median(full, "dd"), worst_dd=min((r["dd"] for r in full), default=None),
               median_sharpe=median(full, "sharpe"), median_downside=median(full, "downside"),
               median_turnover=median(full, "turnover"), win_rate=win_rate(robustness),
               holdout_excess=median(holdout, "excess"), holdout_win_rate=win_rate(holdout),
               rolling_excess=median(rolling, "excess"), rolling_win_rate=win_rate(rolling),
               cost_delta=statistics.median(cost_delta) if cost_delta else None,
               delay_delta=statistics.median(delay_delta) if delay_delta else None)
    if eligible:
        dd_gain = median(full, "dd_gain")
        # Lag is diagnostic only. Cost compares excess over the stressed benchmark.
        scores = {
            "return": clip(50 + 100 * out["median_excess"]),
            "risk": clip(50 + 100 * dd_gain + 10 * (out["median_sharpe"] or 0)),
            "robustness": clip(65 * out["win_rate"] + 0.35 * clip(50 + 100 * min(r["excess"] for r in robustness))),
            "holdout": clip(0.5 * clip(50 + 100 * out["holdout_excess"]) + 50 * out["holdout_win_rate"]),
            "stress": clip(100 + 200 * min(0, out["cost_delta"])),
            "reliability": clip(
                100 * (1 - sample["no_fill"] / sample["completed"]) - min(30, sample["rejected"])
            ),
        }
        out["dimensions"] = scores
        out["score"] = round(sum(scores[k] * weight / 100 for k, weight in WEIGHTS.items()), 2)
    return out


def baseline_valid(baseline):
    return baseline["fills"] > 0 and not baseline.get("insolvent", False)


def check_window(tape, start, end):
    """Guard against large silent gaps without guessing which days were holidays."""
    if len(tape) < MIN_SESSIONS:
        raise CoverageError(f"{start} 至 {end} 仅有 {len(tape)} 根日线，少于 {MIN_SESSIONS} 根。")
    dates = [date.fromisoformat(b.day) for b in tape]
    left = (dates[0] - date.fromisoformat(start)).days
    right = (date.fromisoformat(end) - dates[-1]).days
    if max(left, right) > MAX_GAP_DAYS:
        raise CoverageError(
            f"申请区间 {start} 至 {end}，实际仅覆盖 {dates[0]} 至 {dates[-1]}，边界相差超过 {MAX_GAP_DAYS} 天。"
        )
    # Count calendar days strictly *between* observed closes. A long halt
    # may be legitimate, but is still too little evidence for this comparison.
    for a, b in pairwise(dates):
        absent = (b - a).days - 1
        if absent > MAX_GAP_DAYS:
            raise CoverageError(
                f"{a} 与 {b} 之间连续 {absent} 个自然日没有日线，样本不足。请核对休市、停牌或行情覆盖。"
            )


def check_reference(labels, reference_days):
    missing = next((day for day in labels if day not in reference_days), None)
    if missing:
        raise CoverageError(f"大盘基准缺少个股交易日 {missing} 的行情，无法对齐。")


def requires_reference(plan):
    return any(
        s["engine"] == "native"
        and any(k == "market" for k, _ in strategy_params.leaves({s["id"]: s["params"]}))
        for s in plan["strategies"]
    )


def compute(plan, cancel, progress, *, execute=None, frozen=None, capture=None):
    rows, provenance = [], {}
    total = sum(len(plan["symbols"]) * len(plan["periods"]) * len(adapter(s).scenarios)
                for s in plan["strategies"])
    needs_reference = requires_reference(plan)
    for symbol in plan["symbols"]:
        if cancel.is_set():
            break
        try:
            bars, ref, prices, provenance[symbol] = (
                frozen[symbol] if frozen is not None else load_data(plan, symbol, needs_reference)
            )
            data_error = None
        except (ValueError, OSError, ArithmeticError) as exc:
            data_error = str(exc)[:300] or "行情读取失败。"
        except Exception:
            data_error = "行情读取失败，请检查数据源。"
        for window, title, start, end in plan["periods"]:
            if cancel.is_set():
                break
            tape = tuple(b for b in bars if start <= b.day <= end) if not data_error else ()
            window_error = data_error
            if not window_error:
                try:
                    check_window(tape, start, end)
                except CoverageError as exc:
                    window_error = str(exc)
            for strategy in plan["strategies"]:
                scenarios = adapter(strategy).scenarios
                for scenario in scenarios:
                    if cancel.is_set():
                        break
                    row = dict(symbol=symbol, window=window, window_title=title, start=start, end=end,
                               engine=strategy["engine"], id=strategy["id"], scenario=scenario)
                    try:
                        if window_error:
                            raise EvaluationError(window_error)
                        row.update(actual_start=tape[0].day, actual_end=tape[-1].day, sessions=len(tape))
                        run_plan = plan
                        if capture is not None:
                            run_plan = dict(plan, _capture=lambda *args: capture(symbol, strategy, *args))
                        m, b = adapter(strategy).run(
                            strategy, run_plan, tape, ref, prices, scenario, execute=execute,
                            audit=window == "full" and scenario == "base")
                        if not baseline_valid(b):
                            row["baseline"] = b
                            raise EvaluationError("买入持有基准未成交或权益非正，请检查初始资金、价格和交易成本。")
                        row.update(status="ok", metrics=m, baseline=b,
                                   excess=m["ret"]-b["ret"], dd_gain=m["dd"]-b["dd"],
                                   **{k: m[k] for k in ("ret", "dd", "sharpe", "turnover", "downside")})
                    except studio.WorkerUnavailable:
                        raise
                    except (ValueError, ArithmeticError, RuntimeError, OSError) as exc:
                        row.update(status="error", error=str(exc)[:300] or "回测失败。")
                    except Exception:
                        row.update(status="error", error="回测执行失败。")
                    rows.append(row)
                    progress(len(rows), total, symbol, strategy["title"], title, scenario)
    diagnostics.add_decay(rows)
    summaries = [summarize([r for r in rows if r["id"] == s["id"] and r["engine"] == s["engine"]], s,
                           expected=len(plan["symbols"])*len(plan["periods"])*len(adapter(s).scenarios),
                           required=len(plan["symbols"])*len(plan["periods"])*len(SCORED))
                 for s in plan["strategies"]]
    if cancel.is_set():
        for s in summaries:
            s.update(eligible=False, score=None, dimensions=None)
    summaries.sort(key=evaluation_v2.rank_key)
    return dict(schema=VERSION, plan={**plan, "strategies": [{k: v for k, v in s.items() if k not in ("code", "modules")}
                                                          for s in plan["strategies"]]},
                provenance=provenance, rows=rows, summaries=summaries, weights=WEIGHTS,
                cancelled=cancel.is_set(), expected=total, completed=len(rows),
                methodology={"diagnostics": diagnostics.DEFINITIONS, "version": METHOD_VERSION, "capital_reset": True,
                             "coverage": {"min_sessions": MIN_SESSIONS,
                                          "max_endpoint_gap_days": MAX_GAP_DAYS,
                                          "max_interior_unobserved_days": MAX_GAP_DAYS,
                                          "benchmark_fill_required": "each scenario"},
                             "min_sessions": MIN_SESSIONS, "max_endpoint_gap_days": MAX_GAP_DAYS,
                             "fee_bp": {"base": 5, "cost": 25, "lag": 5},
                             "delay_sessions": {"base": 0, "cost": 0, "lag": 1},
                             "benchmark": BENCHMARK, "scored_scenarios": list(SCORED),
                             "accounting": {k: v.accounting for k, v in ADAPTERS.items()},
                             "engine_comparison": "common rubric only; different accounting bases are not directly comparable",
                             "score_anchors": {"return": "clip(50 + 100 * median_full_excess)",
                                               "risk": "clip(50 + 100 * median_dd_gain + 10 * median_sharpe)",
                                               "robustness": "clip(65 * win_rate + .35 * clip(50 + 100 * worst_excess)); research and holdout only",
                                               "holdout": "clip(.5 * clip(50 + 100 * median_holdout_excess) + 50 * holdout_win_rate)",
                                               "stress": "clip(100 + 200 * min(0, median_cost_delta))",
                                               "reliability": "clip(100 * (1 - no_fill_rate) - min(30, rejected)), research and holdout base only"},
                             "limits": ["No evidence of future profitability", "Prefix consistency is diagnostic, not proof of absence of lookahead",
                                        "Rolling windows overlap and are diagnostic", "Native and Studio differ in accounting and sizing",
                                        "Holdout is chronological, not guaranteed unseen"]})


class Jobs:
    """One local research job at a time; no arbitrary Python from this API."""
    def __init__(self):
        self.lock = Lock()
        self.state = {"status": "idle"}
        self.cancel = Event()

    def action(self, req):
        action = req.get("action")
        if action == "catalog":
            return catalog()[0]
        if action == "history":
            paths = [p for p in REPORTS.glob("*.json") if re.fullmatch(r"[0-9a-f]{24}", p.stem)
                     and p.is_file() and not p.is_symlink()]
            entries = []
            for path in sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
                try:
                    report = json.loads(path.read_text(encoding="utf8"))
                    p = report["plan"]
                    stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%m-%d %H:%M")
                    label = f"{stamp} | {p['start']}–{p['end']} | {len(p['symbols'])} 股 / {len(p['strategies'])} 策略"
                    entries.append({"id": path.stem, "label": label})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
            return {"reports": entries}
        if action == "load":
            job_id = req.get("id")
            if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{24}", job_id):
                raise EvaluationError("报告编号无效。")
            path = REPORTS / (job_id + ".json")
            if not path.is_file() or path.is_symlink():
                raise EvaluationError("未找到评判报告。")
            return {"report": json.loads(path.read_text(encoding="utf8"))}
        with self.lock:
            if action == "status":
                return dict(self.state)
            if action == "cancel":
                if self.state["status"] == "running":
                    self.cancel.set()
                return {"status": self.state["status"]}
            if action != "start":
                raise EvaluationError("未知评判操作。")
            if self.state["status"] == "running":
                raise EvaluationError("已有评判任务正在运行。")
            plan = validate(req)
            self.cancel = Event()
            self.state = {"status": "running", "id": secrets.token_hex(12), "done": 0, "total": None}
            Thread(target=self._work, args=(plan, self.state["id"], self.cancel), daemon=True).start()
            return dict(self.state)

    def _work(self, plan, job_id, cancel):
        def progress(done, total, symbol, name, window, scenario):
            with self.lock:
                self.state.update(done=done, total=total, current=[symbol, name, window, scenario])
        try:
            report = compute(plan, cancel, progress)
            REPORTS.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = REPORTS / (job_id + ".json")
            temp = REPORTS / (job_id + ".tmp")
            temp.write_text(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf8")
            temp.replace(path)
            with self.lock:
                self.state.update(status="cancelled" if report["cancelled"] else "complete", report=report,
                                  done=report["completed"], total=report["expected"])
        except Exception:
            with self.lock:
                self.state.update(status="failed", error="评判任务未完成，请检查行情、环境或本地报告目录。")


JOBS = Jobs()
