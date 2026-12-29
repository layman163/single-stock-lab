"""Sina raw daily bars (shares) and per-ten-share mainland distributions."""

from datetime import date
from decimal import Decimal
from http.client import HTTPException
import json
import re
from urllib.request import Request, urlopen

PROVIDER = "新浪财经"


def _read(url):
    try:
        request = Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"})
        with urlopen(request, timeout=5) as response:
            data = response.read(2_000_000)
    except (OSError, HTTPException) as exc:
        raise ValueError("新浪财经暂时无法连接，请稍后重试。") from exc
    if not data or len(data) >= 2_000_000:
        raise ValueError("新浪财经未返回可用数据。")
    return data


def _day(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("日期格式异常。")
    return date.fromisoformat(value).isoformat()


def _number(value):
    if not re.fullmatch(r"[0-9]{1,18}(?:[.][0-9]{1,10})?", str(value)):
        raise ValueError("新浪财经的价格、成交量或分红数据异常。")
    return Decimal(str(value))


def _table(html, key):
    block = re.search(rf'<table id="sharebonus_{key}">.*?<tbody>(.*?)</tbody>', html, re.S)
    if not block:
        raise ValueError("未取得新浪分红配股表。")
    if "暂时没有数据" in block[1]:
        return []
    rows = re.findall(r"<tr>(.*?)</tr>", block[1], re.S)
    if not rows:
        raise ValueError("新浪分红配股表为空。")
    return [[s.strip() for s in re.findall(r"<td>([^<>]*)</td>", tr)] for tr in rows]


def _actions(symbol, rows):
    url = "https://vip.stock.finance.sina.com.cn/corp/go.php/vISSUE_ShareBonus/stockid/"
    html = _read(url + symbol[2:] + ".phtml").decode("gb18030", "replace")
    if f'fullcode="{symbol.lower()}"' not in html:
        raise ValueError("新浪分红配股表的证券代码不符。")
    events = {r[0]: r[-1] for r in rows}
    first, last = rows[0][0], rows[-1][0]
    for record in _table(html, 2):
        if len(record) < 5:
            raise ValueError("无法解析新浪配股信息。")
        if record[4] not in ("--", "") and first <= _day(record[4]) <= last:
            raise ValueError("历史区间内有配股，请导入经核对的 CSV。")
    for record in _table(html, 1):
        if len(record) < 6:
            raise ValueError("无法解析新浪分红信息。")
        if record[4] != "实施":
            continue
        ex = _day(record[5])
        if ex < first or ex > last:
            continue
        if ex not in events or events[ex]:
            raise ValueError(f"{ex} 除权日没有唯一对应的日线。")
        bonus, transfer, cash = map(_number, record[1:4])
        if bonus or transfer or cash:
            desc = "10" + (f"派{cash}元" if cash else "")
            desc += (f"送{bonus}股" if bonus else "") + (f"转{transfer}股" if transfer else "")
            events[ex].update(FHcontent=desc, fh_sh=str(cash))


def load(symbol, last):
    """Fetch once for daily data and once for company actions. No payment-day inference."""
    if not isinstance(symbol, str) or not re.fullmatch(
        r"(?:SH6[0-9]{5}|SZ[03][0-9]{5}|SH000300)", symbol
    ):
        raise ValueError("备用数据源仅支持沪深 A 股及沪深 300 指数。")
    last = _day(last)
    base = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
    data = _read(
        base + f"CN_MarketData.getKLineData?symbol={symbol.lower()}&scale=240&ma=no&datalen=2000"
    )
    try:
        bars = json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise ValueError("新浪未返回可解析的日线。") from exc
    if not isinstance(bars, list):
        raise ValueError("未找到该代码的新浪历史行情。")
    rows = []
    for bar in bars:
        if not isinstance(bar, dict):
            raise ValueError("新浪日线格式异常。")
        day = _day(bar.get("day"))
        if day > last:
            continue
        if rows and day <= rows[-1][0]:
            raise ValueError("新浪日线日期重复或乱序。")
        volume = _number(bar.get("volume"))
        if not volume:
            continue
        op, high, low, close = (_number(bar.get(k)) for k in ("open", "high", "low", "close"))
        if volume != int(volume) or not (0 < low <= min(op, close) <= max(op, close) <= high):
            raise ValueError(f"{day} 新浪日线价格或成交量异常。")
        rows.append((day, op, high, low, close, int(volume), {}))
    if len(rows) < 2:
        raise ValueError("区间内的新浪日线不足两个交易日。")
    if symbol != "SH000300":
        _actions(symbol, rows)
    return rows, {}, "新浪备用行情最多提供最近 2,000 个交易日"
