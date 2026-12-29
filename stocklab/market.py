"""Strict single-symbol CSV input and point-in-time total-return levels."""

import csv
import calendar as month_calendar
import math
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

FIELDS = "Symbol Date Open High Low Close Volume Split Dividend PayDate".split()
EXCHANGES = ("NYSE", "NASDAQ")


class Bar(NamedTuple):
    day: str
    op: float
    high: float
    low: float
    close: float
    volume: int
    split: int
    dividend: float
    pay: str
    month_end: bool
    tr: float
    lag: int


def iso(value: str) -> str:
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("expected an ISO date YYYY-MM-DD")
    return value


def read_calendar(path: Path) -> frozenset[str]:
    """Read an independent trading calendar or a reference CSV with a Date column."""
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if (reader.fieldnames or []).count("Date") != 1:
            raise ValueError("calendar requires a Date column")
        dates = [iso(row["Date"] or "") for row in reader]
    if not dates or dates != sorted(set(dates)):
        raise ValueError("calendar dates must be nonempty, unique and increasing")
    return frozenset(dates)


@lru_cache(maxsize=32)
def exchange_days(exchange, start, end):
    """Get inclusive session labels without converting UTC labels to local time."""
    if exchange not in EXCHANGES:
        raise ValueError("exchange must be NYSE or NASDAQ")
    try:
        import pandas_market_calendars as mcal
    except ImportError as exc:
        raise RuntimeError(
            'exchange calendars require python -m pip install ".[research]"'
        ) from exc
    days = mcal.get_calendar(exchange).valid_days(start_date=start, end_date=end)
    return frozenset(days.strftime("%Y-%m-%d"))


def read_market(
    path: Path, anchor: float | None = None, *, calendar=None, exchange=None, allow_single=False
) -> tuple[str, tuple[Bar, ...]]:
    """Take the preceding close as the optional December month-end anchor."""
    if anchor is not None and (not math.isfinite(anchor) or anchor <= 0):
        raise ValueError("anchor must be a positive finite price")
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != FIELDS:
            raise ValueError("CSV header must be " + ",".join(FIELDS))
        records = list(reader)
    if allow_single and not records:
        raise ValueError("empty price fragment")
    if not allow_single and len(records) < 2:
        raise ValueError("at least two sessions are required")
    symbol = records[0]["Symbol"]
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", symbol or ""):
        raise ValueError("invalid symbol")
    bars = []
    prior = anchor
    tr = 100.0
    for line, row in enumerate(records, 2):
        try:
            if None in row or None in row.values() or row["Symbol"] != symbol:
                raise ValueError("missing field, extra field or mixed symbols")
            day = iso(row["Date"])
            if bars and day <= bars[-1].day:
                raise ValueError("dates must be unique and increasing")
            op, high, low, close, div = (
                float(row[k]) for k in ("Open", "High", "Low", "Close", "Dividend")
            )
            volume, split = int(row["Volume"]), int(row["Split"])
            pay = row["PayDate"]
            if not all(math.isfinite(x) for x in (op, high, low, close, div)):
                raise ValueError("non-finite price or dividend")
            if not 0 < low <= min(op, close) <= max(op, close) <= high:
                raise ValueError("inconsistent OHLC")
            if volume < 0 or split < 1 or div < 0:
                raise ValueError("invalid volume, split or dividend")
            if bool(div) != bool(pay) or (pay and iso(pay) < day):
                raise ValueError("a dividend needs a valid payment date on or after the ex-date")
            if prior is not None:
                tr *= split * (close + div) / prior
            if not math.isfinite(tr) or tr <= 0:
                raise ValueError("invalid total-return level")
            # A subsequent session confirms the prior month's boundary. Never label
            # the last row a month end merely because the file stopped there.
            if bars and day[:7] != bars[-1].day[:7]:
                bars[-1] = bars[-1]._replace(month_end=True)
            lag = 1 if day >= "2024-05-28" else (2 if day >= "2017-09-05" else 3)
            bars.append(Bar(day, op, high, low, close, volume, split, div, pay, False, tr, lag))
            prior = close
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"CSV row {line}: {exc}") from exc
    if exchange is not None:
        if calendar is not None:
            raise ValueError("choose either calendar or exchange")
        calendar = exchange_days(exchange, bars[0].day, month_limit(bars[-1].day))
    if calendar is not None:
        expected = {d for d in calendar if bars[0].day <= d <= bars[-1].day}
        actual = {b.day for b in bars}
        if missing := expected - actual:
            raise ValueError(f"{symbol}: missing session {min(missing)} ({len(missing)} missing)")
        if extra := actual - expected:
            raise ValueError(f"{symbol}: session outside calendar {min(extra)}")
        last = bars[-1].day
        limit = month_limit(last)
        if (exchange or max(calendar) >= limit) and not any(last < d <= limit for d in calendar):
            bars[-1] = bars[-1]._replace(month_end=True)
    return symbol, tuple(bars)


def month_limit(day):
    d = date.fromisoformat(day)
    return d.replace(day=month_calendar.monthrange(d.year, d.month)[1]).isoformat()


def windows(bars, months, start=None, end=None):
    """Yield overlapping (start, end) close dates, with no partial last month."""
    if months <= 0:
        raise ValueError("months must be positive")
    ends = [
        b.day
        for b in bars
        if b.month_end and (not start or b.day >= start) and (not end or b.day <= end)
    ]
    for a, b in zip(ends, ends[months:]):
        left, right = date.fromisoformat(a), date.fromisoformat(b)
        if (right.year - left.year) * 12 + right.month - left.month != months:
            raise ValueError("one or more calendar months are missing")
        yield a, b
