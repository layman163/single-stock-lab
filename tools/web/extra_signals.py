"""Long-only OHLCV rules for both web backtests and closed-bar monitoring.

Each rule yields one integer per observed bar. +1 and -1 request holding the
stock and cash respectively. Zero preserves the last position, including
during warm-up and on undefined observations.
"""

from collections import deque
import math


def _hlc(bars):
    # Use only the action adjustment already known at this close. This puts
    # highs/lows and the previous close on the same total-return scale.
    for b in bars:
        yield b.high / b.close * b.tr, b.low / b.close * b.tr, b.tr


def _volumes(bars):
    # Express volume in initial share units. A dividend never changes share count.
    shares = 1.0
    for b in bars:
        shares *= float(b.split)
        yield b.volume / shares


def _supertrend(bars, p):
    n, multiple = p["period"], p["multiplier"]
    atr = 0.0
    bullish = False
    previous = bars[0].tr
    for i, (high, low, close) in enumerate(_hlc(bars)):
        extent = max(high, previous) - min(low, previous)
        middle = (high + low) / 2
        if i < n:
            # The very first true range is high minus low. Seed Wilder's ATR
            # with an SMA, then require a breakout on a subsequent close.
            atr += extent / n
            upper, lower = middle + multiple * atr, middle - multiple * atr
            yield 0
        else:
            atr += (extent - atr) / n
            ceiling, floor = middle + multiple * atr, middle - multiple * atr
            # A rebased total-return level may differ from a band by an
            # insignificant fraction, particularly after a split on a flat tape.
            margin = previous * 1e-12
            upper = ceiling if previous > upper + margin else min(ceiling, upper)
            lower = floor if previous < lower - margin else max(floor, lower)
            margin = close * 1e-12
            bullish = close >= lower - margin if bullish else close > upper + margin
            yield 1 if bullish else -1
        previous = close


def _adx(bars, p):
    n = p["period"]
    plus = minus = adx = 0.0
    prices = _hlc(bars)
    last_high, last_low, _ = next(prices)
    yield 0
    for i, (high, low, _) in enumerate(prices, 1):
        up, down = high - last_high, last_low - low
        tolerance = max(high, last_high) * 1e-12
        last_high, last_low = high, low
        if i > n:
            plus -= plus / n
            minus -= minus / n
        if up > max(down, 0) + tolerance:
            plus += up
        elif down > max(up, 0) + tolerance:
            minus += down
        if i < n:
            yield 0
            continue
        # +DI and -DI have the same positive true-range divisor. It cancels
        # both in their comparison and in DX. A motionless window has DX 0.
        dx = 100 * abs(plus - minus) / (plus + minus) if plus + minus else 0
        if i < 2 * n:
            adx += dx / n
        else:
            adx += (dx - adx) / n
        if i < 2 * n - 1:
            yield 0
        else:
            yield 1 if round(adx, 10) >= p["threshold"] and plus > minus else -1


def _stochastic(bars, p):
    n, smooth = p["period"], p["smooth"]
    highs, lows = deque(), deque()
    recent = deque(maxlen=smooth)
    previous = None
    for i, (high, low, close) in enumerate(_hlc(bars)):
        # Keep a descending queue of highs and an ascending one of lows.
        while highs and highs[-1][1] <= high:
            highs.pop()
        while lows and lows[-1][1] >= low:
            lows.pop()
        highs.append((i, high))
        lows.append((i, low))
        if highs[0][0] <= i - n:
            highs.popleft()
        if lows[0][0] <= i - n:
            lows.popleft()
        top, bottom = highs[0][1], lows[0][1]
        if i + 1 < n or math.isclose(top, bottom, rel_tol=1e-12):
            # A zero-range window has undefined %K. Do not cross a gap.
            recent.clear()
            previous = None
            yield 0
            continue
        k = 100 * (close - bottom) / (top - bottom)
        recent.append(k)
        if len(recent) < smooth:
            yield 0
            continue
        d = math.fsum(recent) / smooth
        spread = round(k - d, 10)
        action = 0
        if previous is not None:
            old_k, old_spread = previous
            if old_spread <= 0 < spread and old_k <= p["buy"]:
                action = 1
            elif old_spread >= 0 > spread and old_k >= p["sell"]:
                action = -1
        previous = round(k, 10), spread
        yield action


