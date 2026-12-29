"""Close-only strategy notifications. No broker account, orders or simulated fills.

The caller owns delivery, the activation dates and task persistence. The state is
per ticker and immutable task configuration. It survives polling and service
restarts. Resuming a paused task changes its notification boundary, not its
original start, simulated positions, or bar counters.
"""

from bisect import bisect_right
from copy import deepcopy
import math

import bar_rules
import combinations
import extra_signals
import strategy_params
import technical
from minute_store import PERIODS, PeriodError


_MIN_CHANGE = 0.001  # 0.1 percentage point, measured against drifted exposure.
_FIXED = {"w50", "w75", "w90"}


NAMES = dict(
    hold="买入持有",
    stage="分批投入",
    core="核心持仓",
    month="个股趋势",
    market="基准趋势",
    mom="周期动量",
    vol="目标波动率",
    trendvol="趋势控波",
    cross="双均线",
    macd="MACD",
    channel="通道突破",
    rsi="RSI",
    band="布林带",
    pullback="趋势回调",
    **extra_signals.NAMES,
)


def name_for(k, p):
    if k in strategy_params.COMBOS:
        return p["name"]
    if k in ("w50", "w75", "w90"):
        return f"固定仓位 {p['weight']}%"
    if k == "ma200":
        return f"{p['period']} 周期均线"
    return NAMES[k]


def _scheduled(clock, name, prices, labels, ref, indexes):
    """Run contiguous clock segments without discarding off-hours lookback bars."""
    values = {}
    i = 0
    while i < len(indexes):
        first = indexes[i]
        while i + 1 < len(indexes) and indexes[i + 1] - indexes[i] == clock.interval:
            i += 1
        stop = indexes[i] + 1
        signals = clock.signals(name, prices[:stop], first, labels[first:stop], ref)
        values.update((k, signals[k - first]) for k in range(first, stop, clock.interval))
        i += 1
    return values


def _signal_window(
    name, p, bars, labels, series, warm, eligible, count, slots, *, combo=False, prior_day=""
):
    """Return a warm direction, one signal per eligible close and readiness."""
    if name not in strategy_params.PERIODIC:
        values = technical.signals(bars, name, p)
        previous = next((values[i] for i in reversed(warm) if values[i]), 0)
        signals = [values[i] for i in eligible]
        return previous, signals, len(bars) >= technical.needed(name, p)

    ref = series.get("reference", ()) if name == "market" else ()
    clock = bar_rules.cadence(name, p, slots)
    if clock:
        # 'count' belongs to the task, not to the left edge of a rolling feed.
        # Align the warm direction backwards from the first actual check.
        n = clock.interval
        prior = warm[-n::-n][::-1] if not count and name in strategy_params.DIRECTIONAL else []
        checks = eligible[(-count) % n :: n]
        values = _scheduled(clock, name, [b.tr for b in bars], labels, ref, prior + checks)
        previous = next((values[i] for i in reversed(prior) if values[i]), 0)
        available = sum(t <= labels[-1] for t, _ in ref) if name == "market" else len(bars)
        return previous, [values.get(i, 0) for i in eligible], available > clock.needed(name)

    # Daily values only reach the final close of a confirmed month-end session.
    # In particular, today's daily close cannot leak into an earlier intraday bar.
    source = ref if name == "market" else series.get("daily", bars)
    history = [b for b in source if b.day <= bars[-1].day]
    values = bar_rules.calendar_signals(history, name, p, combo=combo)
    by_day = {b.day: v for b, v in zip(history, values, strict=True) if b.month_end}

    def value(i):
        return by_day.get(bars[i].day, 0) if bars[i].month_end else 0

    previous = next((value(i) for i in reversed(warm) if value(i)), 0)
    if combo and prior_day and not previous and name in strategy_params.DIRECTIONAL:
        # The intraday feed may span only a day or two. Recover a confirmed
        # month-end direction from before that window, never from today's close.
        previous = next((v for d, v in reversed(by_day.items()) if d < prior_day and v), 0)
    signals = [value(i) for i in eligible]
    months = p.get("samples", 0) if name != "mom" else p["steps"] + 1
    ready = len(by_day) >= months and len(history) > p.get("vol_window", 0)
    return previous, signals, ready


def _combination_window(p, saved, window, warm, eligible):
    """Advance the combination only at eligible closes, as each event is emitted.

    An ordinary strategy's final readiness is insufficient here. A catch-up poll
    may contain both sides of a lookback boundary. Scheduled members instead
    become ready when the shared engine sees their first actual decision.
    """
    previous, streams, first_ready = [], [], []
    for member in p["members"]:
        name, settings = member["rule"], member["params"]
        prior, signals, _ = window(name, settings, combo=True)
        minimum = None
        if name not in strategy_params.PERIODIC:
            minimum = technical.needed(name, settings) - 1
            # Neutral after a complete warm-up means flat. An early channel
            # exit before its entry history is available does not count.
            prior = (prior or -1) if warm and warm[-1] >= minimum else 0
        previous.append(prior)
        streams.append(signals)
        first_ready.append(minimum)

    if saved is None:
        mix = combinations.seed(p, previous)
        pos = {"weight": mix["target"], "mix": mix}
    else:
        pos = deepcopy(saved)

    def decisions():
        for j, i in enumerate(eligible):
            ready = [n is not None and i >= n for n in first_ready]
            yield combinations.step(p, pos["mix"], [s[j] for s in streams], ready)

    return pos, decisions()


