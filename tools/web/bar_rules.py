"""Per-strategy signals for regular bar intervals and calendar month ends."""

from dataclasses import dataclass
import math
import statistics

from minute_store import PeriodError

DEFAULT_INTERVAL = 21
PERIODIC = frozenset(("w50", "w75", "w90", "stage", "month", "market", "mom", "vol", "trendvol"))
NAMES = {
    "month": "周期趋势",
    "core": "核心持仓的趋势部分",
    "market": "基准趋势",
    "mom": "周期动量",
    "vol": "目标波动率",
    "trendvol": "趋势控波",
}


def plan(body):
    """The current intraday default is bar-based. 1Day always keeps the native rules."""
    daily = body.get("timeframe", "1Day") == "1Day"
    mode = body.get("strategy_mode", "calendar" if daily else "bars")
    if mode not in ("calendar", "bars") or (daily and mode != "calendar"):
        raise PeriodError("策略模式无效。日线沿用月末规则，分时可切换为按 K 线调仓。")
    if mode == "calendar":
        return None
    n = body.get("rebalance_bars", DEFAULT_INTERVAL)
    if type(n) is not int or not 1 <= n <= 252:
        raise PeriodError("调仓间隔须为 1 到 252 之间的整数。")
    return n


def bars_per_day(currency, minutes):
    # Typical full session on the provider, including a short closing bucket.
    if currency == "CNY":
        return 238 if minutes == 1 else 2 * math.ceil(120 / minutes)
    if currency == "HKD":
        return math.ceil(150 / minutes) + math.ceil(180 / minutes)
    return math.ceil(390 / minutes)


def _target_weight(sample, slots, risk, cap):
    annual = statistics.stdev(sample) * math.sqrt(252 * slots)
    # The ledger distinguishes an entry (int 1) from a target (float 1.0).
    return min(cap, risk / annual) if annual > 0 else cap


def cadence(name, p, slots):
    """Build a separate bar schedule for each rule with validated parameters."""
    if (name not in PERIODIC and name != "core") or p["mode"] == "calendar":
        return None
    return Cadence(
        interval=p["interval"],
        slots=slots,
        samples=p.get("samples", 10),
        steps=p.get("steps", 12),
        vol_window=p.get("vol_window", 63),
        risk=p.get("target", 20) / 100.0,
        cap=p.get("cap", 100) / 100.0,
        weight=p["weight"] / 100.0 if name.startswith("w") else None,
    )


def calendar_signals(bars, name, p, anchored=False, *, combo=False):
    """Return one state per daily bar, before trimming the warm-up prefix.

    The caller supplies benchmark bars for market, and funds the two legs of
    core separately. The stage ledger counts purchases only after trimming.
    """
    if name in ("core", "market"):
        name = "month"
    if name not in PERIODIC:
        raise ValueError("非调仓类策略。")
    levels = [100.0] if anchored else []
    returns = []
    samples, steps = p.get("samples", 10), p.get("steps", 12)
    window = p.get("vol_window", 63)
    states = [0] * len(bars)
    for i, bar in enumerate(bars):
        if i and name in ("vol", "trendvol"):
            returns.append(bar.tr / bars[i - 1].tr - 1)
        if not bar.month_end:
            continue
        levels.append(bar.tr)
        # Keep the original calendar comparison and optional anchor exactly.
        above = len(levels) >= samples and bar.tr * samples > math.fsum(levels[-samples:])
        if name.startswith("w"):
            states[i] = p["weight"] / 100.0
        elif name == "stage":
            states[i] = 1
        elif name == "month":
            if len(levels) >= samples:
                states[i] = 1 if above else -1
        elif name == "mom":
            if len(levels) > steps:
                states[i] = 1 if bar.tr > levels[-steps - 1] else -1
        elif len(returns) >= window:
            # A legacy flat exit is harmless in an empty standalone book.
            # Do not let it count as a ready vote before the trend is known.
            if combo and name == "trendvol" and len(levels) < samples:
                continue
            if name == "trendvol" and not above:
                states[i] = -1
            else:
                states[i] = _target_weight(
                    returns[-window:], 1, p["target"] / 100.0, p["cap"] / 100.0
                )
    return states


@dataclass(frozen=True)
class Cadence:
    interval: int
    slots: int
    vol_window: int = 63
    risk: float = 0.20
    samples: int = 10
    steps: int = 12
    cap: float = 1.0
    weight: float | None = None

    def metadata(self):
        return dict(
            rebalance_bars=self.interval,
            first_decision="first_in_range_close",
            trend_samples=self.samples,
            trend_spacing_bars=self.interval,
            momentum_bars=self.steps * self.interval,
            stage_count=self.steps,
            volatility_return_bars=self.vol_window,
            target_annual_volatility=self.risk,
            full_session_bars=self.slots,
            annualization_bars=252 * self.slots,
        )

    def needed(self, name):
        """Number of bars strictly before a decision (selected bar is included later)."""
        trend = (self.samples - 1) * self.interval
        return {
            "month": trend,
            "core": trend,
            "market": trend,
            "mom": self.steps * self.interval,
            "vol": self.vol_window,
            "trendvol": max(self.vol_window, trend),
        }.get(name, 0)

    def earliest_fill(self, name, offset, delay=0):
        missing = max(0, self.needed(name) - offset)
        return math.ceil(missing / self.interval) * self.interval + 1 + delay

    def _trend(self, prices, i):
        # Caller verifies minimum history; there are no negative indices or future closes.
        # A flat series must stay exactly on its mean, even for binary fractions.
        return (
            math.fsum(prices[i] - prices[i - k * self.interval] for k in range(1, self.samples)) > 0
        )

    def _weight(self, prices, i):
        sample = [prices[k] / prices[k - 1] - 1 for k in range(i - self.vol_window + 1, i + 1)]
        return _target_weight(sample, self.slots, self.risk, self.cap)

    def signals(self, name, prices, offset, labels, benchmark=()):
        if name == "core":
            name = "month"
        if name not in PERIODIC:
            raise ValueError("非调仓类策略。")
        count = len(prices) - offset
        if offset < 0 or count != len(labels):
            raise ValueError("行情和时间标签不一致。")
        states = [0] * count
        required = self.needed(name)
        if name == "market":
            # The reference uses its own sequence and clock, with exact joins
            # only at decision instants. Missing prints cause no new order.
            ref = [v for _, v in benchmark]
            position = {stamp: i for i, (stamp, _) in enumerate(benchmark)}
        for j in range(0, count, self.interval):
            i = offset + j
            if name == "market":
                k = position.get(labels[j])
                if k is not None and k >= required:
                    states[j] = 1 if self._trend(ref, k) else -1
            elif i < required:
                continue
            elif name.startswith("w"):
                states[j] = self.weight if self.weight is not None else int(name[1:]) / 100.0
            elif name == "stage":
                if j >= self.steps * self.interval:
                    break
                states[j] = 1
            elif name == "month":
                states[j] = 1 if self._trend(prices, i) else -1
            elif name == "mom":
                states[j] = 1 if prices[i] > prices[i - required] else -1
            elif name == "trendvol" and not self._trend(prices, i):
                states[j] = -1
            else:
                states[j] = self._weight(prices, i)
        return states
