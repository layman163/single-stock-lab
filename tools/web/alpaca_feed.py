"""Read-only US historical market data. The only destination is data.alpaca.markets."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import getproxies, proxy_bypass
from zoneinfo import ZoneInfo

from market_timing import sip_cutoff


PROVIDER = "Alpaca"
_NY = ZoneInfo("America/New_York")
_ACTIONS = "/v1/corporate-actions"
_TYPES = ("cash_dividend", "forward_split", "reverse_split")
_MAX_RESPONSE = 8_000_000
_ERRORS = {
    "auth": "Alpaca 密钥无效，请检查 Key ID 和 Secret Key。",
    "permission": "当前 Alpaca 账户没有所需的数据权限，请检查行情订阅。",
    "rate": "Alpaca 请求次数已达上限，请稍后重试。",
    "unavailable": "无法连接 Alpaca 行情服务，请稍后重试。",
    "data": "Alpaca 日线或分红拆股数据异常，无法完成回测。",
    "empty": "Alpaca 未返回足够的已收盘日线，请检查美股代码和日期范围。",
}


class AlpacaError(ValueError):
    """Only local, fixed messages are suitable for logs or the browser."""

    def __init__(self, kind, *, sip_restricted=False):
        self.kind = kind
        self.sip_restricted = sip_restricted
        super().__init__(_ERRORS[kind])


def _check_credentials(credentials):
    if (
        not isinstance(credentials, tuple)
        or len(credentials) != 2
        or not all(isinstance(v, str) and re.fullmatch(r"[!-~]{1,512}", v) for v in credentials)
    ):
        raise AlpacaError("auth")


def _status_error(status, raw, sip):
    text = raw[:4096].lower()
    if status == 401 or (
        status == 403
        and any(
            word in text
            for word in (b"unauthorized", b"forbidden.", b"authentication", b"invalid api key")
        )
    ):
        return AlpacaError("auth")
    if (
        status in (403, 422)
        and sip
        and b"sip" in text
        and any(
            word in text for word in (b"subscription", b"entitle", b"not permit", b"not authorized")
        )
    ):
        return AlpacaError("permission", sip_restricted=True)
    if status == 403:
        return AlpacaError("permission")
    if status == 429:
        return AlpacaError("rate")
    if status == 404:
        return AlpacaError("empty")
    return AlpacaError("data" if status in (400, 422) else "unavailable")


def _connection():
    host = "data.alpaca.markets"
    proxy = getproxies().get("https")
    if not proxy or proxy_bypass(host):
        return HTTPSConnection(host, timeout=10)
    # Only CONNECT goes to the proxy. Send credentials inside the verified TLS tunnel.
    url = urlsplit(proxy)
    if url.scheme != "http" or not url.hostname or url.username is not None:
        raise AlpacaError("unavailable")
    conn = HTTPSConnection(url.hostname, url.port or 80, timeout=10)
    conn.set_tunnel(host, 443)
    return conn


def _get(path, params, credentials):
    # HTTPSConnection verifies TLS and never follows redirects. Keys stay in headers.
    headers = {
        "Accept": "application/json",
        "APCA-API-KEY-ID": credentials[0],
        "APCA-API-SECRET-KEY": credentials[1],
    }
    try:
        connection = _connection()
        try:
            connection.request("GET", path + "?" + urlencode(params), headers=headers)
            with connection.getresponse() as response:
                status = response.status
                body = response.read(_MAX_RESPONSE + 1 if status == 200 else 4096)
        finally:
            connection.close()
    except (OSError, HTTPException, ValueError):
        raise AlpacaError("unavailable") from None
    if status != 200:
        raise _status_error(status, body, params.get("feed") == "sip")
    if not body or len(body) > _MAX_RESPONSE:
        raise AlpacaError("data")
    return json.loads(body, parse_float=Decimal)


def _pages(path, params, credentials):
    seen = set()
    while True:
        page = _get(path, params, credentials)
        if not isinstance(page, dict):
            raise AlpacaError("data")
        yield page
        page_cursor = page.get("next_page_token")
        if page_cursor is None or page_cursor == "":
            return
        if (
            not isinstance(page_cursor, str)
            or len(page_cursor) > 4096
            or page_cursor in seen
            or len(seen) >= 100
        ):
            raise AlpacaError("data")
        seen.add(page_cursor)
        params = dict(params, page_token=page_cursor)


def _date(value):
    d = date.fromisoformat(value)
    if d.isoformat() != value:
        raise AlpacaError("data")
    return d


def _number(value):
    d = Decimal(str(value))
    if not d.is_finite() or not Decimal("1e-12") <= d <= Decimal("1e18"):
        raise AlpacaError("data")
    return d


def activity(item):
    """Optional observation fields. A bad/missing field must not drop a price bar."""
    count = item.get("n")
    if type(count) is not int or not 0 <= count < 2**53:
        count = None
    try:
        average = float(_number(item.get("vw")))
    except (AlpacaError, ArithmeticError, ValueError, TypeError):
        average = None
    return [count, average]


def _now():
    return datetime.now(_NY)


def _utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _bars(symbol, first, last, credentials, feed, now):
    # Alpaca end is inclusive. Clip the next midnight bar locally as well.
    begin = datetime.combine(first, time.min, _NY)
    stop = datetime.combine(last + timedelta(days=1), time.min, _NY)
    stop = min(stop, sip_cutoff(now) if feed == "sip" else now)
    params = dict(
        start=_utc(begin),
        end=_utc(stop),
        timeframe="1Day",
        feed=feed,
        adjustment="raw",
        sort="asc",
        limit=10000,
        currency="USD",
        asof="-",
    )
    rows = []
    for page in _pages(f"/v2/stocks/{symbol}/bars", params, credentials):
        if page["symbol"] != symbol:
            raise AlpacaError("data")
        items = page["bars"]
        if items is None:
            continue
        if not isinstance(items, list):
            raise AlpacaError("data")
        for item in items:
            stamp = datetime.fromisoformat(item["t"])
            if stamp.tzinfo is None:
                raise AlpacaError("data")
            day = stamp.astimezone(_NY).date()
            if not first <= day <= last:
                continue
            op, high, low, close, volume = (_number(item[k]) for k in "ohlcv")
            if (
                not low <= min(op, close) <= max(op, close) <= high
                or int(volume) != volume
                or (rows and rows[-1][0] >= day.isoformat())
            ):
                raise AlpacaError("data")
            # The per-day metadata is already stored losslessly in the local cache.
            # Only corporate action fields are passed into the accounting engine.
            fields = {"activity": activity(item)} if "n" in item or "vw" in item else {}
            rows.append((day.isoformat(), op, high, low, close, int(volume), fields))
    if len(rows) < 2:
        raise AlpacaError("empty")
    return rows


def _actions(symbol, rows, credentials):
    sessions = {row[0]: row[-1] for row in rows}
    payments, amounts, ids = {}, {}, set()
    first, last = rows[0][0], rows[-1][0]
    # Alpaca indexes by process_date, which can differ from ex_date. Include
    # nearby processing dates, but book only ex-dates within our actual bars.
    params = dict(
        symbols=symbol,
        types=",".join(_TYPES),
        sort="asc",
        limit=1000,
        start=(_date(first) - timedelta(days=7)).isoformat(),
        end=(_date(last) + timedelta(days=100)).isoformat(),
    )
    for page in _pages(_ACTIONS, params, credentials):
        groups = page["corporate_actions"]
        if not isinstance(groups, dict):
            raise AlpacaError("data")
        for kind in _TYPES:
            items = groups.get(kind + "s", [])
            if not isinstance(items, list):
                raise AlpacaError("data")
            for item in items:
                if item["symbol"] != symbol:
                    raise AlpacaError("data")
                day = _date(item["ex_date"]).isoformat()
                if not first <= day <= last:
                    continue
                if day not in sessions or item.get("currency") not in (None, "", "USD"):
                    raise AlpacaError("data")
                if item.get("id"):
                    if item["id"] in ids:
                        raise AlpacaError("data")
                    ids.add(item["id"])
                event = sessions[day]
                if kind == "cash_dividend":
                    paid = item.get("payable_date")
                    if paid:
                        paid = _date(paid).isoformat()
                        if paid < day:
                            raise AlpacaError("data")
                    if day in amounts and payments.get(day, (None,))[0] != (paid or None):
                        # One stocklab row has only one payable date.
                        raise AlpacaError("data")
                    amounts[day] = amounts.get(day, Decimal(0)) + _number(item["rate"])
                    event["FHcontent"] = f"每股分配{amounts[day]:f}美元"
                    if paid:
                        payments[day] = (paid, PROVIDER)
                else:
                    old, new = _number(item["old_rate"]), _number(item["new_rate"])
                    forward = kind == "forward_split"
                    if "hgcgContent" in event or (new <= old if forward else new >= old):
                        raise AlpacaError("data")
                    verb = "拆分" if forward else "合并"
                    event["hgcgContent"] = f"每{old:f}股{verb}成{new:f}股"
    return payments


def load(symbol, start, last, credentials, feed="sip"):
    """Fetch one explicit feed over inclusive YYYY-MM-DD dates, without fallbacks."""
    _check_credentials(credentials)
    if (
        not isinstance(symbol, str)
        or not re.fullmatch(r"[A-Z][A-Z0-9]{0,8}(?:\.[A-Z])?", symbol)
        or feed not in ("sip", "iex")
    ):
        raise AlpacaError("data")
    try:
        now = _now()
        completed = now.date() - timedelta(days=int(now.time() < time(16, 30)))
        first, final = _date(start), min(_date(last), completed)
        if first >= final:
            raise AlpacaError("empty")
        rows = _bars(symbol, first, final, credentials, feed, now)
        payments = _actions(symbol, rows, credentials)
    except AlpacaError:
        raise
    except (ArithmeticError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise AlpacaError("data") from None
    note = (
        "SIP 覆盖全美交易所，使用延迟的已收盘日线"
        if feed == "sip"
        else "IEX 仅覆盖单一交易所，价格和成交量可能与全市场不同"
    )
    return rows, payments, note


def validate(credentials):
    """Probe both data endpoints. Only explicit SIP entitlement errors allow IEX."""
    end = _now().date() - timedelta(days=1)
    start = end - timedelta(days=12)
    try:
        load("AAPL", start.isoformat(), end.isoformat(), credentials)
        return "sip"
    except AlpacaError as exc:
        if not exc.sip_restricted:
            raise
    load("AAPL", start.isoformat(), end.isoformat(), credentials, feed="iex")
    return "iex"