def _combination_reason(p, mix):
    members = p["members"]
    labels = [name_for(m["rule"], m["params"]) for m in members]
    levels = mix["levels"]
    if p["method"] == "weighted":
        total = sum(m["weight"] for m in members)
        parts = [
            f"{label} {level * m['weight'] / total:.2%}"
            for label, level, m in zip(labels, levels, members, strict=True)
        ]
        return "加权目标仓位由以下部分组成，" + "、".join(parts)
    holding = [label for label, level in zip(labels, levels, strict=True) if level > 0]
    required = len(members) if p["method"] == "all" else p.get("threshold", 1)
    reason = f"持有票 {len(holding)}/{len(members)}，至少需要 {required} 票"
    return reason + ("。支持持有的策略为" + "、".join(holding) if holding else "")


def _drift(weight, factor):
    """Stock sleeve receives the bar's total return. Unallocated cash stays flat."""
    return weight * factor / (1 - weight + weight * factor)


def _target(name, p, pos, signal, initial):
    weight = pos["weight"]
    if name == "hold":
        return p["allocation"] / 100 if initial else weight
    if name == "core":
        # Passive and tactical sleeves never lend cash to one another.
        if initial:
            weight = p["core_weight"] / 100
        if signal > 0 and "passive" not in pos:
            pos["passive"] = weight
            return 1.0
        if signal < 0 and "passive" in pos:
            return pos.pop("passive")
        return weight
    if not signal:
        return weight
    if name == "stage":
        done = pos.get("steps", 0)
        if done >= p["steps"]:
            return weight
        pos["steps"] = done + 1
        # Equal tranches of original capital, not equal percentages of current NAV.
        return weight + (1 - weight) / (p["steps"] - done)
    return max(0.0, float(signal))


def _reason(name, p, pos, buy, initial):
    if name in strategy_params.COMBOS:
        return _combination_reason(p, pos["mix"])
    if name in extra_signals.NAMES:
        return extra_signals.reason(name, p, buy)
    if name == "hold":
        return f"买入持有启动，初始投入比例 {p['allocation']}%"
    if name == "core":
        if initial:
            return (
                "核心持仓启动，长期与趋势部分同时持有"
                if "passive" in pos
                else "核心持仓启动，仅配置长期部分"
            )
        return "趋势转强，加入趋势仓位" if buy else "趋势减弱，仅保留长期仓位"
    if name == "stage":
        return f"分批投入第 {pos['steps']}/{p['steps']} 次"
    if name in _FIXED:
        return f"模拟仓位{'低于' if buy else '高于'}目标仓位 {p['weight']}%"
    if name in ("vol", "trendvol"):
        if name == "trendvol" and not pos["weight"]:
            return "未满足趋势条件，模拟目标调整为空仓"
        return f"按最近 {p['vol_window']} 期收益和 {p['target']}% 年化波动目标调整"
    if name in ("month", "market", "ma200"):
        subject = "基准" if name == "market" else "个股"
        n = p["period"] if name == "ma200" else p["samples"]
        return f"{subject}收盘值{'高于' if buy else '不高于'} {n} 期均线"
    if name == "mom":
        return f"最近 {p['steps']} 期动量{'为正' if buy else '不再为正'}"
    if name == "cross":
        return f"{p['fast']} 期均线{'高于' if buy else '不高于'} {p['slow']} 期均线"
    if name == "macd":
        return "MACD 快慢线之差高于信号线" if buy else "MACD 快慢线之差不高于信号线"
    if name == "rsi":
        return f"RSI 不高于 {p['buy']}" if buy else f"RSI 不低于 {p['sell']}"
    if name == "channel":
        return f"突破此前 {p['entry']} 期收盘高点" if buy else f"跌破此前 {p['exit']} 期收盘低点"
    if name == "band":
        return "收盘值触及布林带下轨或更低" if buy else "收盘值回到布林带中轨或更高"
    if name == "pullback":
        return "上升趋势中的 RSI 回调" if buy else "回到短期均线或失去长期趋势"
    raise PeriodError("未知监控策略。")


