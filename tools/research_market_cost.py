"""Independent long-only market-cost-v1 replay on daily bars. No application imports."""

import math
from dataclasses import asdict, dataclass
from datetime import date

VERSION = "market-cost-v1"
CASH = 100000.0


@dataclass(frozen=True)
class Model:
    commission: float
    minimum: float
    transfer: float
    stamp: float = 0.0005
    slip: float = 0.001
    lot: int = 1
    buffer: float = 1.0

    def charges(self, qty, price):
        value = abs(qty) * price
        return (
            max(self.minimum, value * self.commission),
            value * self.transfer,
            value * self.stamp if qty < 0 else 0.0,
        )

    def fill(self, qty, prior, bar, cash, held, *, kind="market", timing="next_open"):
        if kind != "market" or timing != "next_open":
            raise ValueError("Only next-open market execution")
        if type(qty) is not int or not qty or held + qty < 0:
            raise ValueError("Expected long-only signed integer order")
        _, op, hi, lo, _, _ = bar
        price = min(hi, op * (1 + self.slip)) if qty > 0 else max(lo, op * (1 - self.slip))
        if qty > 0:
            for p in (prior, price):
                if cash - qty * p - sum(self.charges(qty, p)) < 0:
                    return cash, held, ["Margin", 0, 0.0, 0.0]
        fee = sum(self.charges(qty, price))
        return cash - qty * price - fee, held + qty, ["Completed", qty, price, fee]

    def describe(self):
        return asdict(self)


# magic-alt run_strategy passes 0.001 with percabs=False.
MAGIC = Model(0.001 / 100, 0, 0, lot=100, buffer=1.0006)
QUANT = Model(0.00025, 5, 0.00001)
RULES = {
    "donchian": MAGIC,
    "multifactor": MAGIC,
    "bollinger": MAGIC,
    "quant_diagnostic": QUANT,
    "quant_resonance": QUANT,
    "magic_probe": MAGIC,
    "quant_probe": QUANT,
}

# Column order date, open, high, low, close, volume. All orders submitted at close.
EDGE = [
    (100, 101, 99, 100),
    (101, 101.01, 100, 101),
    (103, 104, 102.99, 103),
    (115, 116, 114, 115),
    (90, 91, 89, 90),
    (89, 90, 88, 89),
    (91, 92, 90, 91),
    (92, 93, 91, 92),
    (93, 94, 92, 93),
    (94, 95, 93, 94),
]
# Automatic lot sizing (QuantP probe uses explicit 100), gap rejection, rejection
# at submission despite a favorable open, odd-lot override and partial exit.
SCRIPT = {0: None, 1: "close", 2: 960, 3: 900, 4: 137, 5: -37, 6: -100, 7: 500, 8: -500}


def probe():
    return [[f"2025-01-{i + 1:02}", *bar, 100000] for i, bar in enumerate(EDGE)]


