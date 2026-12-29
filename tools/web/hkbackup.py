"""Five-year Stock Analysis price history, only for verified HKD listings."""

from datetime import date
from decimal import Decimal, DecimalException
from http.client import HTTPException
import json
import re
from urllib.request import Request, urlopen

PROVIDER = "Stock Analysis"


def _read(url):
    req = Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"})
    try:
        with urlopen(req, timeout=5) as response:
            payload = response.read(2_000_000)
            if response.geturl() != url or not payload or len(payload) == 2_000_000:
                raise ValueError("港股备用行情返回异常，请核对代码。")
            return payload
    except (OSError, HTTPException) as exc:
        raise ValueError("暂时无法获取港股备用行情，请稍后重试。") from exc


def load(symbol, last):
    """Return split-adjusted OHLC, share volume and matched HKD payments."""
    if not isinstance(symbol, str) or not re.fullmatch(r"HK[0-9]{5}", symbol):
        raise ValueError("请输入五位港股代码。")
    if not isinstance(last, str) or date.fromisoformat(last).isoformat() != last:
        raise ValueError("请使用 YYYY-MM-DD 格式的截止日期。")
    ticker = str(int(symbol[2:])).zfill(4)
    # The history JSON contains no currency or symbol. Check the listing first,
    # since Hong Kong also has USD and RMB counters.
    page = _read(f"https://stockanalysis.com/quote/hkg/{ticker}/history/").decode("utf-8")
    if f'exchange_symbol:"HKG:{ticker}"' not in page or not re.search(
        r'curr:\{[^{}]*\bprice:"HKD"', page
    ):
        raise ValueError("无法确认股票代码或港元计价，已停止回测。")
    url = f"https://stockanalysis.com/api/symbol/q/HKG-{ticker}/history?range=5Y"
    rows = []
    try:
        doc = json.loads(_read(url), parse_float=Decimal)
        if doc["status"] != 200 or not isinstance(doc["data"], list):
            raise ValueError("港股备用行情格式异常。")
        for item in reversed(doc["data"]):
            day = date.fromisoformat(item["t"]).isoformat()
            if day > last or item["v"] == 0:
                continue
            if rows and day <= rows[-1][0]:
                raise ValueError("港股日线日期重复或顺序异常。")
            # c is the split-adjusted close. Do not mix it with a (adjusted
            # for dividends) or apply another split to these bars.
            op, high, low, close, volume = (Decimal(item[k]) for k in "ohlcv")
            if (
                not all(x.is_finite() for x in (op, high, low, close, volume))
                or not (0 < low <= min(op, close) <= max(op, close) <= high)
                or volume < 1
                or abs(volume - round(volume)) > Decimal("0.0001")
            ):
                raise ValueError(f"港股 {day} 的价格或成交量异常。")
            # Remove tiny binary floating-point noise in reported share counts.
            rows.append((day, op, high, low, close, round(volume), {}))
    except (KeyError, TypeError, DecimalException, json.JSONDecodeError) as exc:
        raise ValueError("无法解析港股备用行情，请稍后再试。") from exc
    if len(rows) < 2:
        raise ValueError("港股备用行情不足两个交易日。")
    note = "备用源提供近五年日线，拆股前按折算后的整股价格模拟成交"
    payments = {}
    try:
        info = json.loads(_read(f"https://stockanalysis.com/api/symbol/q/HKG-{ticker}/dividend"))
        events = {r[0]: r[-1] for r in rows}
        updates = {}
        for rec in info["data"]["history"]:
            d = rec["dt"]
            if not rows[0][0] <= d <= rows[-1][0]:
                continue
            amount = re.fullmatch(r"([0-9]+(?:[.][0-9]+)?) HKD", rec["amt"])
            if d not in events or d in updates or not amount:
                raise ValueError("港币派息数据未能匹配")
            updates[d] = {"FHcontent": amount[1] + "港元"}
            if rec.get("pay") and rec["pay"] >= d:
                payments[d] = (date.fromisoformat(rec["pay"]).isoformat(), PROVIDER)
        for d, event in updates.items():
            events[d].update(event)
    except (ValueError, TypeError, KeyError):
        note += "。未取得匹配的港币股息，仅计算价格收益"
        payments = {}
    return rows, payments, note