def _reversion(value, p):
    # Suppress cancellation noise at exact thresholds, e.g. CCI = -100.
    value = round(value, 10)
    return 1 if value <= p["buy"] else -1 if value >= p["sell"] else 0


def _cci(bars, p):
    n = p["period"]
    prices = deque(maxlen=n)
    for high, low, close in _hlc(bars):
        typical = (high + low + close) / 3
        prices.append(typical)
        if len(prices) < n:
            yield 0
            continue
        mean = math.fsum(prices) / n
        deviation = math.fsum(abs(v - mean) for v in prices) / n
        if deviation <= mean * 1e-12:
            yield 0
        else:
            yield _reversion((typical - mean) / (0.015 * deviation), p)


def _mfi(bars, p):
    n = p["period"]
    positive, negative = deque(maxlen=n), deque(maxlen=n)
    previous = None
    for (high, low, close), volume in zip(_hlc(bars), _volumes(bars), strict=True):
        typical = (high + low + close) / 3
        if previous is not None:
            flow = 0 if math.isclose(typical, previous, rel_tol=1e-12) else typical * volume
            positive.append(flow if typical > previous else 0)
            negative.append(flow if typical < previous else 0)
        previous = typical
        if len(positive) < n or not volume:
            yield 0
            continue
        inflow, outflow = math.fsum(positive), math.fsum(negative)
        total = inflow + outflow
        yield _reversion(100 * inflow / total, p) if total else 0


def _cmf(bars, p):
    n, threshold = p["period"], p["threshold"]
    volumes, flows = deque(maxlen=n), deque(maxlen=n)
    for b, volume in zip(bars, _volumes(bars), strict=True):
        # The same adjustment applies to H, L, and C within a single bar and
        # cancels in this ratio. A one-price bar contributes neutral pressure.
        spread = b.high - b.low
        pressure = ((b.close - b.low) - (b.high - b.close)) / spread if spread else 0
        volumes.append(volume)
        flows.append(pressure * volume)
        if len(volumes) < n or not volume:
            yield 0
            continue
        percent = round(100 * math.fsum(flows) / math.fsum(volumes), 10)
        yield 1 if percent > threshold else -1 if percent < -threshold else 0


# Label, engine and number of closes through the first possible signal.
_RULES = {
    "supertrend": ("超级趋势", _supertrend, lambda p: p["period"] + 1),
    "adx": ("ADX 趋势", _adx, lambda p: 2 * p["period"]),
    "stochastic": ("随机指标", _stochastic, lambda p: p["period"] + p["smooth"]),
    "cci": ("CCI 顺势指标", _cci, lambda p: p["period"]),
    "mfi": ("资金流量指标", _mfi, lambda p: p["period"] + 1),
    "cmf": ("蔡金资金流", _cmf, lambda p: p["period"]),
}
NAMES = {key: spec[0] for key, spec in _RULES.items()}


def needed(name, p):
    return _RULES[name][2](p)


def signals(bars, name, p):
    if len(bars) < needed(name, p):
        return [0] * len(bars)
    return list(_RULES[name][1](bars, p))


def reason(name, p, buy):
    if name == "supertrend":
        direction = "向上" if buy else "向下"
        return f"超级趋势{direction}，采用 {p['period']} 期 ATR 和 {p['multiplier']} 倍波幅"
    if name == "adx":
        return (
            f"ADX 达到 {p['threshold']} 且 +DI 高于 −DI"
            if buy
            else f"ADX 低于 {p['threshold']} 或 +DI 不再高于 −DI"
        )
    if name == "stochastic":
        return (
            f"前一根 %K 不高于 {p['buy']}，本根上穿 %D"
            if buy
            else f"前一根 %K 不低于 {p['sell']}，本根下穿 %D"
        )
    if name == "cmf":
        return f"CMF 高于 {p['threshold']}%" if buy else f"CMF 低于 −{p['threshold']}%"
    if name in ("cci", "mfi"):
        label = name.upper()
        return f"{label} 不高于 {p['buy']}" if buy else f"{label} 不低于 {p['sell']}"
    raise ValueError(f"Unknown indicator {name!r}")
