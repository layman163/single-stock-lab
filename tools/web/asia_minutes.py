"""Regular-session intraday bars, indexed by market-local interval start.

Both providers timestamp the end of each bar. No interpolation. For HK hourly
bars, combine pairs of 30-minute bars separately within each trading session.
"""

from datetime import date, datetime
from decimal import Decimal, DecimalException
from functools import lru_cache
from http.client import HTTPException
import json
import re
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


@lru_cache(maxsize=24)
def _fetch(symbol, minutes, bucket):
    url = (
        "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
        f"?symbol={symbol.lower()}&scale={minutes}&ma=no&datalen=1950"
    )
    try:
        req = Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"})
        with urlopen(req, timeout=7) as response:
            raw = response.read(1_000_000)
        records = json.loads(raw, parse_float=Decimal)
    except (OSError, ValueError, HTTPException) as exc:
        raise ValueError("新浪财经分钟行情暂时不可用，请稍后重试。") from exc
    if not isinstance(records, list) or not records or len(records) > 1950:
        raise ValueError(f"未取得 {symbol} 的 {minutes} 分钟行情，请核对代码或稍后再试。")
    return records


def _clock(n):
    return f"{n // 60:02d}:{n % 60:02d}"


@lru_cache(maxsize=16)
def _fetch_hk(symbol, last, minutes, bucket):
    url = (
        "https://push2his.eastmoney.com/api/qt/stock/kline/get?"
        f"secid=116.{symbol[2:]}&fields1=f1,f2,f3,f4,f5,f6"
        "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
        f"&klt={minutes}&fqt=0&end={last.replace('-', '')}&lmt=1500"
    )
    try:
        req = Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"})
        with urlopen(req, timeout=7) as response:
            data = json.loads(response.read(1_000_000))["data"]
        if data["market"] != 116 or data["code"] != symbol[2:]:
            raise ValueError
        records = []
        for raw in data["klines"]:
            stamp, op, close, high, low, volume, *_ = raw.split(",")
            records.append(
                dict(day=stamp + ":00", open=op, high=high, low=low, close=close, volume=volume)
            )
        if not 0 < len(records) <= 1500:
            raise ValueError
        return records
    except (ValueError, TypeError, KeyError, AttributeError, OSError, HTTPException) as exc:
        raise ValueError(f"东方财富未提供可核对的 {symbol} 港股分钟行情，请稍后再试。") from exc


def _half_day(day):
    # Never mistake a data outage during the afternoon for an exchange holiday.
    try:
        import exchange_calendars as calendars

        return day in calendars.get_calendar("XHKG").early_closes
    except (ImportError, ValueError, KeyError):
        return False


def _combine_hk(rows, minutes, source_minutes):
    """Coarsen complete, validated sessions, breaking at 12:00 and 16:00."""
    result = []
    for bar in rows:
        stamp, op, high, low, close, volume = bar
        clock = int(stamp[11:13]) * 60 + int(stamp[14:16])
        offset = clock - (570 if clock < 720 else 780)
        if offset % minutes:
            prev = result.pop()
            if prev[0][:10] != stamp[:10] or offset % source_minutes:
                raise ValueError("港股 K 线分组时间不一致。")
            bar = (prev[0], prev[1], max(prev[2], high), min(prev[3], low), close, prev[5] + volume)
        result.append(bar)
    return result


def _schedule(minutes):
    # 09:30–11:30 and 13:00–15:00, without a bar spanning the lunch break.
    slots = {}
    for begin, finish in ((570, 690), (780, 900)):
        for start in range(begin, finish, minutes):
            if minutes == 1 and start >= 897:
                # The closing auction matches at 15:00. Sina publishes one
                # print, not continuous trading at 14:58 and 14:59.
                slots["15:00"] = "14:57"
                break
            slots[_clock(start + minutes)] = _clock(start)
    return slots


def _prices(record, stamp):
    try:
        op, high, low, close, volume = (
            Decimal(record[k]) for k in ("open", "high", "low", "close", "volume")
        )
        valid = (
            all(x.is_finite() for x in (op, high, low, close, volume))
            and 0 < low <= min(op, close) <= max(op, close) <= high
            and 0 < volume < 2**63
            and volume == int(volume)
        )
    except (ValueError, TypeError, KeyError, DecimalException):
        valid = False
    if not valid:
        raise ValueError(f"{stamp} 的价格或成交量异常，无法确认可成交行情。")
    return op, high, low, close, int(volume)


