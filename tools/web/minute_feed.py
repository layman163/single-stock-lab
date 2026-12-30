"""Alpaca US intraday bars, restricted to the regular NYSE session."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
import re

import alpaca_feed as alpaca
from alpaca_feed import AlpacaError
from market_timing import sip_cutoff


@lru_cache(maxsize=32)
def _sessions(first, final):
    import pandas_market_calendars as calendars

    schedule = calendars.get_calendar("NYSE").schedule(start_date=first, end_date=final)
    return {
        day.date(): (
            opening.to_pydatetime().astimezone(alpaca._NY),
            closing.to_pydatetime().astimezone(alpaca._NY),
        )
        for day, opening, closing in schedule[["market_open", "market_close"]].itertuples(name=None)
    }


def _read(symbol, first, final, credentials, feed, minutes, include_activity):
    # Delay is elapsed time, even across a DST transition.
    now = alpaca._now().astimezone(timezone.utc)
    cutoff = sip_cutoff(now) if feed == "sip" else now
    final = min(final, cutoff.astimezone(alpaca._NY).date())
    if final < first:
        raise AlpacaError("empty")
    sessions = _sessions(first, final)
    if not sessions:
        raise AlpacaError("empty")
    begin = sessions[min(sessions)][0]
    end = min(sessions[max(sessions)][1], cutoff)
    if begin >= end:
        raise AlpacaError("empty")

    # Native 1Hour bars begin on the clock hour. Group native 30Min bars
    # ourselves so the first bin begins at 09:30 and the last stops at the bell.
    native = 30 if minutes == 60 else minutes
    step = timedelta(minutes=native)
    size = timedelta(minutes=minutes)
    # The end parameter is inclusive. Exclude a new bar opening on the
    # boundary without delaying eligibility of the bar that just closed.
    params = dict(
        start=alpaca._utc(begin),
        end=alpaca._utc(end - timedelta(seconds=1)),
        feed=feed,
        timeframe=f"{native}Min",
        adjustment="raw",
        limit=10000,
        sort="asc",
        currency="USD",
        asof="-",
    )
    rows = []
    previous = None
    for page in alpaca._pages(f"/v2/stocks/{symbol}/bars", params, credentials):
        if page["symbol"] != symbol:
            raise AlpacaError("data")
        items = page["bars"]
        if items is None:
            continue
        if not isinstance(items, list):
            raise AlpacaError("data")
        for item in items:
            raw = datetime.fromisoformat(item["t"])
            if raw.tzinfo is None:
                raise AlpacaError("data")
            stamp = raw.astimezone(alpaca._NY)
            bounds = sessions.get(stamp.date())
            if not bounds:
                continue
            opening, closing = bounds
            if not opening <= stamp < closing:
                continue
            if (stamp - opening) % step or (previous is not None and stamp <= previous):
                raise AlpacaError("data")
            previous = stamp
            slot = opening + ((stamp - opening) // size) * size
            if min(slot + size, closing) > cutoff:
                continue
            op, high, low, close, volume = (alpaca._number(item[key]) for key in "ohlcv")
            if not low <= min(op, close) <= max(op, close) <= high or int(volume) != volume:
                raise AlpacaError("data")
            label = slot.isoformat(sep=" ", timespec="minutes")[:16]
            details = [alpaca.activity(item)] if include_activity else []
            # Some symbols have no eligible trades in a half-hour. Keep actual
            # observations in their own bins, without filling gaps or crossing days.
            if rows and label == rows[-1][0]:
                _, initial, peak, trough, _, count = rows[-1][:6]
                if include_activity:
                    old_n, old_vw = rows[-1][6]
                    n, vw = details[0]
                    # Do not silently treat a missing constituent as zero.
                    details[0] = [
                        old_n + n if old_n is not None and n is not None else None,
                        (old_vw * count + vw * int(volume)) / (count + int(volume))
                        if old_vw is not None and vw is not None else None,
                    ]
                rows[-1] = (
                    label,
                    initial,
                    max(peak, high),
                    min(trough, low),
                    close,
                    count + int(volume),
                    *details,
                )
            else:
                rows.append((label, op, high, low, close, int(volume), *details))
    if not rows:
        raise AlpacaError("empty")
    return rows


def load(symbol, start, last, credentials, feed, minutes, *, include_activity=False):
    """Regular-session OHLCV with optional [trade count, VWAP] for the web table."""
    alpaca._check_credentials(credentials)
    if (
        not isinstance(symbol, str)
        or not re.fullmatch(r"[A-Z][A-Z0-9]{0,8}(?:\.[A-Z])?", symbol)
        or feed not in ("sip", "iex")
        or type(minutes) is not int
        or minutes not in (1, 5, 15, 30, 60)
    ):
        raise AlpacaError("data")
    try:
        return _read(
            symbol, alpaca._date(start), alpaca._date(last), credentials, feed, minutes,
            include_activity,
        )
    except AlpacaError:
        raise
    except (ArithmeticError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise AlpacaError("data") from None