def signals(key, bars):
    """Advance indicators once per close. Yield independent entry and exit predicates."""
    closes, highs, lows, tr, atrs, gains, losses = [], [], [], [], [], [], []
    last_diff = 0
    volumes, returns, scores = [], [], []
    for i, (_, _, high, low, c, volume) in enumerate(bars):
        volumes.append(volume)
        if i:
            returns.append(c / closes[-1] - 1)
            delta = c - closes[-1]
            gains.append(max(0, delta))
            losses.append(max(0, -delta))
            tr.append(max(high, closes[-1]) - min(low, closes[-1]))
        if i == 14:
            atr, gain, loss = (math.fsum(seq) / 14 for seq in (tr, gains, losses))
        elif i > 14:
            atr, gain, loss = (
                v * (1 - 1 / 14) + seq[-1] / 14
                for v, seq in ((atr, tr), (gain, gains), (loss, losses))
            )
        if i >= 14:
            atrs.append(atr)
        closes.append(c)
        buy = sell = False
        if key == "donchian" and i >= 33:
            buy = c > max(highs[-20:]) and atr > math.fsum(atrs[-20:]) / 20
            sell = c < min(lows[-10:])
        elif key in ("bollinger", "quant_diagnostic") and i >= 19:
            window = closes[-20:]
            avg = math.fsum(window) / 20
            dev = math.sqrt(abs(math.fsum(x * x for x in window) / 20 - avg * avg))
            if key == "bollinger":
                rsi = 100 - 100 / (1 + gain / loss) if loss else (100 if gain else 50)
                buy, sell = c < avg - 2 * dev and rsi < 30, c >= avg
            else:
                if not dev:
                    raise ValueError("Upstream Z-score undefined")
                buy, sell = (c - avg) / dev < -2, c > avg
        elif key == "multifactor" and i >= 60:
            avg = math.fsum(closes[-20:]) / 20
            volavg = math.fsum(volumes[-20:]) / 20
            mean = math.fsum(returns[-20:]) / 20
            std = math.sqrt(abs(math.fsum(x * x for x in returns[-20:]) / 20 - mean * mean))
            score = (
                (c / closes[-21] - 1) * 0.3
                + (c / closes[-61] - 1) * 0.2
                - std * 100 * 0.2
                + (c / avg - 1) * 100 * 0.15
                + (volume / volavg - 1) * 0.15
            )
            scores.append(score)
            if len(scores) >= 20:
                values = scores[-60:]
                avg = math.fsum(values) / len(values)
                sigma = math.sqrt(math.fsum((x - avg) ** 2 for x in values) / len(values))
                z = (score - avg) / sigma if sigma else 0
                buy, sell = z > 0, z < -0.5
        elif key == "quant_resonance" and i >= 29:
            diff = math.fsum(closes[-10:]) / 10 - math.fsum(closes[-30:]) / 30
            if i >= 30:
                if loss == 0:
                    raise ValueError("Upstream RSI undefined")
                cross = last_diff < 0 and diff > 0
                oversold = 100 - 100 / (1 + gain / loss) < 35
                surge = volume > 1.5 * (math.fsum(volumes[-20:]) / 20)
                allowed = i < 60 or c / closes[-61] - 1 > -0.05
                count = 1 + cross + oversold + surge if allowed else 0
                buy, sell = count >= 3, count < 2
            if diff:
                last_diff = diff
        highs.append(high)
        lows.append(low)
        yield buy, sell, atr if i >= 14 else None


def replay(key, bars):
    if key not in RULES:
        raise ValueError("Unsupported strategy or protective orders")
    model = RULES[key]
    entry = None
    held = pending = 0
    cash = CASH
    trace = []
    previous = None
    for i, (bar, (buy, sell, atr)) in enumerate(zip(bars, signals(key, bars), strict=True)):
        day, op, hi, lo, c, _ = bar
        if (
            not all(math.isfinite(x) and x > 0 for x in bar[1:])
            or not lo <= min(op, c) <= max(op, c) <= hi
            or (previous and date.fromisoformat(day) <= previous)
        ):
            raise ValueError("Invalid daily bar")
        previous = date.fromisoformat(day)
        event = ["-", 0, 0.0, 0.0]
        if pending:
            cash, held, event = model.fill(pending, bars[i - 1][4], bar, cash, held)
        qty = 0
        direction = 0
        if key == "quant_resonance" and held and c / entry - 1 < -0.05:
            sell = True
        if key.endswith("_probe"):
            qty = SCRIPT.get(i, 0)
            if qty == "close":
                qty = -held
            if qty is None and model == QUANT:
                qty = 100
            direction = 1 if qty is None or qty > 0 else -1 if qty else 0
        elif not held and buy:
            qty = None
            direction = 1
        elif held and sell:
            qty = -held
            direction = -1
        if key == "multifactor" and direction > 0:
            qty = 100 * max(1, int(cash * 0.02 / (atr * 2)) // 100) if atr else 100
        if key == "quant_resonance" and direction > 0:
            qty = int(cash / c)
            if qty:
                entry = c
            else:
                direction = 0
        if key == "quant_diagnostic" and direction:
            prior = bars[i - 1][4]
            if direction > 0:
                qty = 0 if c >= round(prior * 1.1, 2) * 0.995 else int(cash / c)
            elif c <= round(prior * 0.9, 2) * 1.005:
                qty = 0
        pending = int(cash / (c * model.buffer)) // model.lot * model.lot if qty is None else qty
        trace.append([day, direction, pending, *event, held, cash, cash + held * c])
    return trace
