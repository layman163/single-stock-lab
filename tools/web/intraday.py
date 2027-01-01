"""Intraday adapter for Stock Lab's signals, whole-share cash ledger and reports.

Technical windows count bars. Scheduled rules can use bar intervals or month ends.
Cash settlement, interest and dividends retain their original session boundaries.
"""

from bisect import bisect_left, bisect_right
from collections import Counter
from copy import copy
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
import csv
import math

from stocklab import __version__
from stocklab.artifacts import digest, save
from stocklab.indicators import library_versions
from stocklab.ledger import Ledger, afford, combine, quote as cost
from stocklab.market import Bar, read_market
from stocklab.research import SCENARIOS, summarize
import combinations
import execution_clock
from market_timing import SIP_LAG
import extra_signals
import signal_chart
import strategy_params
import technical
import minute_store
import bar_rules
import period_benchmark

PERIOD_NAMES = {
    **extra_signals.NAMES,
    "ma200": "均线",
    "cross": "双均线",
    "macd": "MACD",
    "channel": "通道突破",
    "rsi": "RSI",
    "band": "布林带",
    "pullback": "趋势回调",
}
ZONES = {"USD": "America/New_York", "HKD": "Asia/Hong_Kong", "CNY": "Asia/Shanghai"}


def make_bars(rows, daily, factors):
    """Apply the stock's action to the first candle of its ex-date exactly once."""
    lookup = {b.day: b for b in daily}
    result = []
    tr = 100.0
    for i, row in enumerate(rows):
        stamp, op, high, low, close, volume = row[:6]
        d = stamp[:10]
        source = lookup[d]
        first = not i or rows[i - 1][0][:10] != d
        final = i + 1 == len(rows) or rows[i + 1][0][:10] != d
        split = source.split if first else 1
        div = source.dividend if first else 0
        factor = factors.get(d, Decimal(1))
        o, h, lo, c = [float(round(v / factor, 8)) for v in (op, high, low, close)]
        if i:
            tr *= split * (c + div) / result[-1].close
        if not math.isfinite(tr) or tr <= 0:
            raise ValueError("分时行情含息价格无效。")
        result.append(
            Bar(
                d,
                o,
                h,
                lo,
                c,
                volume,
                split,
                div,
                source.pay if div else "",
                final and source.month_end,
                tr,
                source.lag,
            )
        )
    return result


def replay(
    bars, states, name, capital, cfg, *, steps=12, allocation=100, labels=None, schedule=None, slip_bp=0
):
    """One decision after each bar close and at most one fill at each eligible open."""
    ledger = Ledger(capital, bars[0].day, name, cfg.fee_bp, cfg.cash_rate)
    if schedule is not None:
        chosen, tranches = schedule.instructions(states)
    session = 0
    for i in range(1, len(bars)):
        b, prior = bars[i], bars[i - 1]
        if b.day != prior.day:
            session += 1
            if cfg.dividend_cut and b.dividend:
                b = b._replace(dividend=round(b.dividend * (100 - cfg.dividend_cut) / 100, 8))
            ledger.advance(session, b)
        signal_idx = chosen[i] if schedule is not None else i - 1 - cfg.extra_delay
        state = states[signal_idx] if signal_idx >= 0 else 0
        sizing_equity = None
        if schedule is not None and state:
            prior = bars[schedule.visible[i]]
            if isinstance(state, float):
                sizing_equity = execution_clock.known_equity(ledger.path[-1], prior.close)
        if state and (name == "stage" or (name == "hold" and allocation < 100)):
            # Budget is in cents. A missed small installment is available next time.
            qty = 0
            if name == "stage" and ledger.steps < steps:
                ledger.steps = min(steps, ledger.steps + (tranches[i] if schedule else 1))
                budget = capital * ledger.steps // steps + sum(f.net for f in ledger.fills)
            elif name == "hold" and not ledger.shares:
                budget = capital * allocation // 100
            else:
                budget = 0
            if budget > 0:
                prior_cap = (
                    afford(min(budget, ledger.path[-1].cash), prior.close, cfg.fee_bp) * b.split
                )
                qty = min(prior_cap, afford(min(budget, ledger.cash), b.op, cfg.fee_bp))
        else:
            qty = ledger.size(state, prior, b, sizing_equity=sizing_equity)
        if qty:
            # Preserve the clock time of both cycle boundaries. Settlement
            # and overnight accrual still use the unmodified session date.
            fill_bar = b._replace(day=labels[i]) if labels is not None else b
            # Opt-in stress only. Keep the decision and cap the actual buy by available cash.
            if slip_bp:
                price = min(b.high, b.op * (1 + slip_bp/10000)) if qty > 0 else max(b.low, b.op * (1 - slip_bp/10000))
                fill_bar = fill_bar._replace(op=price)
                if qty > 0:
                    available = ledger.cash
                    if name == "stage" or (name == "hold" and allocation < 100):
                        available = min(available, budget)
                    qty = min(qty, afford(available, price, cfg.fee_bp))
                    if not qty:
                        ledger.mark(b)
                        continue
            ledger.trade(session, fill_bar, qty, fill_bar.op, cost(abs(qty), fill_bar.op, cfg.fee_bp)[1])
            ledger.fills[-1] = ledger.fills[-1]._replace(signal=signal_idx, day=i)
        ledger.mark(b)
    ledger.verify()
    return ledger