def _sessions(records, start, last, minutes, hk=False):
    slots = (
        {
            _clock(n + minutes): _clock(n)
            for begin, end in ((570, 720), (780, 960))
            for n in range(begin, end, minutes)
        }
        if hk
        else _schedule(minutes)
    )
    days = {}
    previous = ""
    first = None
    for entry in records:
        try:
            stamp = entry["day"]
            moment = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError("分钟行情的时间格式有误。") from exc
        if moment.isoformat(" ") != stamp or stamp <= previous or moment.second:
            raise ValueError("分钟行情时间重复或顺序异常。")
        previous = stamp
        day = stamp[:10]
        first = first or day
        if start <= day <= last:
            if moment.weekday() > 4 or stamp[11:16] not in slots:
                raise ValueError(f"{stamp} 不符合 {minutes} 分钟交易时段。")
            days.setdefault(day, {})[stamp[11:16]] = entry

    rows = []
    for day, bars in days.items():
        expected = list(slots)
        if hk and list(bars)[-1] == "12:00" and _half_day(day):
            expected = expected[: 150 // minutes]
        if list(bars) != expected:
            # Only a leading partial session is explained by the rolling limit.
            if day == first and list(bars) == expected[-len(bars) :]:
                continue
            raise ValueError(f"{day} 缺少完整的 {minutes} 分钟行情，请缩短区间或换用其他周期。")
        for end in expected:
            opening = slots[end]
            stamp = day + " " + opening
            rows.append((stamp, *_prices(bars[end], stamp)))
    if not rows:
        raise ValueError("所选区间没有完整的分钟行情，请选择更近的区间。")
    first_day, last_day = rows[0][0][:10], rows[-1][0][:10]
    if hk:
        if minutes == 1:
            return rows, "东方财富", "港股 1 分钟线仅使用行情源返回的完整交易日，历史范围有限。"
        note = f"东方财富提供最多约 1,500 根 {minutes} 分钟线，实际使用 {first_day} 至 {last_day} 的完整交易日。"
        return rows, "东方财富", note
    note = f"新浪财经仅提供最近约 1,950 根，实际使用 {first_day} 至 {last_day} 的完整交易日。"
    if minutes == 1:
        note += "14:57 至 15:00 收盘集合竞价合为一根。"
    return rows, "新浪财经", note


def load(symbol, start, last, minutes):
    """Return (rows, provider, note) for inclusive ISO dates, in local time."""
    if type(minutes) is not int or minutes not in (1, 5, 15, 30, 60):
        raise ValueError("分钟周期只支持 1、5、15、30 或 60 分钟。")
    if not isinstance(symbol, str) or not re.fullmatch(r"(?:SH|SZ)[0-9]{6}|HK[0-9]{5}", symbol):
        raise ValueError("请核对沪深或港股代码。")
    try:
        if any(date.fromisoformat(s).isoformat() != s for s in (start, last)) or start > last:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("请提供有效的起止日期，格式为 YYYY-MM-DD。") from None
    hk = symbol.startswith("HK")
    now = datetime.now(ZoneInfo("Asia/Hong_Kong" if hk else "Asia/Shanghai"))
    cutoff = (16 if hk else 15, 30)
    if last > now.date().isoformat() or (
        last == now.date().isoformat() and (now.hour, now.minute) < cutoff
    ):
        raise ValueError("分钟线仅支持已结束的交易日，请在收盘半小时后重试。")
    bucket = int(time.time() // 900)
    if not hk:
        return _sessions(_fetch(symbol, minutes, bucket), start, last, minutes)
    scales = (1,) if minutes == 1 else tuple(m for m in (30, 15, 5) if m <= minutes)
    for scale in scales:
        try:
            rows, provider, note = _sessions(
                _fetch_hk(symbol, last, scale, bucket), start, last, scale, hk=True
            )
        except ValueError as exc:
            if minutes == 1:
                raise ValueError(
                    "港股 1 分钟源只提供极近期行情，当前没有完整交易日。请在收市半小时后重试，或选择 5 分钟。"
                ) from exc
            if scale == scales[-1]:
                raise
            continue
        if scale < minutes:
            rows = _combine_hk(rows, minutes, scale)
            note += f"按午休分段，由 {scale} 分钟线合成。"
        return rows, provider, note
