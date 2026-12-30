"""Bar-close signals for one validated set of technical strategy parameters."""

import math
import statistics

from stocklab import extra_signals
from stocklab.indicators import INDICATORS, Builtin, TALib
from stocklab.rules import compare_mean, precise


def needed(name, p):
    """Closes through the first possible entry, excluding the execution bar."""
    if name in extra_signals.NAMES:
        return extra_signals.needed(name, p)
    if name == "hold":
        return 1
    if name in ("ma200", "band"):
        return p["period"]
    if name == "cross":
        return p["slow"]
    if name == "macd":
        return p["slow"] + p["signal"]
    if name == "rsi":
        return p["period"] + 1
    if name == "channel":
        return p["entry"] + 1
    if name == "pullback":
        return max(p["long"], p["short"], p["rsi_period"] + 1)
    raise ValueError(f"Unsupported technical rule {name!r}")


def _macd(prices, p):
    # Preserve the built-in EMA seeds, warm-up and arithmetic order.
    fast = slow = prices[0]
    average = 0.0
    alpha = 2 / (p["signal"] + 1)
    ready = needed("macd", p)
    result = []
    for count, x in enumerate(prices, 1):
        fast += (x - fast) * 2 / (p["fast"] + 1)
        slow += (x - slow) * 2 / (p["slow"] + 1)
        diff = fast - slow
        average += (diff - average) * alpha
        result.append(0 if count < ready else 1 if diff > average else -1)
    return result


def _channel(bars, prices, entry, exit_, bounds=None):
    result = []
    last_action = 0
    for i, x in enumerate(prices):
        if bars[i].split != 1 or bars[i].dividend:
            last_action = i
        # The current close is never part of either comparison window.
        if bounds is None:
            top = max(prices[i - entry : i]) if i >= entry else math.inf
            bottom = min(prices[i - exit_ : i]) if i >= exit_ else -math.inf
        else:
            top = bounds[0][i - 1] if i >= entry else math.inf
            bottom = bounds[1][i - 1] if i >= exit_ else -math.inf
        if math.isclose(x, top, rel_tol=1e-11) or math.isclose(x, bottom, rel_tol=1e-11):
            start = max(0, i - max(entry, exit_))
            window = bars[start : i + 1]
            # Without corporate actions the exact return ratios telescope
            # to raw closes. This keeps repeated prices cheap on minute bars.
            exact = precise(window) if last_action > start else [b.close for b in window]
            x = exact[-1]
            if i >= entry:
                top = max(exact[-entry - 1 : -1])
            if i >= exit_:
                bottom = min(exact[-exit_ - 1 : -1])
        result.append(1 if x > top else -1 if x < bottom else 0)
    return result


def signals(bars, name, p, *, indicators="builtin"):
    """Return one state per bar. The caller handles position sizing and fills."""
    if indicators not in INDICATORS:
        raise ValueError("Unknown indicator implementation")
    if name in extra_signals.NAMES:
        return extra_signals.signals(bars, name, p)
    ready = needed(name, p)
    if name == "hold":
        return [1] * len(bars)
    prices = [b.tr for b in bars]
    use_talib = indicators == "talib"
    calc = TALib(prices) if use_talib else Builtin(prices)
    if name == "channel":
        # An exit can be ready earlier than the first entry.
        bounds = calc.channel(p["entry"], p["exit"]) if use_talib else None
        return _channel(bars, prices, p["entry"], p["exit"], bounds)
    result = [0] * len(prices)
    if len(prices) < ready:
        return result
    indices = range(ready - 1, len(prices))
    if name == "ma200":
        mean = calc.sma(p["period"])
        for i in indices:
            result[i] = 1 if prices[i] > mean[i] else -1
    elif name == "cross":
        fast, slow = calc.sma(p["fast"]), calc.sma(p["slow"])
        for i in indices:
            result[i] = 1 if fast[i] > slow[i] else -1
    elif name == "macd":
        if not use_talib:
            return _macd(prices, p)
        hist = calc.macd_histogram(p["fast"], p["slow"], p["signal"])
        for i in indices:
            result[i] = 1 if hist[i] > 0 else -1
    elif name == "rsi":
        strength = calc.rsi(p["period"])
        for i in indices:
            result[i] = 1 if strength[i] <= p["buy"] else -1 if strength[i] >= p["sell"] else 0
    elif name == "band":
        n = p["period"]
        mid, lower = calc.bands(n, p["multiplier"]) if use_talib else (calc.sma(n), None)
        for i in indices:
            if prices[i] >= mid[i]:
                result[i] = -1
            elif lower is not None:
                result[i] = 1 if prices[i] <= lower[i] else 0
            else:
                deviation = statistics.pstdev(prices[i + 1 - n : i + 1])
                if prices[i] <= mid[i] - p["multiplier"] * deviation:
                    result[i] = 1
    elif name == "pullback":
        long, short = calc.sma(p["long"]), calc.sma(p["short"])
        dips = calc.rsi(p["rsi_period"])
        last_change = 0
        for i, bar in enumerate(bars):
            if i and (bar.close != bars[i - 1].close or bar.split != 1 or bar.dividend):
                last_change = i
            if i < ready - 1:
                continue
            # A flat short window always meets the exit condition.
            if (
                last_change <= i + 1 - p["short"]
                or compare_mean(bars, prices, i, p["long"], long[i]) <= 0
                or compare_mean(bars, prices, i, p["short"], short[i]) >= 0
            ):
                result[i] = -1
            elif dips[i] <= p["buy"]:
                result[i] = 1
    return result