def metrics(book, capital, labels):
    # The Sharpe calculation needs daily samples. Drawdown and exposure use every close.
    points = book.path
    closes = [points[0]] + [
        mark
        for i, mark in enumerate(points[1:], 1)
        if i + 1 == len(points) or points[i + 1].day != mark.day
    ]
    # summarize also reads Ledger.cycles, including both legs of core.
    view = copy(book)
    view.path = closes
    result = summarize(view, capital)
    peak, peak_at = points[0].equity, labels[0]
    dd, start, end = 0.0, None, None
    for mark, stamp in zip(points, labels, strict=True):
        if mark.equity >= peak:
            peak, peak_at = mark.equity, stamp
        elif (drop := mark.equity / peak - 1) < dd:
            dd, start, end = drop, peak_at, stamp
    result.update(
        dd=dd,
        dd_start=start,
        dd_end=end,
        min_base=min(p.equity for p in points) / 100,
        exposure=math.fsum(p.exposure / p.equity if p.equity else 0 for p in points) / len(points),
    )
    return result


def _daily_context(path, first_day, end):
    # An IPO session may have hundreds of candles but only one daily row.
    _, daily = read_market(path, allow_single=first_day == end)
    if daily[-1].day != end:
        raise ValueError("日线与分时日期不同。")
    return daily


def _blend(name, p, streams, labels, decisions, trace=None):
    state = combinations.seed(p, [0] * len(streams))
    signals, first_ready = [], None
    for i, label in enumerate(labels):
        values = [series[i] for series, _ in streams]
        ready = [threshold is not None and i >= threshold for _, threshold in streams]
        signals.append(combinations.step(p, state, values, ready))
        if trace is not None:
            signal_chart.record(trace, i, state, signals[-1])
        if signals[-1] and decisions is not None:
            decisions.append((name, label, state["target"], tuple(state["levels"])))
        if first_ready is None and all(state["ready"]):
            first_ready = label
    return signals, dict(
        first_ready=first_ready,
        waiting=[m["rule"] for m, ok in zip(p["members"], state["ready"], strict=True) if not ok],
        levels=state["levels"],
        target=state["target"],
    )


