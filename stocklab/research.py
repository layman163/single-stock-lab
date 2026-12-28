"""Stable entry point for Python callers. No path or account dependencies."""

import math
import statistics
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .indicators import library_versions
from .ledger import cents, combine, replay
from .market import Bar
from .rules import RULES, Factory, custom_signals, signals


@dataclass(frozen=True)
class Scenario:
    fee_bp: int = 5
    extra_delay: int = 0
    dividend_cut: int = 0
    cash_rate: int = 0


SCENARIOS = {
    "base": Scenario(),
    "cost": Scenario(fee_bp=25),
    "lag": Scenario(extra_delay=1),
    "div": Scenario(dividend_cut=30),
    "cash": Scenario(cash_rate=3),
    "combined": Scenario(25, 1, 30),
}


def select_rules(rules=None, *, custom=False, include_hold=True):
    if rules is None:
        rules = ("hold", "w75") if custom else ("hold", "w75", "ma200", "vol")
    names = tuple(rules)
    if names == ("all",):
        names = tuple(RULES)
    if not names or len(set(names)) != len(names):
        raise ValueError("select distinct rules")
    for name in names:
        if name not in RULES and not (custom and name == "custom"):
            raise ValueError(f"unknown or unavailable rule {name!r}")
    if custom and "custom" not in names:
        names += ("custom",)
    if include_hold and "hold" not in names:
        names = ("hold", *names)
    return names


@dataclass(frozen=True)
class Study:
    symbol: str
    bars: tuple[Bar, ...]
    benchmark: tuple[Bar, ...] = ()
    anchored: bool = False
    initial_base: int = 10_000
    fx: float = 1.0
    indicators: str = "builtin"

    def __post_init__(self):
        library_versions(indicators=self.indicators)
        if self.initial_base <= 0 or not math.isfinite(self.fx) or self.fx <= 0:
            raise ValueError("initial capital and base currency units per USD must be positive")
        if self.capital < 2 or len(self.bars) < 2:
            raise ValueError("need at least two cents and two sessions")

    @property
    def capital(self):
        return cents(Decimal(self.initial_base) / Decimal(str(self.fx)))

    def compare(
        self,
        rules=None,
        *,
        include_hold=True,
        start=None,
        end=None,
        scenario="base",
        strategy: Factory | None = None,
        verify=False,
    ):
        """Compute independent books. Start is an observation, not an execution."""
        rules = select_rules(rules, custom=strategy is not None, include_hold=include_hold)
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}")
        cfg = SCENARIOS[scenario]
        dates = {b.day: i for i, b in enumerate(self.bars)}
        first = start or self.bars[0].day
        last = end or self.bars[-1].day
        if first not in dates or last not in dates or first >= last:
            raise ValueError("start and end must be two increasing session dates from the CSV")
        offset = dates[first]
        history = self.bars[: dates[last] + 1]
        tape = history[offset:]
        if cfg.dividend_cut:
            tape = tuple(
                b._replace(dividend=round(b.dividend * (100 - cfg.dividend_cut) / 100, 8))
                for b in tape
            )

        def positions(rule):
            if rule == "custom":
                if strategy is None:
                    raise ValueError("provide a custom strategy factory")
                values = custom_signals(strategy, history)
                for n in {offset + 1, (offset + len(history)) // 2, len(history) - 1}:
                    if custom_signals(strategy, history[:n]) != values[:n]:
                        raise ValueError("custom rule is not deterministic across prefixes")
                return values[offset:]
            if rule == "market":
                if not self.benchmark:
                    raise ValueError("market requires a separate benchmark CSV")
                ref = tuple(b for b in self.benchmark if b.day <= last)
                states = dict(zip((b.day for b in ref), signals(ref, "month"), strict=True))
                if any(b.day not in states for b in tape):
                    raise ValueError("benchmark missing a session")
                return [states[b.day] for b in tape]
            if rule not in RULES:
                raise ValueError(f"unknown rule {rule!r}")
            return signals(history, rule, self.anchored, indicators=self.indicators)[offset:]

        def one(rule, capital):
            states = ([0] * cfg.extra_delay + positions(rule))[: len(tape)]
            params = (tape, states, rule, cfg.fee_bp, capital, cfg.cash_rate)
            expected = replay(*params)
            if verify:
                from .lumibot_check import check

                check(self.symbol, *params, expected)
            return expected

        result = {}
        for name in rules:
            if name == "core":
                half = round(self.capital / 2)
                result[name] = combine(one("hold", half), one("month", self.capital - half))
            else:
                result[name] = one(name, self.capital)
        return result


def summarize(book, initial_base=None):
    if initial_base is None:
        initial_base = book.initial / 100
    marks = book.path
    values = [m.equity for m in marks]
    duration = (date.fromisoformat(marks[-1].day) - date.fromisoformat(marks[0].day)).days
    daily = [b / a - 1 for a, b in zip(values, values[1:])]
    volatility = statistics.stdev(daily) * math.sqrt(252) if len(daily) > 1 else 0
    ret = values[-1] / values[0] - 1
    cagr = (1 + ret) ** (365.2425 / duration) - 1 if duration >= 365 else None
    sr = statistics.mean(daily) * 252 / volatility if volatility and duration >= 365 else None
    peak, dd = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    return dict(
        terminal_base=round(initial_base * values[-1] / values[0], 2),
        min_base=round(initial_base * min(values) / values[0], 2),
        terminal_usd=values[-1] / 100,
        ret=ret,
        cagr=cagr,
        dd=dd,
        sr=sr,
        exposure=math.fsum(m.exposure / m.equity for m in marks[1:]) / len(daily),
        orders=len(book.fills),
        rounds=book.rounds,
        fee_usd=sum(f.fee for f in book.fills) / 100,
        dividend_usd=book.earned / 100,
        interest_usd=book.interest / 100,
    )
