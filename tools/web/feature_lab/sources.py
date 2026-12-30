"""Only validated symbols and fixed public endpoints. No broker/trading APIs."""
from datetime import date, datetime, time, timedelta, timezone
from html import unescape
import io
import json
import re
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pandas as pd

import alpaca_feed as alpaca
import alpaca_local
import marketdata
import minute_feed
import public_data
from market_timing import sip_cutoff
from .model import language

UTC = timezone.utc
NY = alpaca._NY
MACRO = {"DGS10": "10年美债收益率", "DEXCHUS": "美元兑人民币", "CPIAUCSL": "美国CPI",
         "VIXCLS": "VIX", "FEDFUNDS": "联邦基金有效利率", "USREC": "美国衰退月份"}


def now():
    return datetime.now(UTC)


def close_time(day, currency):
    zone, hour = {"USD": (NY, 16), "CNY": (ZoneInfo("Asia/Shanghai"), 15),
                  "HKD": (ZoneInfo("Asia/Hong_Kong"), 16)}[currency]
    return alpaca._utc(datetime.combine(date.fromisoformat(day), time(hour, 30), zone))


def after_disclosure(day, currency):
    zone = NY if currency == "USD" else ZoneInfo("Asia/Hong_Kong")
    return alpaca._utc(datetime.combine(date.fromisoformat(day)+timedelta(days=1), time(), zone))


def daily(symbol, currency):
    last = marketdata.cutoff(currency)
    _, rows, pay, source, _, fetched, _ = marketdata.history(symbol, currency, last)
    records = []
    for day, op, hi, lo, c, v, evt in rows:
        if day > last:
            continue
        split, cash, _, _ = marketdata.event_details(day, evt, currency, pay)
        count, vw = evt.get("activity") or [None, None]
        records.append(dict(day=day, symbol=symbol, currency=currency, source=source,
                            open=float(op), high=float(hi), low=float(lo), close=float(c),
                            volume=int(v), split=float(split), dividend=float(cash / split),
                            trade_count=count, vwap=vw, available_utc=close_time(day, currency),
                            raw_event=json.dumps(evt, default=str, ensure_ascii=False),
                            payment=json.dumps(pay.get(day), default=str, ensure_ascii=False),
                            raw_prices=json.dumps([str(x) for x in (op,hi,lo,c)]),
                            fetched_utc=alpaca._utc(datetime.fromisoformat(fetched))))
    return pd.DataFrame(records)


SECTORS = "XLK XLF XLE XLV XLP XLY XLI XLU XLB SPY".split()


def sectors(creds, feed, first):
    end = date.fromisoformat(marketdata.cutoff("USD"))
    end = datetime.combine(end, time(19, 59), NY)
    params = dict(symbols=",".join(SECTORS), timeframe="1Day", feed=feed, limit=10000,
                  start=first, end=alpaca._utc(min(end, sip_cutoff(now()))), adjustment="all",
                  sort="asc", currency="USD")
    records = []
    for page in alpaca._pages("/v2/stocks/bars", params, creds):
        for name, items in (page["bars"] or {}).items():
            if name not in SECTORS:
                raise ValueError("symbol")
            for item in items:
                day = datetime.fromisoformat(item["t"]).astimezone(NY).date().isoformat()
                if first <= day <= end.date().isoformat():
                    records.append(dict(symbol=name, day=day, close=float(alpaca._number(item["c"])),
                                        source="Alpaca " + feed.upper()))
    return pd.DataFrame(records)


def classify(stamp, feed, sessions):
    """Return exchange trading date and session. BOATS and SIP never share a bar."""
    local = stamp.astimezone(NY)
    day, clock = local.date(), local.time()
    if clock >= time(20) or clock < time(4):
        trading_day = day + timedelta(days=clock >= time(20))
        if trading_day not in sessions or feed not in ("boats", "sip"):
            return
        if feed == "sip" and clock >= time(20) and clock < time(21):
            return
        return trading_day.isoformat(), "overnight"
    if feed == "boats" or day not in sessions:
        return
    opening, closing = sessions[day]
    if local < opening:
        return day.isoformat(), "pre"
    if local >= closing:
        return day.isoformat(), "post"


def credentials():
    creds, feed, _, paused = alpaca_local._read_profile()
    if not creds or paused:
        raise alpaca.AlpacaError("rate" if paused else "auth")
    return creds, feed