def compare(
    bars,
    offset,
    daily,
    reference,
    names,
    capital,
    cfg,
    labels,
    cadence=None,
    technical_start=0,
    *,
    params=None,
    slots=1,
    history_for=None,
    daily_mode=False,
    diagnostics=None,
    decisions=None,
    chart=None,
    indicators="builtin",
    schedule=None,
    slip_bp=0,
):
    """Run independent books. A core position always owns its own two legs."""
    tape = bars[offset:]
    books, results = {}, {}
    if params is None:
        # Compatibility with callers supplying one shared schedule.
        params = strategy_params.resolve({}, names)

    def stream_key(name, p, nested):
        return name, tuple(sorted(p.items())), nested and name == "trendvol"

    uses = Counter(stream_key(k, p, k != slot) for slot, k, p in strategy_params.components(params))
    cache = {}
    rows = []

    def stream(slot, name, p):
        nested = slot != name
        key = stream_key(name, p, nested)
        uses[key] -= 1
        if key in cache:
            return cache[key] if uses[key] else cache.pop(key)
        clock = (
            cadence
            if cadence and name in strategy_params.PERIODIC
            else bar_rules.cadence(name, p, slots)
        )
        ready = None
        if name in strategy_params.PERIODIC and not clock:
            ref = reference if name == "market" else daily
            sig = bar_rules.calendar_signals(ref, name, p, combo=nested)
            by_day = {r.day: state for r, state in zip(ref, sig, strict=True)}
            states = [by_day.get(b.day, 0) if daily_mode or b.month_end else 0 for b in tape]
        else:
            history = history_for(slot) if history_for else bars[technical_start:]
            start = len(history) - len(tape)
            if clock:
                states = clock.signals(name, [b.tr for b in history], start, labels, reference)
            else:
                states = technical.signals(history, name, p, indicators=indicators)[start:]
                ready = technical.needed(name, p) - 1 - start
        if chart is not None and name in strategy_params.DIRECTIONAL:
            # The stream cache deduplicates identical settings across combinations.
            # Prefer the standalone label when it shares a member's parameters.
            source = name if params.get(name) == p else slot
            rows.append(signal_chart.row(source, name, p, states, ready))
        if uses[key]:
            cache[key] = states, ready
        return states, ready

    for name in names:
        p = params[name]
        rule = "month" if name == "core" else name
        if name in strategy_params.COMBOS:
            streams = [stream(*args) for args in strategy_params.components({name: p})]
            trace = [] if chart is not None else None
            states, status = _blend(name, p, streams, labels, decisions, trace)
            if diagnostics is not None:
                diagnostics[name] = status
        else:
            states, _ = stream(name, name, p)

        def simulate(clock):
            if name == "core":
                passive = capital * p["core_weight"]
                return combine(
                    replay(
                        tape, [1] * len(tape), "hold", passive, cfg, labels=labels, schedule=clock, slip_bp=slip_bp
                    ),
                    replay(
                        tape,
                        states,
                        rule,
                        capital * 100 - passive,
                        cfg,
                        labels=labels,
                        schedule=clock, slip_bp=slip_bp,
                    ),
                )
            return replay(
                tape,
                states,
                rule,
                capital * 100,
                cfg,
                steps=p.get("steps", 12),
                allocation=p.get("allocation", 100),
                labels=labels,
                schedule=clock, slip_bp=slip_bp,
            )

        book = simulate(schedule)
        results[name] = summarize(book, capital) if daily_mode else metrics(book, capital, labels)
        if schedule is not None:
            control = metrics(simulate(None), capital, labels)
            results[name].update(
                next_open_ret=control["ret"],
                next_open_orders=control["orders"],
                delay_effect=results[name]["ret"] - control["ret"],
            )
        if chart is not None and name in strategy_params.COMBOS:
            chart.setdefault("combinations", {})[name] = signal_chart.comparison(trace, book.path)
        book.fills = [f._replace(signal=labels[f.signal], day=labels[f.day]) for f in book.fills]
        book.path = [m._replace(day=stamp) for m, stamp in zip(book.path, labels, strict=True)]
        books[name] = book
    if chart is not None:
        chart.update(signal_chart.snapshot(bars[technical_start:], labels, rows, indicators))
    return books, results


def timing(params, default_interval):
    clocks = {p.get("interval") for _, p in strategy_params.leaves(params) if "mode" in p}
    if len(clocks) > 1:
        return {"strategy_mode": "mixed", "rebalance_bars": None}
    interval = next(iter(clocks), default_interval)
    return {"strategy_mode": "bars" if interval else "calendar", "rebalance_bars": interval}


def title(key, p, minute=True):
    if key == "ma200":
        return str(p["period"]) + (" 周期均线" if minute else " 日均线")
    return PERIOD_NAMES[key]


