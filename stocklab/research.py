"""Stable entry point for Python callers. No path or account dependencies."""

import math
import statistics
from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, localcontext

from .indicators import library_versions
from .ledger import Ledger, cents, combine, replay
from .market import Bar
from .rules import RULES, Factory, check_name, custom_signals, decision, signals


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


def select_rules(rules=None, *, custom=False, include_hold=True, strategies=None):
    extra = tuple(check_name(n) for n in (strategies or ()))
    if custom:
        extra = ("custom", *extra)
    if rules is None:
        rules = ("hold", "w75") if extra else ("hold", "w75", "ma200", "vol")
    names = tuple(rules)
    if names == ("all",):
        names = tuple(RULES)
    if not names or len(set(names)) != len(names):
        raise ValueError("select distinct rules")
    for name in names:
        if name not in RULES and name not in extra:
            raise ValueError(f"unknown or unavailable rule {name!r}")
    names += tuple(name for name in extra if name not in names)
    if include_hold and "hold" not in names:
        names = ("hold", *names)
    return names


def _custom_book(factory, rule, capital, cfg, history, tape, offset):
    """Supply the actual decision-time ledger, never next-session results."""
    agent = factory()
    if not callable(getattr(agent, "on_close", None)):
        raise ValueError(f"{rule} needs an on_close(bar) method")
    if hasattr(agent, "on_account") and not callable(agent.on_account):
        raise ValueError(f"{rule} needs a callable on_account(view)")
    account = Ledger(capital, tape[0].day, rule, cfg.fee_bp, cfg.cash_rate)
    raw = [decision(agent, b) for b in history[:offset]]
    views = [None] * offset
    states = []
    for i, bar in enumerate(tape):
        if i:
            account.execute(i, tape[i - 1], bar, states[-1])
        view = account.view()
        views.append(view)
        # Keep price indicators on the original series even under dividend stress.
        raw.append(decision(agent, history[offset + i], view))
        states.append(raw[offset + i - cfg.extra_delay] if i >= cfg.extra_delay else 0)
    for n in sorted({offset + 1, (offset + len(history)) // 2, len(history) - 1}):
        check = custom_signals(factory, history[:n], views)
        # 1 and 1.0 compare equal in Python but have different execution semantics.
        if any(type(a) is not type(b) or a != b for a, b in zip(check, raw[:n], strict=True)):
            raise ValueError(f"{rule} is not deterministic across prefixes")
    return states, account.verify()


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
        strategies: dict[str, Factory] | None = None,
        verify=False,
    ):
        """Compute independent books. Start is an observation, not an execution."""
        rules = select_rules(
            rules, custom=strategy is not None, include_hold=include_hold, strategies=strategies
        )
        factories = dict(strategies or {})
        if strategy is not None:
            factories["custom"] = strategy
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
            if rule in factories:
                states, expected = _custom_book(
                    factories[rule], rule, capital, cfg, history, tape, offset
                )
            else:
                states = ([0] * cfg.extra_delay + positions(rule))[: len(tape)]
                expected = replay(tape, states, rule, cfg.fee_bp, capital, cfg.cash_rate)
            if verify:
                from .lumibot_check import check

                check(self.symbol, tape, states, rule, cfg.fee_bp, capital, cfg.cash_rate, expected)
            return expected

        result = {}
        for name in rules:
            if name == "core":
                half = round(self.capital / 2)
                result[name] = combine(one("hold", half), one("month", self.capital - half))
            else:
                result[name] = one(name, self.capital)
        return result


def annual_return(initial, terminal, days):
    """Convert the exact ratio of integer balances to float only after exponentiation.

    The system pow implementation can differ by one ulp between platforms. Keep
    the decimal context independent from caller settings for reproducible exports.
    """
    if days < 365:
        return None
    with localcontext(Context(prec=40)):
        ratio = Decimal(terminal) / Decimal(initial)
        return float(ratio ** (Decimal("365.2425") / days) - 1)


def summarize(book, initial_base=None):
    if initial_base is None:
        initial_base = book.initial / 100
    marks = book.path
    values = [m.equity for m in marks]
    duration = (date.fromisoformat(marks[-1].day) - date.fromisoformat(marks[0].day)).days
    # A sub-cent mark can round to zero. A recovery from zero has no finite return.
    daily = [b / a - 1 for a, b in zip(values, values[1:]) if a]
    volatility = statistics.stdev(daily) * math.sqrt(252) if len(daily) > 1 else 0
    ret = values[-1] / values[0] - 1
    cagr = annual_return(values[0], values[-1], duration)
    sr = (
        statistics.mean(daily) * 252 / volatility
        if volatility and duration >= 365 and len(daily) == len(marks) - 1
        else None
    )
    peak, peak_i = marks[0], 0
    dd, dd_start, dd_end, underwater = 0.0, None, None, 0
    for i, m in enumerate(marks):
        if m.equity >= peak.equity:
            peak, peak_i = m, i
        else:
            underwater = max(underwater, i - peak_i)
            if (drop := m.equity / peak.equity - 1) < dd:
                dd, dd_start, dd_end = drop, peak.day, m.day
    cycles = book.cycles
    closed = [c.pnl for c in cycles if c.closed]
    active = [c for c in cycles if not c.closed]
    gross = sum(abs(f.net + f.fee) for f in book.fills)
    mean_equity = statistics.mean(values)
    return dict(
        terminal_base=round(initial_base * values[-1] / values[0], 2),
        min_base=round(initial_base * min(values) / values[0], 2),
        terminal_usd=values[-1] / 100,
        ret=ret,
        cagr=cagr,
        dd=dd,
        dd_start=dd_start,
        dd_end=dd_end,
        longest_underwater_sessions=underwater,
        sr=sr,
        exposure=math.fsum(m.exposure / m.equity if m.equity else 0 for m in marks[1:])
        / (len(marks) - 1),
        turnover=gross / mean_equity,
        orders=len(book.fills),
        rounds=book.rounds,
        closed_wins=sum(v > 0 for v in closed),
        closed_losses=sum(v < 0 for v in closed),
        closed_pnl_usd=sum(closed) / 100,
        open_cycles=len(active),
        open_losses=sum(c.pnl < 0 for c in active),
        open_pnl_usd=sum(c.pnl for c in active) / 100,
        end_shares=marks[-1].shares,
        fee_usd=sum(f.fee for f in book.fills) / 100,
        dividend_usd=book.earned / 100,
        interest_usd=book.interest / 100,
    )
