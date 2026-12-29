"""Trading signals. No account is mutated by this module."""

import math
import re
import statistics
from collections.abc import Callable
from fractions import Fraction
from typing import Protocol

from .indicators import INDICATORS, Builtin, TALib

from .market import Bar

RULES = (
    "hold",
    "w50",
    "w75",
    "w90",
    "stage",
    "core",
    "month",
    "market",
    "mom",
    "vol",
    "trendvol",
    "cross",
    "ma200",
    "macd",
    "channel",
    "rsi",
    "band",
    "pullback",
)


class Signal(Protocol):
    def on_close(self, bar: Bar) -> int | float: ...


Factory = Callable[[], Signal]


def check_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", name):
        raise ValueError(
            "signal names need a lowercase letter followed by up to 30 letters, digits or underscores"
        )
    if name in (*RULES, "all", "custom"):
        raise ValueError(f"reserved signal name {name!r}")
    return name


def decision(strategy, bar, view=None):
    if view is not None and hasattr(strategy, "on_account"):
        strategy.on_account(view)
    x = strategy.on_close(bar)
    if not ((type(x) is int and x in (-1, 0, 1)) or (type(x) is float and 0 < x <= 1)):
        raise ValueError(f"{bar.day}: expected -1, 0, 1 (int) or target (0, 1] (float), got {x!r}")
    return x


def custom_signals(factory: Factory, bars, views=None) -> list:
    """Construct a fresh strategy each time, including for every rolling window."""
    strategy = factory()
    return [decision(strategy, bar, views[i] if views else None) for i, bar in enumerate(bars)]


def precise(bars):
    """Use decimal ratios when nearly tied prices could flip a comparison."""
    series = [Fraction(1)]
    for prev, bar in zip(bars, bars[1:]):
        series.append(
            series[-1]
            * bar.split
            * (Fraction(str(bar.close)) + Fraction(str(bar.dividend)))
            / Fraction(str(prev.close))
        )
    return series


def compare_mean(bars, prices, i, n, mean):
    total, score = float(mean), prices[i]
    if math.isclose(total, score, rel_tol=1e-11):
        exact = precise(bars[i - n + 1 : i + 1])
        total, score = sum(exact), n * exact[-1]
    return (score > total) - (score < total)


def month_signals(bars, rule, anchored):
    levels = [100.0] if anchored else []
    returns = []
    for i, bar in enumerate(bars):
        if i:
            returns.append(bar.tr / bars[i - 1].tr - 1)
        if not bar.month_end:
            yield 0
            continue
        levels.append(bar.tr)
        above = len(levels) >= 10 and bar.tr * 10 > math.fsum(levels[-10:])
        if rule.startswith("w"):
            yield int(rule[1:]) / 100.0
        elif rule == "stage":
            yield 1
        elif rule == "month":
            yield 0 if len(levels) < 10 else (1 if above else -1)
        elif rule == "mom":
            yield 0 if len(levels) <= 12 else (1 if bar.tr > levels[-13] else -1)
        elif len(returns) < 63:
            yield 0
        elif rule == "trendvol" and not above:
            yield -1
        else:
            sample = returns[-63:]
            ann = statistics.stdev(sample) * math.sqrt(252)
            yield min(1.0, 0.2 / ann) if ann > 0 else 1.0


def signals(bars, rule, anchored=False, *, indicators="builtin"):
    if indicators not in INDICATORS:
        raise ValueError("indicators must be builtin or talib")
    if rule == "hold":
        return [1] * len(bars)
    if rule in ("month", "stage", "mom", "vol", "trendvol", "w50", "w75", "w90"):
        return list(month_signals(bars, rule, anchored))
    prices = [b.tr for b in bars]
    calc = TALib(prices) if indicators == "talib" else Builtin(prices)
    if rule == "rsi":
        return [1 if x <= 30 else -1 if x >= 50 else 0 for x in calc.rsi(14)]
    if rule == "cross":
        fast, slow = calc.sma(20), calc.sma(60)
        return [0 if i < 59 else 1 if a > b else -1 for i, (a, b) in enumerate(zip(fast, slow))]
    if rule == "ma200":
        return [
            0 if i < 199 else 1 if prices[i] > avg else -1 for i, avg in enumerate(calc.sma(200))
        ]
    if rule == "macd":
        return [0 if i < 34 else 1 if h > 0 else -1 for i, h in enumerate(calc.macd_histogram())]
    if rule == "band":
        mid, low = calc.bands()
        return [-1 if x >= m else 1 if x <= lo else 0 for x, m, lo in zip(prices, mid, low)]
    if rule == "pullback":
        long, short, dips = calc.sma(200), calc.sma(5), calc.rsi(2)
        result = [0] * len(prices)
        for i in range(199, len(prices)):
            if (
                compare_mean(bars, prices, i, 200, long[i]) <= 0
                or compare_mean(bars, prices, i, 5, short[i]) >= 0
            ):
                result[i] = -1
            elif dips[i] <= 10:
                result[i] = 1
        return result
    if rule != "channel":
        raise ValueError(f"unsupported signal {rule!r}")
    highs, lows = calc.channel()
    result = []
    for i, x in enumerate(prices):
        # A breakout compares today's close to the channel ending yesterday.
        top = highs[i - 1] if i >= 55 else math.inf
        bottom = lows[i - 1] if i >= 20 else -math.inf
        if math.isclose(x, top, rel_tol=1e-11) or math.isclose(x, bottom, rel_tol=1e-11):
            z = precise(bars[max(0, i - 55) : i + 1])
            x = z[-1]
            if i >= 55:
                top = max(z[:-1])
            if i >= 20:
                bottom = min(z[-21:-1])
        result.append(1 if x > top else -1 if x < bottom else 0)
    return result
