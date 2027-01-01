"""Optional historical execution at the first observed open after SIP publication."""

from bisect import bisect_left
import csv
from datetime import datetime, timedelta
from decimal import Decimal

from stocklab.ledger import cents
from market_timing import SIP_LAG
from minute_feed import _sessions
from minute_store import PeriodError


class SIPSchedule:
    """Map each close to an observed open. All timestamps are New York local.

    Intraday session times plus this lag cannot cross a DST change. Holidays,
    shortened days, gaps and overnight periods are handled by the observed tape.
    """

    def __init__(self, labels, minutes):
        opens = [datetime.fromisoformat(label) for label in labels]
        sessions = _sessions(opens[0].date(), opens[-1].date())
        interval = timedelta(minutes=minutes)
        self.closes = []
        self.available = []
        self.destinations = []
        self.visible = [-1] * len(opens)
        for i, start in enumerate(opens):
            bounds = sessions.get(start.date())
            if not bounds or not bounds[0].replace(tzinfo=None) <= start < bounds[1].replace(
                tzinfo=None
            ):
                raise PeriodError("SIP 情景包含常规时段外的 K 线，无法确认收盘时间。")
            close = min(start + interval, bounds[1].replace(tzinfo=None))
            available = close + SIP_LAG
            destination = bisect_left(opens, available, lo=i + 1)
            self.closes.append(close)
            self.available.append(available)
            self.destinations.append(destination)
            if destination < len(opens):
                self.visible[destination] = i

    def instructions(self, states):
        """Only the last actionable instruction at an open survives, except tranches."""
        chosen = [-1] * len(states)
        count = [0] * len(states)
        for i, (target, destination) in enumerate(zip(states, self.destinations, strict=True)):
            if target and destination < len(states):
                chosen[destination] = i
                count[destination] += 1
        return chosen, count

    def write(self, folder, labels):
        with (folder / "execution.csv").open("x", newline="", encoding="utf-8-sig") as out:
            writer = csv.writer(out)
            writer.writerow(["bar_start", "bar_close", "sip_available", "first_eligible_open"])
            for i, label in enumerate(labels):
                j = self.destinations[i]
                writer.writerow(
                    [
                        label,
                        self.closes[i].isoformat(" "),
                        self.available[i].isoformat(" "),
                        labels[j] if j < len(labels) else "",
                    ]
                )


def known_equity(mark, price):
    """Value actual holdings with the last published close, before today's split."""
    return mark.equity - mark.exposure + cents(Decimal(str(price)) * mark.shares)
