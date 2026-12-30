"""Completed intraday sessions; the day, instrument, provider and granularity form the key."""

from contextlib import closing
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from pathlib import Path
import json
import sqlite3
from threading import Lock

import alpaca_local
import alpaca_feed
import minute_feed


DB_PATH = Path(__file__).resolve().parents[2] / "cache" / "intraday" / "bars.sqlite3"
LOCK = Lock()
PERIODS = {"1Min": 1, "5Min": 5, "15Min": 15, "30Min": 30, "1Hour": 60}
LABELS = {**{k: f"{n} 分钟" for k, n in PERIODS.items()}, "1Hour": "1 小时", "1Day": "日线"}


class PeriodError(ValueError):
    pass


def _validated(rows, permitted):
    previous = ""
    for row in rows:
        stamp, op, high, low, close, vol = row[:6]
        if (
            stamp <= previous
            or stamp[:10] not in permitted
            or len(stamp) != 16
            or not 0 < low <= min(op, close) <= max(op, close) <= high
            or any(not v.is_finite() for v in (op, high, low, close))
            or type(vol) is not int
            or vol < 0
        ):
            raise PeriodError("分时行情时间或价格有误，本次未使用该批数据。")
        datetime.strptime(stamp, "%Y-%m-%d %H:%M")
        previous = stamp
    return rows


def _fetch_us(symbol, start, last, minutes, feed):
    credentials, configured, _, paused = alpaca_local._read_profile()
    if not credentials or configured != feed:
        raise PeriodError("请先连接 Alpaca 并确认美股行情权限。")
    if paused:
        raise PeriodError("Alpaca 请求暂时受限，请稍后再试。")
    try:
        return minute_feed.load(
            symbol, start, last, credentials, feed, minutes, include_activity=True
        )
    except alpaca_feed.AlpacaError as exc:
        alpaca_local._report(credentials, feed, exc)
        if exc.kind == "empty":
            raise PeriodError("所选区间没有可用的盘中行情。") from None
        raise PeriodError("分钟行情请求失败。" + alpaca_local._problem(exc)) from None


def load(symbol, currency, days, timeframe, daily_provider):
    minutes = PERIODS[timeframe]
    us = currency == "USD"
    if us and daily_provider not in ("Alpaca SIP", "Alpaca IEX"):
        raise PeriodError("美股分时回测需要 Alpaca 日线和公司行动数据，请检查 Alpaca 连接。")
    tag = daily_provider if us else "Asia-" + currency
    key = symbol, tag, minutes
    DB_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with LOCK, closing(sqlite3.connect(DB_PATH, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS intraday (
              symbol TEXT, feed TEXT, minutes INTEGER, day TEXT, provider TEXT,
              note TEXT, fetched TEXT, prices TEXT,
              PRIMARY KEY(symbol,feed,minutes,day)) WITHOUT ROWID""")
        found = {}
        for day, provider, note, fetched, prices in db.execute(
            """SELECT day,provider,note,fetched,prices FROM intraday
               WHERE symbol=? AND feed=? AND minutes=? AND day BETWEEN ? AND ? ORDER BY day""",
            (*key, days[0], days[-1]),
        ):
            rows = [(r[0], *map(Decimal, r[1:5]), *r[5:]) for r in json.loads(prices)]
            found[day] = (provider, note, fetched, rows)
        missing = [day for day in days if day not in found]
        # Fetch required prices before attempting optional legacy enrichment:
        # a transient failure of the latter must not prevent a valid backtest.
        if us and missing:
            new_rows = _fetch_us(
                symbol, missing[0], missing[-1], minutes, daily_provider.split()[-1].lower()
            )
            _validated(new_rows, set(days))
        # A pre-upgrade cache contains six fields. Keep it if the one-time
        # refresh is unavailable. A missing optional observation is not zero.
        legacy = us and [d for d in days if d in found and len(found[d][3][0]) == 6]
        if legacy:
            try:
                enriched = _fetch_us(
                    symbol, legacy[0], legacy[-1], minutes, daily_provider.split()[-1].lower()
                )
                _validated(enriched, set(days))
            except PeriodError:
                enriched = []
            # A new quote must match the original price and volume exactly.
            # Do not revise cached prices while adding observational columns.
            extras = {r[:6]: r[6] for r in enriched if len(r) == 7}
            for day in legacy:
                old = found[day][3]
                if not extras or not any(r in extras for r in old):
                    continue
                upgraded = [(*r, extras.get(r, [None, None])) for r in old]
                found[day] = (*found[day][:3], upgraded)
                db.execute(
                    "UPDATE intraday SET prices=? WHERE symbol=? AND feed=? AND minutes=? AND day=?",
                    (json.dumps(upgraded, default=str, separators=(",", ":")), *key, day),
                )
        fresh = False
        if missing:
            if us:
                rows = new_rows
                provider, note = daily_provider, ""
            else:
                try:
                    import asia_minutes

                    rows, provider, note = asia_minutes.load(symbol, days[0], days[-1], minutes)
                except (ValueError, ImportError, OSError) as exc:
                    msg = (
                        str(exc)
                        if isinstance(exc, ValueError)
                        else "此市场的分钟行情暂不可用，请稍后重试。"
                    )
                    raise PeriodError(msg) from None
                _validated(rows, set(days))
            fetched = datetime.now().astimezone().isoformat(timespec="seconds")
            for day, items in groupby(rows, key=lambda x: x[0][:10]):
                if us and day in found:
                    continue
                bars = list(items)
                db.execute(
                    "INSERT OR REPLACE INTO intraday VALUES(?,?,?,?,?,?,?,?)",
                    (
                        *key,
                        day,
                        provider,
                        note,
                        fetched,
                        json.dumps(bars, default=str, separators=(",", ":")),
                    ),
                )
                found[day] = (provider, note, fetched, bars)
                fresh = True
        present = [d for d in days if d in found]
        if not present:
            raise PeriodError("所选区间没有可用的分钟行情。")
        if len({found[d][0] for d in present}) != 1:
            raise PeriodError("分钟数据来源不一致，请缩短区间。")
        if any(d not in found for d in days if d >= present[0]):
            raise PeriodError("分钟行情缺少完整交易日，请调整起止日期或稍后重试。")
        provider, note = found[present[-1]][:2]
        rows = [r for d in present for r in found[d][3]]
        return (
            _validated(rows, set(days)),
            provider,
            note,
            max(found[d][2] for d in present),
            not fresh,
        )
