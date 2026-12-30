"""Market proxies sampled on the same local, regular-session bars as the stock."""

from datetime import date
from decimal import Decimal
from http.client import HTTPException
import math
import sqlite3

import marketdata
import minute_store
from minute_store import PeriodError


_PROXIES = {
    "USD": ("SPY", "IVV"),
    "CNY": ("SH000300", "SH510300"),
    "HKD": ("HK02800", "HK02833"),
}
_SOURCE_ERRORS = (
    ValueError,
    ArithmeticError,
    KeyError,
    IndexError,
    TypeError,
    AttributeError,
    ImportError,
    OSError,
    HTTPException,
    sqlite3.Error,
)


def _daily(ticker, currency, days):
    """Only read action metadata. Daily OHLC must never enter intraday signals."""
    if ticker == "SH000300":
        return {}, {}, "", "沪深 300 使用价格指数，不含股息再投资"
    try:
        # Use the normal cache cutoff so a historical request cannot roll back
        # the live cache. Ignore events outside the requested date boundaries.
        _, rows, pay, provider, note, _, _ = marketdata.history(
            ticker, currency, marketdata.cutoff(currency)
        )
        if currency == "USD" and provider not in ("Alpaca SIP", "Alpaca IEX"):
            raise PeriodError("美股基准需要可用的 Alpaca 同周期行情和公司行动。")
        events = {r[0]: r[-1] for r in rows if days[0] <= r[0] <= days[-1]}
        if not set(days).issubset(events):
            raise ValueError
        if currency != "USD" and (provider == "Stock Analysis" or "仅计算价格" in note):
            # That fallback supplies split-adjusted prices, not explicit split events.
            raise ValueError
        return events, pay, provider, ""
    except PeriodError:
        raise
    except _SOURCE_ERRORS:
        if currency == "USD":
            raise PeriodError(f"{ticker} 的公司行动暂不可用，请稍后重试或取消基准趋势。") from None
        return {}, {}, "", f"{ticker} 缺少可核对的公司行动，仅使用价格变化，未计分红和拆股"


def _levels(raw, currency, events, pay, first, last):
    result = []
    level = Decimal(100)
    prior = previous = None
    for row in raw:
        stamp, close = row[0], row[4]
        day = stamp[:10]
        if not first <= day <= last:
            continue
        if previous is not None and stamp <= previous:
            raise ValueError
        price = Decimal(str(close))
        if not price.is_finite() or price <= 0:
            raise ValueError
        if prior is not None:
            ratio, cash = Decimal(1), Decimal(0)
            if day != previous[:10] and events:
                ratio, cash, _, unknown = marketdata.event_details(day, events[day], currency, pay)
                if unknown:
                    raise ValueError
            # The daily event's cash is per pre-action share. Apply the event
            # exactly once to the first available intraday close on its ex-date.
            level *= (ratio * price + cash) / prior
        value = float(level)
        if not math.isfinite(value) or value <= 0:
            raise ValueError
        result.append((stamp, value))
        previous, prior = stamp, price
    return result


def load(symbol, currency, timeframe, days):
    """Return ([(local bar-open stamp, close-based TR index)], ticker, provider, note)."""
    if currency not in _PROXIES or timeframe not in minute_store.PERIODS or not days:
        raise PeriodError("请选择有交易日的分时基准区间。")
    ticker, alternate = _PROXIES[currency]
    if symbol.upper() == ticker:
        ticker = alternate
    try:
        if list(days) != sorted(set(days)) or any(
            date.fromisoformat(d).isoformat() != d for d in days
        ):
            raise PeriodError("基准交易日必须按时间升序排列。")
        events, pay, source, message = _daily(ticker, currency, days)
        # The stock may have been suspended on a day when its benchmark traded.
        requested = sorted(events) if events else list(days)
        raw, provider, note, _, _ = minute_store.load(
            ticker, currency, requested, timeframe, source
        )
        if currency == "USD" and provider != source:
            raise PeriodError("美股基准的日线与分钟线来源不一致。")
        levels = _levels(raw, currency, events, pay, days[0], days[-1])
        if not levels or levels[-1][0][:10] != days[-1]:
            raise PeriodError(f"{ticker} 缺少区间末尾的同周期行情，请缩短区间或取消基准趋势。")
        if levels[0][0][:10] > days[0]:
            message = "。".join(
                filter(None, (message, f"{ticker} 基准从 {levels[0][0][:10]} 起可用"))
            )
        if events and provider != source:
            message = "。".join(filter(None, (message, f"{ticker} 公司行动来自{source}")))
        info = "。".join(s.rstrip("。") for s in (message, note) if s)
        return levels, ticker, provider, info
    except PeriodError:
        raise
    except _SOURCE_ERRORS:
        raise PeriodError(f"未取得 {ticker} 的有效同周期基准，请稍后再试或取消基准趋势。") from None