def extended(symbol, feed, start, end, creds):
    end = min(end, sip_cutoff(now()))
    step = timedelta(minutes=5)
    if end <= start:
        return pd.DataFrame()
    sessions = minute_feed._sessions(start.astimezone(NY).date(), end.astimezone(NY).date() + timedelta(days=1))
    params = dict(start=alpaca._utc(start), end=alpaca._utc(end-timedelta(seconds=1)),
                  feed=feed, timeframe="5Min", adjustment="raw", currency="USD",
                  limit=10000, sort="asc", asof="-")
    rows = []
    previous = None
    for page in alpaca._pages(f"/v2/stocks/{symbol}/bars", params, creds):
        if page["symbol"] != symbol:
            raise ValueError("symbol")
        for item in page["bars"] or []:
            t = datetime.fromisoformat(item["t"])
            if (not t.tzinfo or t.minute % 5 or t.second or t.microsecond or t < start
                    or (previous and t <= previous)):
                raise ValueError("time")
            previous = t
            session = classify(t, feed, sessions)
            if not session or t + step > end:
                continue
            op, hi, lo, c = [float(alpaca._number(item[k])) for k in "ohlc"]
            v = item["v"]
            if not (lo <= min(op, c) <= max(op, c) <= hi and type(v) is int and v >= 0):
                raise ValueError("price")
            count, vw = alpaca.activity(item)
            rows.append(dict(time_ny=t.astimezone(NY).isoformat(timespec="minutes"),
                             session=session[1], day=session[0], symbol=symbol,
                             open=op, high=hi, low=lo, close=c, volume=v, trade_count=count,
                             vwap=vw, source="Alpaca " + feed.upper(), start_utc=alpaca._utc(t),
                             available_utc=alpaca._utc(t + step)))
    return pd.DataFrame(rows)


def filings(symbol, currency, start, end):
    if currency == "USD":
        table = public_data._sec(symbol, start, end, ratios=True)
    else:
        records = []
        for d, r in public_data._eastmoney("financials", symbol, start, end, roe=True):
            values = [public_data._number(r[k], signed=True)
                      for k in ("TOTAL_OPERATE_INCOME", "PARENT_NETPROFIT", "BASIC_EPS",
                                "MGJYXJJE", "WEIGHTAVG_ROE")]
            records.append(dict(disclosed=d, period_end=public_data._iso(r["REPORTDATE"]),
                                revenue_cny=values[0], income=values[1], eps=values[2],
                                operating_cash_per_share_cny=values[3],
                                roe_ytd=values[4]/100 if values[4] is not None else None,
                                symbol=symbol, source="东方财富", available_utc=after_disclosure(d,currency)))
        return pd.DataFrame(records)
    f = pd.DataFrame(table.rows, columns=[k for k, _ in table.columns]).rename(columns={
        "announced": "disclosed", "filed": "disclosed", "net_income_usd": "income",
        "net_profit_parent_cny": "income", "eps_cny": "eps",
    })
    if not f.empty:
        f["symbol"], f["source"] = symbol, table.source
        f["available_utc"] = [after_disclosure(d, currency) for d in f.disclosed]
    return f


def tape(symbol, feed, day, kind):
    quote = dict(symbol=symbol, provider="Alpaca " + feed.upper(), currency="USD")
    table = public_data._us_tape(kind, quote, day)
    data = pd.DataFrame(table.rows, columns=[k for k, _ in table.columns])
    if data.empty:
        return data
    data["symbol"], data["source"] = symbol, table.source
    if kind == "quotes":
        data["size_unit"] = "shares" if "bid_shares" in data else "round_lots"
        data = data.rename(columns={"bid_usd": "bid", "ask_usd": "ask",
                           **{side+"_"+data.size_unit.iloc[0]: side+"_size" for side in ("bid","ask")}})
    return data.sort_values("time_ny", kind="stable")


def news(symbol, start, end, creds):
    params = dict(start=alpaca._utc(start), end=alpaca._utc(end), symbols=symbol,
                  sort="asc", limit=50, include_content="true")
    records = []
    for page in alpaca._pages("/v1beta1/news", params, creds):
        for item in page["news"]:
            if symbol not in item["symbols"]:
                continue
            published = datetime.fromisoformat(item["created_at"])
            updated = datetime.fromisoformat(item["updated_at"])
            if not published.tzinfo or not updated.tzinfo or max(published, updated) > end:
                continue
            headline = str(item["headline"])[:600]
            text = unescape(re.sub(r"<[^>]*>", " ", item.get("content") or item.get("summary") or ""))
            text = " ".join(text.split())[:30000]
            records.append(dict(available_utc=alpaca._utc(max(published, updated)),
                                published_utc=alpaca._utc(published), symbol=symbol, headline=headline,
                                **language(headline + " " + text), source=str(item["source"])[:80],
                                article_id=int(item["id"]), body=text))
    return pd.DataFrame(records)


