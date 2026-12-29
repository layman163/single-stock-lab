"""Exchange-local bar ends for the monitor, independent of the host time zone.

A scheduled check is a chance to fetch data, never evidence that a trade or
a bar exists. The data provider still has to return a completed observation.
"""

from bisect import bisect_left, bisect_right
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo


from market_timing import BUFFER_SECONDS

_ZONES = {"USD": "America/New_York", "CNY": "Asia/Shanghai", "HKD": "Asia/Hong_Kong"}
_HOURS = {
    "USD": ((time(9, 30), time(16)),),
    "CNY": ((time(9, 30), time(11, 30)), (time(13), time(15))),
    "HKD": ((time(9, 30), time(12)), (time(13), time(16))),
}
_MINUTES = {"1Min": 1, "5Min": 5, "15Min": 15, "30Min": 30, "1Hour": 60}


def zone(currency):
    return ZoneInfo(_ZONES[currency])


def regular_hours(currency):
    periods = _HOURS[currency]
    return periods[0][0].strftime("%H:%M"), periods[-1][1].strftime("%H:%M")


@lru_cache(maxsize=24)
def _year(currency, year):
    """Cache the actual daily trading segments by year, including shortened days."""
    first, last = date(year, 1, 1), date(year, 12, 31)
    tz = zone(currency)
    try:
        if currency == "HKD":
            # Use the same early-close calendar as asia_minutes.
            import exchange_calendars as calendars

            schedule = calendars.get_calendar("XHKG", start=first, end=last).schedule
            opening, closing = "open", "close"
        else:
            import pandas_market_calendars as calendars

            cal = calendars.get_calendar("NYSE" if currency == "USD" else "SSE")
            # The package extrapolates Chinese holidays after the last published
            # calendar. Do not silently exclude real sessions on predicted holidays.
            if currency == "CNY" and year > max(h.year for h in cal.adhoc_holidays):
                return None
            schedule = cal.schedule(first, last)
            opening, closing = "market_open", "market_close"

        def clock(stamp):
            return stamp.to_pydatetime().astimezone(tz).time()

        sessions = {}
        for day, row in schedule.to_dict("index").items():
            start, finish = clock(row[opening]), clock(row[closing])
            if "break_start" in row and row["break_start"] < row["break_end"] < row[closing]:
                periods = ((start, clock(row["break_start"])), (clock(row["break_end"]), finish))
            else:
                periods = ((start, finish),)
            sessions[day.date()] = periods
        return sessions or None
    except (ImportError, ValueError, OverflowError, KeyError, AttributeError, TypeError):
        # Weekday polling is safer than simulating a market closure.
        return None


def session_hours(currency, day):
    """Tuple of (opening, closing) local time pairs. Empty on non-trading days."""
    calendar = _year(currency, day.year)
    if calendar is None:
        return _HOURS[currency] if day.weekday() < 5 else ()
    return calendar.get(day, ())


def calendar_note(currency, day):
    if _year(currency, day.year) is None:
        return f"{day.year} 年交易日历不完整，按工作日常规时段检查，仅以实际收盘行情判断信号。"
    return ""


@lru_cache(maxsize=96)
def _close_times(currency, timeframe, periods):
    if not periods:
        return ()
    if timeframe == "1Day":
        return (periods[-1][1],)
    minutes = _MINUTES[timeframe]
    result = []
    for opening, closing in periods:
        start = opening.hour * 60 + opening.minute
        stop = closing.hour * 60 + closing.minute
        for i in range(start, stop, minutes):
            if currency == "CNY" and minutes == 1 and i == 14 * 60 + 57:
                # The provider emits a single closing-auction bar at 15:00.
                result.append(closing)
                break
            result.append(time(*divmod(min(i + minutes, stop), 60)))
    return tuple(result)


def session_closes(currency, timeframe, day):
    """All inclusive K-line close times for this local trading date."""
    tz = zone(currency)
    clocks = _close_times(currency, timeframe, session_hours(currency, day))
    return tuple(datetime.combine(day, t, tz) for t in clocks)


def _clock(value):
    parsed = time.fromisoformat(value)
    if parsed.strftime("%H:%M") != value:
        raise ValueError("交易时段请使用 HH:MM 格式。")
    return parsed


def next_check(currency, timeframe, now, delay, begin, finish, start_date="", end_date=""):
    """First UTC check strictly after now, or None if the window has no more closes.

    Both time and date bounds apply to the exchange-local close. Delayed
    publication may therefore put a check *after* the end of the time window.
    """
    tz = zone(currency)
    if now.utcoffset() is None:
        raise ValueError("检查时间必须包含时区。")
    if type(delay) is not int or delay < 0:
        raise ValueError("行情延迟必须为非负整数分钟。")
    if timeframe not in _MINUTES and timeframe != "1Day":
        raise ValueError("K 线周期无效。")
    lo, hi = (_clock(begin) if begin else time.min), (_clock(finish) if finish else time.max)
    if lo > hi:
        raise ValueError("结束时刻不能早于开始时刻。")
    lag = timedelta(minutes=delay, seconds=BUFFER_SECONDS)
    cutoff = (now.astimezone(timezone.utc) - lag).astimezone(tz)
    first = max(cutoff.date(), date.fromisoformat(start_date) if start_date else date.min)
    last = date.fromisoformat(end_date) if end_date else date.max
    # A window might match only a half-day close. Search through multiple
    # annual cycles without an unbounded loop for a permanently impossible slot.
    horizon = min(last.toordinal(), first.toordinal() + 3 * 366)
    for ordinal in range(first.toordinal(), horizon + 1):
        day = date.fromordinal(ordinal)
        clocks = _close_times(currency, timeframe, session_hours(currency, day))
        index = bisect_left(clocks, lo)
        if day == cutoff.date():
            index = max(index, bisect_right(clocks, cutoff.time()))
        if index < len(clocks) and clocks[index] <= hi:
            close = datetime.combine(day, clocks[index], tz)
            return close.astimezone(timezone.utc) + lag
    return None