def run(body, q, sessions, folder, output, *, chart=None):
    timeframe = body["timeframe"]
    indicators = body.get("indicators", "builtin")
    minutes = minute_store.PERIODS[timeframe]
    start, end = body["start"], body["end"]
    capital = body.get("capital", 10000)
    scenario = body.get("scenario", "base")
    simulate_sip = scenario == "sip"
    if simulate_sip and (q["currency"] != "USD" or q["provider"] != "Alpaca SIP"):
        raise minute_store.PeriodError("SIP 延迟情景仅适用于 Alpaca SIP 美股分时行情。")
    cfg = SCENARIOS["base" if simulate_sip else scenario]
    names = strategy_params.select_rules(body.get("rules", strategy_params.DEFAULT_RULES))
    daily_path = Path(folder) / "prices.csv"
    bench_path = Path(folder) / "benchmark.csv"
    daily = _daily_context(daily_path, sessions[0], end)
    params = strategy_params.resolve(body, names)
    timing_info = timing(params, bar_rules.plan(body))
    per_day = bar_rules.bars_per_day(q["currency"], minutes)
    members = list(strategy_params.components(params))
    clocks = {slot: bar_rules.cadence(k, p, per_day) for slot, k, p in members}
    markets = [slot for slot, k, _ in members if k == "market"]
    # All benchmark members share a feed, but may check at different intervals.
    benchmark_clocks = [clocks[slot] for slot in markets if clocks[slot]]
    ref = ()
    benchmark = None
    if markets and not benchmark_clocks:
        benchmark, ref = read_market(bench_path)
    lo = bisect_left(sessions, start)
    hi = bisect_right(sessions, end)
    # Include previous sessions for indicator warm-up; the account starts in cash.
    if (hi - lo) * per_day > 120000:
        raise minute_store.PeriodError("该区间超过 12 万根 K 线，请缩短区间或选择更长的 K 线周期。")
    earliest = bisect_left(sessions, daily[0].day)

    def history_start(n):
        return max(earliest, lo - math.ceil(max(n, 260) / per_day) - 2)

    def required(slot, name, p):
        if clocks[slot]:
            return clocks[slot].needed(name) + 1
        if name in strategy_params.PERIODIC:
            return 0
        return max(technical.needed(name, p), p.get("exit", 0) + 1)

    starts = {slot: history_start(required(slot, k, p)) for slot, k, p in members}
    warm = min(starts.values())
    wanted = sessions[warm:hi]
    rows, provider, note, fetched, cached = minute_store.load(
        q["symbol"], q["currency"], wanted, timeframe, q["provider"]
    )
    if simulate_sip and provider != "Alpaca SIP":
        raise minute_store.PeriodError("SIP 延迟情景需要来源一致的 Alpaca SIP 分时数据。")
    if not rows or rows[-1][0][:10] < start:
        raise minute_store.PeriodError("所选日期没有可用的分时行情。")
    factors = body.get("_factors", {})
    bars = make_bars(rows, daily, factors)
    timestamps = [r[0] for r in rows]
    offset = bisect_left(timestamps, start)
    # Rebuild only when another rule has requested more prehistory. Keep a
    # single cached slice for the usual 260-bar warm-up to avoid rebuilding
    # it for every indicator on large 1-minute runs.
    normal_start = bisect_left(timestamps, sessions[history_start(260)])
    normal_bars = None

    def history_for(name):
        nonlocal normal_bars
        skip = bisect_left(timestamps, sessions[starts[name]])
        if not skip:
            return bars
        if skip != normal_start:
            return make_bars(rows[skip:], daily, factors)
        if normal_bars is None:
            normal_bars = make_bars(rows[skip:], daily, factors)
        return normal_bars

    tape = bars[offset:]
    labels = timestamps[offset:]
    if len(tape) < 2:
        raise minute_store.PeriodError("至少需要两根已收盘的 K 线才能进行回测。")
    actual_start, actual_end = tape[0].day, tape[-1].day
    schedule = execution_clock.SIPSchedule(labels, minutes) if simulate_sip else None
    actual_sessions = list(dict.fromkeys(b.day for b in tape))
    notes = q["notes"]
    if q["currency"] == "USD":
        # Alpaca can append a cache/authentication warning to the daily notice.
        # Remove only the redundant description, never the rest of that message.
        daily_notice = "SIP 覆盖全美交易所，使用延迟的已收盘日线"
        notes[:] = [
            part
            for message in notes
            for part in message.split("。")
            if part and part != daily_notice
        ]
    if actual_start != start:
        notes.append(f"分时行情仅覆盖部分区间，实际从 {actual_start} 开始")
    if note and note not in notes:
        notes.append(note.rstrip("。"))
    if schedule is not None:
        if not any(i >= 0 for i in schedule.visible):
            notes.append("所选范围内没有信号可在 SIP 延迟后成交，请扩大回测区间")
        notes.append(
            "SIP 延迟按收盘后 15 分 5 秒模拟，延迟影响为本次收益率减去相同信号下一根开盘成交的收益率"
        )
    if benchmark_clocks:
        ref, benchmark, bench_source, bench_note = period_benchmark.load(
            q["symbol"],
            q["currency"],
            timeframe,
            sessions[min(starts[slot] for slot in markets) : hi],
        )
        q.update(benchmark_name=benchmark, benchmark_provider=bench_source)
        if bench_note:
            for detail in bench_note.split("。"):
                if detail and detail not in notes:
                    notes.append(detail)
        reference_index = {t: i for i, (t, _) in enumerate(ref)}
        all_checks = set()
        short = False
        for clock in benchmark_clocks:
            checks = labels[: max(0, len(labels) - 1 - cfg.extra_delay) : clock.interval]
            all_checks.update(checks)
            if not any(reference_index.get(t, -1) >= clock.needed("market") for t in checks):
                short = True
        if all_checks and not all_checks.intersection(reference_index):
            raise minute_store.PeriodError(
                f"{benchmark} 的同期交易时段没有重合，请调整区间或取消基准趋势。"
            )
        missing = len(all_checks.difference(reference_index))
        if missing:
            notes.append(f"基准缺少 {missing} 个调仓时点，已跳过相应信号")
        if short:
            notes.append("基准趋势没有足够的同周期历史计算均线")
    waiting = []
    for k, p in params.items():
        if k in strategy_params.COMBOS:
            continue
        if k in PERIOD_NAMES and len(bars) <= technical.needed(k, p) + cfg.extra_delay:
            waiting.append(title(k, p))
        elif clocks[k] and k in bar_rules.NAMES and k != "market":
            if clocks[k].earliest_fill(k, offset, cfg.extra_delay) >= len(tape):
                waiting.append(bar_rules.NAMES[k])
        elif not clocks[k] and k in ("vol", "trendvol") and len(daily) <= p["vol_window"]:
            notes.append(f"{bar_rules.NAMES[k]}需 {p['vol_window']} 个交易日收益，历史不足")
    if waiting:
        notes.append("、".join(waiting) + "在可成交时点没有足够的 K 线")
    if minutes == 60:
        notes.append("小时线从开盘起算，收盘前不足一小时的区间单独成线")
    q.update(
        daily_provider=q["provider"],
        provider=provider,
        cached=cached,
        close=tape[-1].close,
        fetched=fetched,
        timezone=ZONES[q["currency"]],
        timeframe=timeframe,
    )
    diagnostics, decisions = {}, []
    books, results = compare(
        bars,
        offset,
        daily,
        ref,
        names,
        capital,
        cfg,
        labels,
        params=params,
        slots=per_day,
        history_for=history_for,
        technical_start=normal_start,
        diagnostics=diagnostics,
        decisions=decisions,
        chart=chart,
        indicators=indicators,
        schedule=schedule,
    )
    if chart is not None and provider in ("Alpaca SIP", "Alpaca IEX"):
        chart["activity"] = [r[6] if len(r) > 6 else [None, None] for r in rows[offset:]]
    # Include exact OHLCV and action-adjusted input for audit and timestamp matching.
    save(output, {}, books, [], None)
    if schedule is not None:
        schedule.write(output, labels)
    combinations.write_decisions(output, params, decisions)
    with (output / "bars.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "bar_start",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "split",
                "dividend",
                "pay_date",
                "warmup",
            ]
        )
        for i, (raw, b) in enumerate(zip(rows, bars, strict=True)):
            writer.writerow(
                [
                    raw[0],
                    b.op,
                    b.high,
                    b.low,
                    b.close,
                    b.volume,
                    b.split,
                    b.dividend,
                    b.pay,
                    int(i < offset),
                ]
            )
    hashes = {"bars": digest(output / "bars.csv"), "prices": digest(daily_path)}
    if ref and benchmark_clocks:
        bench_path = output / "benchmark.csv"
        with bench_path.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["bar_start", "benchmark", "return_index"])
            writer.writerows((stamp, benchmark, level) for stamp, level in ref)
    if ref:
        hashes["benchmark"] = digest(bench_path)
    meta = dict(
        version=__version__,
        demo=False,
        symbol=q["symbol"],
        quote=q,
        currency=q["currency"],
        start=actual_start,
        end=actual_end,
        initial_base=capital,
        initial_usd=capital,
        fx=1,
        benchmark=benchmark,
        scenario=scenario,
        strategy_params=params,
        combination_status=diagnostics,
        **timing_info,
        cadence=dict(
            full_session_bars=per_day,
            annualization_bars=252 * per_day,
            first_decision="first_in_range_close",
        )
        if any(clocks.values())
        else None,
        timeframe=timeframe,
        minutes=minutes,
        timezone=ZONES[q["currency"]],
        session_count=len(actual_sessions),
        bar_count=len(labels),
        warmup_bars=offset,
        technical_warmup_bars=offset - normal_start,
        warmup_by_rule={
            slot: offset - bisect_left(timestamps, sessions[starts[slot]])
            for slot, _, p in members
            if p.get("mode") != "calendar"
        },
        first_bar=labels[0],
        last_bar=labels[-1],
        indicators=indicators,
        libraries=library_versions(None, indicators),
        inputs_sha256=hashes,
        execution="Timestamp = bar open. Decide at bar close, execute at next bar open plus extra_delay bars.",
        assumptions=asdict(cfg),
        results=results,
    )
    if schedule is not None:
        meta["assumptions"]["sip_lag_seconds"] = int(SIP_LAG.total_seconds())
        meta["execution"] = (
            "New York time. First observed open at or after bar close + SIP lag. "
            "Latest nonzero instruction per open, with due installments accumulated."
        )
    return meta
