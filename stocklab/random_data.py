"""Deterministic fictional random-walk data; no network dependency."""
import csv
from datetime import date, timedelta
from decimal import Decimal, localcontext
import io
from pathlib import Path
import random
import re

from .market import FIELDS

PREFIX = "RANDMU"
DEFAULT_START = "2021-01-04"
DEFAULT_END = "2024-12-31"
DEFAULT_SEED = 42
FORMAT = re.compile(r"RANDMU([0-9]+(?:\.[0-9]+)?)D([0-9]+(?:\.[0-9]+)?)")


def parse(symbol):
    """Return upper and lower bounds as percentages (e.g. 2, 1)."""
    if not isinstance(symbol, str):
        raise ValueError("random symbol must be RANDMUxDy")
    symbol = symbol.strip().upper()
    match = FORMAT.fullmatch(symbol) if len(symbol) <= 15 else None
    if not match:
        raise ValueError("random symbol must be RANDMUxDy, e.g. RANDMU2D1 (max 15 characters)")
    up, down = map(Decimal, match.groups())
    if not 0 <= up <= 100 or not 0 <= down < 100:
        raise ValueError("up must be 0..100%; down must be 0..<100%")
    return up, down


def rows(symbol, start=DEFAULT_START, end=DEFAULT_END, seed=DEFAULT_SEED):
    """First session closes at 100. Following close = prior close * (1 + U).

    U is IID uniform on [-down/100, up/100]. Monday-Friday are fictional
    sessions, not an exchange calendar. Open = previous close; high/low are
    endpoint extremes, volume is a constant placeholder, no corporate actions.
    """
    up, down = parse(symbol)
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    begin, finish = date.fromisoformat(start), date.fromisoformat(end)
    if begin.isoformat() != start or finish.isoformat() != end:
        raise ValueError("dates must use YYYY-MM-DD")
    if not begin <= finish or (finish - begin).days > 36525:
        raise ValueError("choose an increasing interval of at most 100 years")
    rng = random.Random(seed)
    result = []
    with localcontext() as ctx:
        ctx.prec = 28
        px = Decimal(100)
        for offset in range((finish-begin).days + 1):
            day = begin + timedelta(days=offset)
            if day.weekday() >= 5:
                continue
            op = px
            if result:
                r = (Decimal(str(rng.random())) * (up + down) - down) / 100
                px = op * (1 + r)
            # The existing cents ledger and plots must be able to represent the
            # path. Reject extreme paths rather than clipping the random return.
            if not Decimal("0.000001") <= px <= Decimal("1000000000000000"):
                raise ValueError("random price outside 0.000001..1e15; use smaller bounds or a shorter interval")
            result.append((symbol.strip().upper(), day.isoformat(), op, max(op,px),
                           min(op,px), px, 100000, 1, 0, ""))
            if len(result) > 30000:
                raise ValueError("random dataset exceeds 30,000 sessions")
    if len(result) < 2:
        raise ValueError("random dataset needs at least two weekday sessions")
    return result


def text(records, symbol=None):
    """Serialize to the native, unadjusted OHLCV CSV contract."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    for r in records:
        writer.writerow((symbol or r[0], *r[1:]))
    return buf.getvalue()


def export(directory: Path, symbol, start=DEFAULT_START, end=DEFAULT_END, seed=DEFAULT_SEED):
    # Validate/generate before making a directory. The baseline is independent.
    records = rows(symbol,start,end,seed)
    reference = rows("RANDMU1D1",start,end,seed+1)
    directory.mkdir(parents=True,exist_ok=False)
    (directory / (records[0][0] + ".csv")).write_text(text(records),encoding="utf-8")
    (directory / "RANDINDEX.csv").write_text(text(reference, "RANDINDEX"),encoding="utf-8")
