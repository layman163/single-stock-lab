"""Point-in-time price indicators. Strategy decisions live in rules.py."""

from importlib.metadata import version
import math
import statistics

INDICATORS = ("builtin", "talib")


def talib_modules():
    try:
        import numpy as np
        import talib as ta
    except (ImportError, OSError) as exc:
        raise RuntimeError('TA-Lib indicators require python -m pip install ".[research]"') from exc
    if ta.get_compatibility() != 0 or any(ta.get_unstable_period(k) for k in ("EMA", "RSI")):
        raise ValueError("TA-Lib needs default compatibility and EMA/RSI unstable periods")
    return np, ta


def library_versions(exchange=None, indicators="builtin"):
    """Include selected providers in run metadata and resume checks."""
    if indicators not in INDICATORS:
        raise ValueError("indicators must be builtin or talib")
    versions = {}
    if exchange:
        for name in ("pandas-market-calendars", "exchange-calendars", "pandas", "numpy"):
            versions[name] = version(name)
    if indicators == "talib":
        np, ta = talib_modules()
        versions.update(
            {
                "numpy": np.__version__,
                "TA-Lib": ta.__version__,
                "ta-lib-core": ta.__ta_version__.decode().split()[0],
            }
        )
    return versions


class Builtin:
    """The original offline calculations for reproducibility without extra packages."""

    def __init__(self, prices):
        self.prices = prices

    def rolling(self, n, function):
        p = self.prices
        return [function(p[i + 1 - n : i + 1]) if i + 1 >= n else math.nan for i in range(len(p))]

    def sma(self, n):
        return self.rolling(n, lambda window: math.fsum(window) / n)

    def rsi(self, n):
        up = down = 0.0
        values = [math.nan]
        for i, (a, b) in enumerate(zip(self.prices, self.prices[1:]), 1):
            gain, loss = max(0.0, b - a), max(0.0, a - b)
            if i <= n:
                up += gain / n
                down += loss / n
            else:
                up = (up * (n - 1) + gain) / n
                down = (down * (n - 1) + loss) / n
            strength = 100 * up / (up + down) if up + down else 50
            values.append(math.nan if i < n else strength)
        return values

    def macd_histogram(self):
        fast = slow = self.prices[0]
        average = 0.0
        values = []
        for x in self.prices:
            fast += (x - fast) * 2 / 13
            slow += (x - slow) * 2 / 27
            diff = fast - slow
            average += (diff - average) * 0.2
            values.append(diff - average)
        return values

    def channel(self):
        return self.rolling(55, max), self.rolling(20, min)

    def bands(self):
        mid = self.sma(20)
        deviation = self.rolling(20, statistics.pstdev)
        return mid, [m - 2 * sd for m, sd in zip(mid, deviation)]


class TALib:
    """TA-Lib uses float64 input and returns NaNs during the lookback period."""

    def __init__(self, prices):
        np, self.ta = talib_modules()
        self.prices = np.asarray(prices, dtype="float64")

    def sma(self, n):
        return self.ta.SMA(self.prices, timeperiod=n)

    def rsi(self, n):
        values = self.ta.RSI(self.prices, timeperiod=n)
        # An initially flat market is neutral in this lab, including for RSI(2).
        first_move = next(
            (i for i, x in enumerate(self.prices) if x != self.prices[0]), len(values)
        )
        values[n:first_move] = 50.0
        return values

    def macd_histogram(self, fast=12, slow=26, signal=9):
        return self.ta.MACD(self.prices, fastperiod=fast, slowperiod=slow, signalperiod=signal)[2]

    def channel(self, entry=55, exit_=20):
        return (
            self.ta.MAX(self.prices, timeperiod=entry),
            self.ta.MIN(self.prices, timeperiod=exit_),
        )

    def bands(self, period=20, multiplier=2):
        _, middle, lower = self.ta.BBANDS(
            self.prices, timeperiod=period, nbdevup=multiplier, nbdevdn=multiplier, matype=0
        )
        return middle, lower