def evaluate(
    series, params, state, currency, timeframe, start, until, *, begin="", finish="", not_before=""
):
    """Evaluate exchange-local closes in (start, until], returning (state, alerts).

    Input prices are already delayed/filtered by the feed. No further wall-clock
    offset is applied. Directional strategies warm up from the preceding signal.
    Budget/weight strategies start with simulated cash. Target percentages are
    close-time estimates, with no fees, rounding, settlement or next-open fills.
    Paused and off-window closes are valuation inputs only. They cannot trigger
    actions or advance the count of eligible bars.
    """
    lo, hi = begin or "00:00", finish or "23:59"
    if lo > hi:
        raise PeriodError("结束时刻不能早于开始时刻。")
    ends = series["ends"]
    if len(ends) != len(series["bars"]) or len(ends) != len(series["labels"]):
        raise PeriodError("监控 K 线与收盘时间不一致。")
    if any(a >= b for a, b in zip(ends, ends[1:])):
        raise PeriodError("监控 K 线收盘时间未严格递增。")
    result = dict(state) if state.get("start", start) == start else {}
    last = result.get("last_end", "")
    boundary = max(start[:16], not_before[:16], result.get("not_before", ""))
    result.update(start=start, last_end=last, not_before=boundary)
    stop = bisect_right(ends, until[:16])
    if not stop or ends[stop - 1] <= last:
        return result, []
    bars, labels = series["bars"][:stop], series["labels"][:stop]
    first = bisect_right(ends, max(last, start[:16]), 0, stop)
    count = result.get("count", 0)
    warm = (
        []
        if count
        else [
            i for i in range(bisect_right(ends, start[:16], 0, stop)) if lo <= ends[i][11:16] <= hi
        ]
    )
    eligible = []
    carry = result.get("carry", 1.0)

    # Within a response use ratios of adjacent total return levels, never ratios
    # across two differently rebased provider windows. Handle a missing overlap
    # with the last observed raw close and explicit corporate actions.
    factors = []
    for i in range(first, stop):
        b = bars[i]
        if not all(math.isfinite(v) and v > 0 for v in (b.close, b.tr)):
            raise PeriodError("监控 K 线价格无效。")
        if i:
            factor = b.tr / bars[i - 1].tr
        elif count and state.get("close"):
            factor = b.split * (b.close + b.dividend) / state["close"]
        else:
            factor = 1.0
        if not math.isfinite(factor) or factor <= 0:
            raise PeriodError("监控 K 线收益无效。")
        # Off-window movement changes valuation at the next allowed close,
        # but cannot trigger a trade or advance a scheduled rule's counter.
        carry *= factor
        if ends[i] > boundary and lo <= ends[i][11:16] <= hi:
            eligible.append(i)
            factors.append(carry)
            carry = 1.0
    result.update(
        last_end=ends[stop - 1],
        close=float(bars[-1].close),
        count=count + len(eligible),
        carry=carry if count or eligible else 1.0,
    )
    if count and not eligible:
        return result, []

    slots = 1 if timeframe == "1Day" else bar_rules.bars_per_day(currency, PERIODS[timeframe])
    events, waiting, positions = [], [], {}
    windows = {}
    initializing = not count and boundary == start[:16]
    prior_day = ""
    if initializing and timeframe != "1Day" and not (begin or finish):
        prior_day = min(start[:10], bars[0].day)

    def window(rule, settings, *, combo=False):
        # Share only the immutable signal stream between identical members.
        # Every combination owns its own exposure, counters and vote history.
        # A calendar trendvol member must wait for its trend samples. An
        # early standalone exit is not a valid vote to start other sleeves.
        key = rule, tuple(sorted(settings.items())), combo and settings.get("mode") == "calendar"
        if key not in windows:
            windows[key] = _signal_window(
                rule,
                settings,
                bars,
                labels,
                series,
                warm,
                eligible,
                count,
                slots,
                combo=combo,
                prior_day=prior_day,
            )
        return windows[key]

    for name, p in params.items():
        saved = result.get("positions", {}).get(name)
        if name in strategy_params.COMBOS:
            # A delayed historical close can refine the initial baseline only
            # until the first observed, eligible decision.
            if initializing and warm and ends[warm[-1]] > last:
                saved = None
            pos, signals = _combination_window(p, saved, window, warm, eligible)
        else:
            previous, signals, ready = window(name, p)
            if not ready:
                waiting.append(name)
            directional = name in strategy_params.DIRECTIONAL
            baseline = 1.0 if directional and previous > 0 else 0.0
            pos = dict(saved or {"weight": baseline})
            if not count and directional and previous:
                pos["weight"] = baseline
        positions[name] = pos
        for j, signal in enumerate(signals):
            i = eligible[j]
            initial = count + j == 0
            before = pos["weight"] = _drift(pos["weight"], factors[j])
            target = _target(name, p, pos, signal, initial)
            change = target - before
            if abs(change) < _MIN_CHANGE - 1e-12:
                continue
            pos["weight"] = target
            events.append(
                dict(
                    rule=name,
                    side="buy" if change > 0 else "sell",
                    end=ends[i],
                    price=float(bars[i].close),
                    reason=_reason(name, p, pos, change > 0, initial),
                    target=round(target * 100, 4),
                )
            )
        if name in strategy_params.COMBOS and not all(pos["mix"]["ready"]):
            waiting.append(name)
    result.update(positions=positions, waiting=waiting)
    events.sort(key=lambda event: event["end"])
    return result, events