def hk_reports(symbol):
    code = symbol[2:] + ".HK"
    params = dict(reportName="RPT_HKF10_FN_MAININDICATOR", columns="ALL",
                  filter=f'(SECUCODE="{code}")', pageSize=100, pageNumber=1,
                  sortTypes="-1", sortColumns="REPORT_DATE", source="F10", client="PC")
    url = "https://datacenter.eastmoney.com/securities/api/data/v1/get?" + urlencode(params)
    rows = []
    for r in json.loads(public_data._read(url))["result"]["data"]:
        if r["SECUCODE"] != code:
            raise ValueError("symbol")
        def number(key, scale=1):
            x = public_data._number(r.get(key), signed=True)
            return None if x is None else x / scale
        rows.append(dict(period_end=public_data._iso(r["REPORT_DATE"]), symbol=symbol,
                         form=r["REPORT_TYPE"], currency=r["CURRENCY"],
                         income=number("HOLDER_PROFIT"), profit_yoy=number("HOLDER_PROFIT_YOY",100),
                         eps=number("BASIC_EPS"), roe_ytd=number("ROE_AVG",100), pe_ttm=number("PE_TTM"),
                         source="东方财富", available_utc=alpaca._utc(now())))
    return pd.DataFrame(rows)


def china_book(symbol):
    """Public five-level sample. Retain vendor quantities without assuming a lot size."""
    if not re.fullmatch(r"(SH|SZ)[0-9]{6}", symbol):
        raise ValueError("market")
    code = symbol.lower()
    payload = public_data._read("https://qt.gtimg.cn/q=" + code, limit=32000, accept="*/*")
    raw = payload.decode("gb18030").strip()
    parts = raw.split("~")
    if not raw.startswith('v_' + code + '="') or len(parts)<31 or parts[2]!=symbol[2:]:
        raise ValueError("symbol")
    t = datetime.strptime(parts[30], "%Y%m%d%H%M%S").replace(tzinfo=ZoneInfo("Asia/Shanghai"))
    if t > now() + timedelta(minutes=2):
        raise ValueError("time")
    values = [public_data._number(v) for v in parts[9:29]]
    bids, asks = values[:10:2], values[10::2]
    bs, az = values[1:10:2], values[11::2]
    if (any(v is None or v <= 0 for v in bids+asks) or any(v is None or v<0 for v in bs+az)
            or sorted(bids, reverse=True)!=bids or sorted(asks)!=asks
            or bids[0]>=asks[0] or not bs[0] or not az[0]):
        return pd.DataFrame()
    row = dict(time_cn=t.isoformat(), symbol=symbol, bid=bids[0], bid_size=bs[0],
               ask=asks[0], ask_size=az[0], source="腾讯财经", size_unit="来源原始单位",
               spread_bps=(asks[0]-bids[0])*20000/(asks[0]+bids[0]),
               imbalance=(bs[0]-az[0])/(bs[0]+az[0]),
               depth_imbalance=(sum(bs)-sum(az))/(sum(bs)+sum(az)), available_utc=alpaca._utc(now()))
    for i in range(1,5):
        for key, series in (("bid",bids),("ask",asks),("bid_size",bs),("ask_size",az)):
            row[key+str(i+1)] = series[i]
    return pd.DataFrame([row])


def announcements(symbol):
    market = {"SH":"1","SZ":"0","HK":"116"}[symbol[:2]]
    params = dict(stock_list=symbol[2:], ann_type="H" if market == "116" else "A",
                  page_index=1, page_size=50, sr=-1)
    url = "https://np-anotice-stock.eastmoney.com/api/security/ann?" + urlencode(params)
    records = []
    for r in json.loads(public_data._read(url))["data"]["list"]:
        if not any(x["stock_code"] == symbol[2:] and str(x["market_code"]) == market
                   for x in r["codes"]):
            continue
        local = datetime.strptime(r["display_time"][:19], "%Y-%m-%d %H:%M:%S")
        published = local.replace(tzinfo=ZoneInfo("Asia/Hong_Kong")) + timedelta(seconds=1)
        if published > now():
            continue
        title = r["title"][:600]
        records.append(dict(available_utc=alpaca._utc(published), symbol=symbol, headline=title,
                            **language(title), source="东方财富公告", article_id=str(r["art_code"])))
    return pd.DataFrame(records)


def macro(series):
    if series not in MACRO:
        raise ValueError("series")
    raw = public_data._read("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + series,
                            accept="text/csv")
    data = pd.read_csv(io.BytesIO(raw), na_values=["."], encoding="utf-8-sig")
    if len(data.columns) != 2 or data.columns[1] != series:
        raise ValueError("schema")
    data.columns = ["day", "value"]
    data["day"] = pd.to_datetime(data.day, format="%Y-%m-%d").dt.strftime("%Y-%m-%d")
    data["value"] = pd.to_numeric(data.value)
    data = data.dropna().sort_values("day")
    data["series"] = series
    data["source"] = "FRED"
    data["change"] = data.value.diff()
    data["change_12m"] = data.value.pct_change(12, fill_method=None) if series == "CPIAUCSL" else None
    # Latest vintage only. Do not backdate revised observations to the economic period.
    data["available_utc"] = alpaca._utc(now())
    return data
