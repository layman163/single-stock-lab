"""US fallback. Stock Analysis OHLC and dividends share the same split basis."""

from datetime import date
from decimal import Decimal
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PROVIDER = "Stock Analysis"


def _get(kind, symbol, endpoint):
    url = f"https://stockanalysis.com/api/symbol/{kind}/{symbol}/{endpoint}"
    req = Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"})
    with urlopen(req, timeout=6) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("返回的行情过大。")
    payload = json.loads(raw, parse_float=Decimal)
    if payload.get("status") == 404 and endpoint == "dividend":
        return {}
    if payload["status"] != 200:
        raise ValueError("没有可用的历史行情。")
    return payload["data"]


def _day(text):
    if date.fromisoformat(text).isoformat() != text:
        raise ValueError("日线日期异常。")
    return text


def _convert(history, dividends, last):
    rows, payments, events = [], {}, {}
    if not isinstance(history, list) or not isinstance(dividends, list):
        raise ValueError("行情格式异常。")
    for item in dividends:
        day = _day(item["dt"])
        if day > last:
            continue
        amount = re.fullmatch(r"\$([0-9]+(?:\.[0-9]+)?)", item["amt"])
        if not amount or Decimal(amount[1]) <= 0 or day in events:
            raise ValueError("每股美元分红数据不完整。")
        events[day] = {"FHcontent": f"每股分配{amount[1]}美元"}
        if item.get("pay"):
            pay = _day(item["pay"])
            if pay < day:
                raise ValueError("分红支付日期异常。")
            payments[day] = (pay, PROVIDER)
    previous_ratio = None
    unmatched = False
    for item in sorted(history, key=lambda rec: rec["t"]):
        day = _day(item["t"])
        if day > last:
            continue
        # Only c enters the ledger. Use the total-return field a to flag missing distributions.
        op, high, low, close, volume = (Decimal(str(item[k])) for k in "ohlcv")
        if not all(v.is_finite() for v in (op, high, low, close, volume)):
            raise ValueError("日线价格或成交量异常。")
        if volume == 0:
            continue
        if (
            not 0 < low <= min(op, close) <= max(op, close) <= high
            or volume < 0
            or abs(volume - round(volume)) > Decimal("0.0001")
            or rows
            and rows[-1][0] >= day
        ):
            raise ValueError("日线价格、成交量或日期异常。")
        if item.get("a") is not None:
            adjusted = Decimal(str(item["a"]))
            if not adjusted.is_finite() or adjusted <= 0:
                raise ValueError("复权价格异常。")
            ratio = adjusted / close
            if (
                previous_ratio
                and day not in events
                and abs(ratio / previous_ratio - 1) > Decimal("0.0001")
            ):
                unmatched = True
            previous_ratio = ratio
        else:
            previous_ratio = None
        rows.append((day, op, high, low, close, round(volume), events.get(day, {})))
    if len(rows) < 2:
        raise ValueError("可用的已收盘行情不足两个交易日。")
    sessions = {row[0] for row in rows}
    if any(rows[0][0] <= d <= rows[-1][0] and d not in sessions for d in events):
        raise ValueError("行情缺少除息日。")
    note = "备用源的价格和每股股息按拆股折算，拆股前的整股成交为近似值"
    if unmatched:
        note += "。部分复权变动缺少对应分红记录，可能有股息未计入"
    return rows, {d: p for d, p in payments.items() if d in sessions}, note


def _distributions(kind, symbol, history, last):
    # Some new listings have a price endpoint but no dividend resource.
    # Only accept absent records as empty when the provider's price and
    # total-return series agree for every completed trading session.
    try:
        response = _get(kind, symbol, "dividend")
    except HTTPError as exc:
        if exc.code != 404:
            raise
        response = None
    entries = response.get("history") if isinstance(response, dict) else None
    if entries:
        return entries, False
    for item in history:
        if (
            item["t"] <= last
            and item["v"]
            and (item.get("a") is None or Decimal(str(item["a"])) != Decimal(str(item["c"])))
        ):
            raise ValueError("价格存在复权差异，未取得可核对的股息记录。")
    return [], True


def load(symbol, last):
    """Return marketdata-compatible rows, payment map and a display note."""
    if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z][A-Z0-9]{0,8}(?:\.[A-Z])?", symbol):
        raise ValueError("美股代码无效。")
    kinds = (
        ("e", "s") if symbol in {"SPY", "QQQ", "DIA", "VOO", "IVV", "VTI", "IWM"} else ("s", "e")
    )
    for kind in kinds:
        try:
            history = _get(kind, symbol, "history?range=5Y")
            if not history:
                continue
            dividends, no_records = _distributions(kind, symbol, history, last)
            rows, pay, note = _convert(history, dividends, _day(last))
            if no_records:
                note = "未查到分红记录，已核对收盘价与含息复权价一致"
            return rows, pay, note
        except (
            OSError,
            HTTPException,
            ArithmeticError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            continue
    raise ValueError(f"无法取得 {symbol} 的完整美股行情，请核对代码或稍后重试。")
