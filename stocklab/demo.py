"""Generate deterministic, entirely fictional OHLC series for offline tests."""

import csv
from datetime import date, timedelta
from math import exp, sin, cos
from pathlib import Path

from .market import FIELDS

# Weekday exchange closures for the fixed example. Not a general calendar.
CLOSED = set(
    """
2021-01-01 2021-01-18 2021-02-15 2021-04-02 2021-05-31 2021-07-05 2021-09-06 2021-11-25 2021-12-24
2022-01-17 2022-02-21 2022-04-15 2022-05-30 2022-06-20 2022-07-04 2022-09-05 2022-11-24 2022-12-26
2023-01-02 2023-01-16 2023-02-20 2023-04-07 2023-05-29 2023-06-19 2023-07-04 2023-09-04 2023-11-23 2023-12-25
2024-01-01 2024-01-15 2024-02-19 2024-03-29 2024-05-27 2024-06-19 2024-07-04 2024-09-02 2024-11-28 2024-12-25
""".split()
)


def generate(directory: Path, *, extra=False):
    directory.mkdir(parents=True, exist_ok=False)
    series = [("DEMO", 0.0), ("INDEX", 1.8)]
    if extra:
        series.extend([("DEMO2", 2.5), ("DEMO3", 4.2)])
    for symbol, phase in series:
        with (directory / f"{symbol}.csv").open("x", newline="", encoding="utf-8") as f:
            out = csv.writer(f)
            out.writerow(FIELDS)
            day, last, i = date(2021, 1, 4), 100.0, 0
            while day <= date(2024, 12, 31):
                today = day.isoformat()
                day += timedelta(days=1)
                if today in CLOSED or date.fromisoformat(today).weekday() >= 5:
                    continue
                split = 2 if symbol == "DEMO" and today == "2023-05-15" else 1
                pay = "2024-03-28" if today == "2024-03-14" else ""
                dividend = 0.75 if pay else 0.0
                op = round(last / split * (1 + 0.006 * sin(i * 0.87 + phase)) - dividend, 2)
                drift = 0.00035 + 0.007 * cos(i / 29 + phase) + 0.017 * sin(i * 0.47 + phase)
                close = round(op * exp(drift), 2)
                out.writerow(
                    [
                        symbol,
                        today,
                        op,
                        round(max(op, close) + 0.34, 2),
                        round(min(op, close) - 0.29, 2),
                        close,
                        100000 + i,
                        split,
                        dividend,
                        pay,
                    ]
                )
                last = close
                i += 1
