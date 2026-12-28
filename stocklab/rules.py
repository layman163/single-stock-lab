"""Trading signals. No account is mutated by this module."""

import math
from collections.abc import Callable
from fractions import Fraction
from typing import Protocol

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


def custom_signals(factory: Factory, bars) -> list:
    """Construct a fresh strategy each time, including for every rolling window."""
    strategy = factory()
    values = []
    for bar in bars:
        x = strategy.on_close(bar)
        if not ((type(x) is int and x in (-1, 0, 1)) or (type(x) is float and 0 < x <= 1)):
            raise ValueError(
                f"{bar.day}: expected -1, 0, 1 (int) or target (0, 1] (float), got {x!r}"
            )
        values.append(x)
    return values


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


def compare_mean(bars, prices, i, n):
    total, score = math.fsum(prices[i - n + 1 : i + 1]), n * prices[i]
    if math.isclose(total, score, rel_tol=1e-11):
        exact = precise(bars[i - n + 1 : i + 1])
        total, score = sum(exact), n * exact[-1]
    return (score > total) - (score < total)


def rsi(prices, length, buy, sell):
    up = down = 0.0
    result = [0]
    for i, (prev, current) in enumerate(zip(prices, prices[1:]), 1):
        move = current - prev
        if i <= length:
            up += max(0.0, move) / length
            down += max(0.0, -move) / length
        else:
            up = (up * (length - 1) + max(0.0, move)) / length
            down = (down * (length - 1) + max(0.0, -move)) / length
        strength = 100 * up / (up + down) if up + down else 50
        result.append(
            0 if i < length else (1 if strength <= buy else -1 if strength >= sell else 0)
        )
    return result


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
            mean = math.fsum(sample) / 63
            ann = math.sqrt(math.fsum((x - mean) ** 2 for x in sample) / 62) * math.sqrt(252)
            yield min(1.0, 0.2 / ann) if ann > 0 else 1.0


def signals(bars, rule, anchored=False):
    if rule == "hold":
        return [1] * len(bars)
    if rule in ("month", "stage", "mom", "vol", "trendvol", "w50", "w75", "w90"):
        return list(month_signals(bars, rule, anchored))
    prices = [b.tr for b in bars]
    if rule == "rsi":
        return rsi(prices, 14, 30, 50)
    if rule == "pullback":
        dips = rsi(prices, 2, 10, 101)
    if rule not in ("cross", "ma200", "macd", "pullback", "band", "channel"):
        raise ValueError(f"unsupported signal {rule!r}")
    fast = slow = prices[0]
    average = 0.0
    result = []
    for i, x in enumerate(prices):
        v = 0
        if rule == "cross" and i >= 59:
            v = (
                1
                if math.fsum(prices[i - 19 : i + 1]) / 20 > math.fsum(prices[i - 59 : i + 1]) / 60
                else -1
            )
        elif rule == "ma200" and i >= 199:
            v = 1 if x * 200 > math.fsum(prices[i - 199 : i + 1]) else -1
        elif rule == "macd":
            fast += (x - fast) * 2 / 13
            slow += (x - slow) * 2 / 27
            diff = fast - slow
            average += (diff - average) * 0.2
            if i >= 34:
                v = 1 if diff > average else -1
        elif rule == "pullback" and i >= 199:
            if compare_mean(bars, prices, i, 200) <= 0 or compare_mean(bars, prices, i, 5) >= 0:
                v = -1
            elif dips[i] == 1:
                v = 1
        elif rule == "channel":
            top = max(prices[i - 55 : i]) if i >= 55 else math.inf
            bottom = min(prices[i - 20 : i]) if i >= 20 else -math.inf
            if math.isclose(x, top, rel_tol=1e-11) or math.isclose(x, bottom, rel_tol=1e-11):
                z = precise(bars[max(0, i - 55) : i + 1])
                x = z[-1]
                if i >= 55:
                    top = max(z[:-1])
                if i >= 20:
                    bottom = min(z[-21:-1])
            v = 1 if x > top else -1 if x < bottom else 0
        elif rule == "band" and i >= 19:
            sample = prices[i - 19 : i + 1]
            avg = math.fsum(sample) / 20
            dev = math.sqrt(math.fsum((z - avg) ** 2 for z in sample) / 20)
            v = -1 if x >= avg else 1 if x <= avg - 2 * dev else 0
        result.append(v)
    return result
