"""Long-only, whole-share accounting. Integer money fields are USD cents."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from math import floor
from typing import NamedTuple

from .market import Bar


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def quote(n, price, bp):
    gross = cents(Decimal(str(price)) * n)
    return gross, (gross * bp + 5000) // 10000


def afford(cash, price, bp):
    n = int(Decimal(cash) / (Decimal(str(price)) * 100))
    while n and sum(quote(n, price, bp)) > cash:
        n -= 1
    return n


class Mark(NamedTuple):
    day: str
    equity: int
    cash: int
    locked: int
    pending_div: int
    shares: int
    exposure: int


class Fill(NamedTuple):
    signal: str
    day: str
    units: int
    price: float
    fee: int
    net: int
    leg: str


class Cycle(NamedTuple):
    """Flat-to-flat or still open. Net includes fees. All money is USD cents."""

    leg: str
    opened: str
    closed: str
    shares: int
    net: int
    fees: int
    dividend: int
    exposure: int
    pnl: int


class AccountView(NamedTuple):
    """Immutable state at a single decision close. All amounts except price are cents."""

    initial: int
    mark: Mark
    fill: Fill | None
    open_cycle: Cycle | None
    rounds: int
    fee_bp: int


@dataclass
class Ledger:
    initial: int
    start: str
    leg: str
    bp: int
    cash_rate: int = 0
    shares: int = 0
    earned: int = 0
    paid: int = 0
    interest: int = 0
    steps: int = 0
    rounds: int = 0
    sales: dict[int, int] = field(default_factory=dict)
    outstanding: dict[str, int] = field(default_factory=dict)
    path: list[Mark] = field(default_factory=list)
    fills: list[Fill] = field(default_factory=list)
    _closed: list[Cycle] = field(default_factory=list, init=False, repr=False)
    _opened: str = field(default="", init=False, repr=False)
    _net: int = field(default=0, init=False, repr=False)
    _fees: int = field(default=0, init=False, repr=False)
    _dividend: int = field(default=0, init=False, repr=False)
    _combined: tuple[Cycle, ...] | None = field(default=None, init=False, repr=False)

    def __post_init__(self):
        self.cash = self.initial
        self.path.append(Mark(self.start, self.cash, self.cash, 0, 0, 0, 0))

    def _cycle(self, closed, exposure):
        return Cycle(
            self.leg,
            self._opened,
            closed,
            self.shares,
            self._net,
            self._fees,
            self._dividend,
            exposure,
            self._net + self._dividend + exposure,
        )

    def view(self):
        mark = self.path[-1]
        fill = self.fills[-1] if self.fills and self.fills[-1].day == mark.day else None
        active = self._cycle("", mark.exposure) if self._opened else None
        return AccountView(self.initial, mark, fill, active, self.rounds, self.bp)

    @property
    def cycles(self):
        if self._combined is not None:
            return self._combined
        current = (self._cycle("", self.path[-1].exposure),) if self._opened else ()
        return (*self._closed, *current)

    def advance(self, i, b: Bar):
        credit = 0
        if self.cash_rate and self.cash:
            days = (date.fromisoformat(b.day) - date.fromisoformat(self.path[-1].day)).days
            credit = floor(self.cash * ((1 + self.cash_rate / 100) ** (days / 365.2425) - 1) + 0.5)
            self.interest += credit
            self.cash += credit
        self.cash += self.sales.pop(i, 0)
        self.shares *= b.split
        if b.dividend and self.shares:
            div = cents(Decimal(str(b.dividend)) * self.shares)
            self.earned += div
            self._dividend += div
            self.outstanding[b.pay] = self.outstanding.get(b.pay, 0) + div
        for pay in list(self.outstanding):
            if pay <= b.day:
                payment = self.outstanding.pop(pay)
                self.paid += payment
                self.cash += payment
                credit += payment
        return credit

    def size(self, state, prior, b, *, sizing_equity=None):
        """The last known close caps new shares. Opening prices may only reduce them.

        A delayed quote caller must also value the existing shares at that
        known close when sizing a target. The actual marked path stays intact.
        """
        if state == 0:
            return 0
        before = self.path[-1]
        available = self.cash
        if self.leg == "stage":
            if self.steps >= 12:
                return 0
            self.steps += 1
            budget = self.initial * self.steps // 12 + sum(x.net for x in self.fills)
            available = min(available, budget)
            cap = afford(min(before.cash, budget), prior.close, self.bp) * b.split
        elif type(state) is int:
            if state < 0:
                return -self.shares
            if self.shares:
                return 0
            cap = afford(before.cash, prior.close, self.bp) * b.split
        else:
            equity = before.equity if sizing_equity is None else sizing_equity
            ideal = Decimal(equity) * Decimal(str(state)) / (100 * Decimal(str(prior.close)))
            diff = int(ideal.quantize(Decimal(1), rounding=ROUND_HALF_UP)) - before.shares
            if diff <= 0:
                return diff * b.split
            cap = min(diff, afford(before.cash, prior.close, self.bp)) * b.split
        return min(cap, afford(available, b.op, self.bp))

    def trade(self, i, b, qty, price, fee):
        gross, expected = quote(abs(qty), price, self.bp)
        if not qty or abs(price - b.op) >= 1e-7 or expected != fee:
            raise ArithmeticError(f"{b.day}: inconsistent fill or fee")
        net = (-gross if qty > 0 else gross) - fee
        if qty > 0:
            self.cash += net
        else:
            self.sales[i + b.lag] = self.sales.get(i + b.lag, 0) + net
        self.shares += qty
        if self.cash < 0 or self.shares < 0:
            raise ArithmeticError(f"{b.day}: leverage or short position")
        if not self._opened:
            self._opened = b.day
        self._net += net
        self._fees += fee
        if self.shares == 0:
            self._closed.append(self._cycle(b.day, 0))
            self._opened = ""
            self._net = self._fees = self._dividend = 0
            self.rounds += 1
        self.fills.append(Fill(self.path[-1].day, b.day, qty, price, fee, net, self.leg))

    def mark(self, b):
        mv = cents(Decimal(str(b.close)) * self.shares)
        locked, due = sum(self.sales.values()), sum(self.outstanding.values())
        self.path.append(
            Mark(b.day, self.cash + locked + due + mv, self.cash, locked, due, self.shares, mv)
        )

    def execute(self, i, prior, bar, state):
        """Run one session with an instruction already fixed before the open."""
        self.advance(i, bar)
        qty = self.size(state, prior, bar)
        if qty:
            self.trade(i, bar, qty, bar.op, quote(abs(qty), bar.op, self.bp)[1])
        self.mark(bar)

    def verify(self):
        expected = (
            self.initial
            + self.interest
            + self.earned
            + sum(f.net for f in self.fills)
            + self.path[-1].exposure
        )
        if self.path[-1].equity != expected or self.earned != self.paid + self.path[-1].pending_div:
            raise ArithmeticError("cash flows do not reconcile")
        cycles = self.cycles
        if (
            self.initial + self.interest + sum(c.pnl for c in cycles) != expected
            or sum(c.shares for c in cycles) != self.path[-1].shares
            or sum(bool(c.closed) for c in cycles) != self.rounds
            or sum(c.dividend for c in cycles) != self.earned
            or sum(c.fees for c in cycles) != sum(f.fee for f in self.fills)
        ):
            raise ArithmeticError("open and closed cycles do not reconcile")
        for m in self.path:
            if (
                min(m.cash, m.locked, m.pending_div, m.shares) < 0
                or m.equity != m.cash + m.locked + m.pending_div + m.exposure
            ):
                raise ArithmeticError(f"ledger mismatch on {m.day}")
        return self


def combine(a, b):
    """Two independent legs on the same security, with no cash transfers."""
    result = Ledger(a.initial + b.initial, a.start, "core", a.bp)
    for name in ("interest", "earned", "paid", "rounds"):
        setattr(result, name, getattr(a, name) + getattr(b, name))
    result.path = []
    for x, y in zip(a.path, b.path, strict=True):
        if x.day != y.day:
            raise ValueError("leg dates differ")
        result.path.append(Mark(x.day, *(i + j for i, j in zip(x[1:], y[1:], strict=True))))
    result.fills = sorted(a.fills + b.fills, key=lambda f: f.day)
    result._combined = tuple(sorted(a.cycles + b.cycles, key=lambda c: c.opened))
    result.shares, result.cash = result.path[-1].shares, result.path[-1].cash
    return result.verify()


def replay(rows, states, rule, bp, capital, rate):
    account = Ledger(capital, rows[0].day, rule, bp, rate)
    for i, bar in enumerate(rows[1:], 1):
        account.execute(i, rows[i - 1], bar, states[i - 1])
    return account.verify()
