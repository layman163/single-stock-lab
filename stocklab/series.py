"""Causal, aligned daily series. Pass only history available at the decision close."""

from math import isfinite, isqrt
from statistics import fmean, pstdev

# First valid zero-based index for an uninterrupted run, n=period.
SPECS = {
    "ema": ("close", "n-1"),
    "hma": ("close", "n+floor(sqrt(n))-2"),
    "atr": ("high low close", "n"),
    "natr": ("high low close", "n"),
    "plus_di": ("high low close", "n"),
    "minus_di": ("high low close", "n"),
    "adx": ("high low close", "2n-1"),
    "obv": ("close volume", "0"),
    "roc": ("close", "n"),
    "willr": ("high low close", "n-1"),
    "quantile": ("close", "n-1"),
    "zscore": ("close", "n-1"),
}
PARAMETERS = {"period": (14, 2, 4096), "q": (0.5, 0, 1)}


def wma(seq, n):
    return sum((j + 1) * v for j, v in enumerate(seq[-n:])) * 2 / (n * (n + 1))


def compute(name, close, *, high=None, low=None, volume=None, period=14, q=0.5):
    """None during warm-up. Missing/non-finite inputs reset the series; no interpolation."""
    n = period
    if name not in SPECS or type(n) is not int or not 2 <= n <= 4096 or not 0 <= q <= 1:
        raise ValueError("unknown indicator or invalid parameters")
    fields = {"high": high, "low": low, "volume": volume, "close": close}
    if any(fields[k] is None or len(fields[k]) != len(close) for k in SPECS[name][0].split()):
        raise ValueError("missing or misaligned indicator inputs")
    out = []
    c, h, l, mix = [], [], [], []
    state = tr = up = down = dx = 0
    for i, x in enumerate(close):
        value = None
        if any(fields[k][i] is None or not isfinite(fields[k][i]) for k in SPECS[name][0].split()):
            c, h, l, mix = [], [], [], []
            state = tr = up = down = dx = 0
            out.append(None)
            continue
        c.append(float(x))
        j = len(c) - 1
        if "high" in SPECS[name][0]:
            h.append(float(high[i]))
            l.append(float(low[i]))
        if name == "obv":
            if not j or c[-1] > c[-2]:
                state += float(volume[i])
            elif c[-1] < c[-2]:
                state -= float(volume[i])
            value = state
        elif name == "ema" and j >= n - 1:
            state = fmean(c) if j == n - 1 else state + 2 * (c[-1] - state) / (n + 1)
            value = state
        elif name == "hma" and j >= n - 1:
            mix.append(2 * wma(c, n // 2) - wma(c, n))
            if len(mix) >= isqrt(n):
                value = wma(mix, isqrt(n))
        elif name in ("atr", "natr", "plus_di", "minus_di", "adx") and j:
            a, b = h[-1] - h[-2], l[-2] - l[-1]
            smooth = j > n if name in ("atr", "natr") else j >= n
            scale = 1 - 1 / n if smooth else 1
            tr = tr * scale + max(h[-1], c[-2]) - min(l[-1], c[-2])
            up = up * scale + (a if a > b and a > 0 else 0)
            down = down * scale + (b if b > a and b > 0 else 0)
            if j >= n:
                if name == "atr":
                    value = tr / n
                elif name == "natr":
                    value = 100 * tr / n / c[-1] if c[-1] else None
                elif name == "plus_di":
                    value = 100 * up / tr if tr else 0
                elif name == "minus_di":
                    value = 100 * down / tr if tr else 0
                else:
                    ratio = 100 * abs(up - down) / (up + down) if up + down else 0
                    dx = dx * (scale if j >= 2 * n else 1) + ratio
                    if j >= 2 * n - 1:
                        value = dx / n
        elif name == "roc" and j >= n:
            value = 100 * (c[-1] / c[-n - 1] - 1) if c[-n - 1] else None
        elif name == "willr" and j >= n - 1:
            hi, lo = max(h[-n:]), min(l[-n:])
            value = -100 * (hi - c[-1]) / (hi - lo) if hi > lo else 0
        elif name == "quantile" and j >= n - 1:
            window = sorted(c[-n:])
            k = q * (n - 1)
            t = int(k)
            value = window[t] + (k - t) * (window[min(t + 1, n - 1)] - window[t])
        elif name == "zscore" and j >= n - 1:
            sd = pstdev(c[-n:])
            value = (c[-1] - fmean(c[-n:])) / sd if sd else None
        out.append(value)
    return out
