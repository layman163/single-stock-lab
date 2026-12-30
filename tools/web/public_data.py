"""Optional market observations for a completed run. Never used by the simulator."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException
import io
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import market_view


class Unavailable(ValueError):
    """Only locally authored messages are sent back to the page."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


_WEB = build_opener(_NoRedirect)
_SAVE = Lock()
_DATA_ERRORS = (
    TypeError, ValueError, KeyError, IndexError, AttributeError, StopIteration,
    ArithmeticError, RecursionError, csv.Error,
)


def _read(url, *, limit=3_000_000, prefix=False, accept="application/json"):
    # URLs are assembled below from fixed origins and validated identifiers.
    # No browser cookies, credentials, CSV data or portfolio settings are used.
    request = Request(url, headers={
        "User-Agent": "SingleStockLab/0.4 (local research)",
        "Accept": accept,
    })
    try:
        with _WEB.open(request, timeout=12) as response:
            payload = response.read(limit if prefix else limit + 1)
    except HTTPError as exc:
        if exc.code == 429:
            raise Unavailable("来源暂时限流，请稍后重试。") from None
        if exc.code in (401, 403):
            raise Unavailable("来源拒绝了本次查询，其他表格仍可使用。") from None
        if exc.code == 404:
            raise Unavailable("来源没有提供这只股票或所选日期的报告。") from None
        raise Unavailable("来源暂时无法提供数据，请稍后重试。") from None
    except (OSError, HTTPException):
        raise Unavailable("数据请求超时或无法连接，请稍后重试。") from None
    if not payload or len(payload) > limit:
        raise Unavailable("来源返回的文件为空或超出大小限制。")
    return payload


def _number(value, *, whole=False, signed=False):
    if value in (None, "", "-", "--", "N/A", "N.A."):
        return None
    if isinstance(value, str):
        if not re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", value):
            raise ValueError
        value = Decimal(value.replace(",", ""))
    if type(value) not in (int, float, Decimal) or not math.isfinite(value):
        raise ValueError
    if (not signed and value < 0) or abs(value) >= 2**53 or (whole and int(value) != value):
        raise ValueError
    return int(value) if int(value) == value else float(value)


def _iso(stamp):
    value = stamp.removesuffix(" 00:00:00")
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError
    return value


@dataclass
class Table:
    source: str
    note: str
    columns: list
    rows: list


_CHINA = {
    "margin": (
        "RPTA_WEB_RZRQ_GGMX", "SCODE", "DATE",
        ["MARKET", "RZYE", "RQYL", "RZMRE", "RZCHE", "RQMCL", "RQCHL"],
    ),
    "financials": (
        "RPT_LICO_FN_CPD", "SECUCODE", "NOTICE_DATE",
        ["REPORTDATE", "TOTAL_OPERATE_INCOME", "PARENT_NETPROFIT", "BASIC_EPS", "MGJYXJJE"],
    ),
    "holders": (
        "RPT_HOLDERNUM_DET", "SECUCODE", "HOLD_NOTICE_DATE",
        ["END_DATE", "HOLDER_NUM", "TOTAL_A_SHARES"],
    ),
}


def _eastmoney(dataset, symbol, start, end, *, roe=False):
    report, code_key, day_key, fields = _CHINA[dataset]
    if roe:
        fields = [*fields, "WEIGHTAVG_ROE"]
    code = symbol[2:] if code_key == "SCODE" else symbol[2:] + "." + symbol[:2]
    params = dict(
        reportName=report, columns=",".join([code_key, day_key, *fields]),
        filter=f"""({code_key}="{code}")({day_key}>='{start}')({day_key}<='{end}')""",
        pageSize=1000, sortTypes="-1", sortColumns=day_key, source="WEB", client="WEB",
    )
    seen = set()
    for page in range(1, 11):
        url = "https://datacenter-web.eastmoney.com/api/data/v1/get?"
        payload = json.loads(_read(url + urlencode(dict(params, pageNumber=page))))
        result = payload["result"]
        if result is None and payload.get("code") == 9201 and page == 1:
            return
        if not payload.get("success") or not isinstance(result, dict):
            raise ValueError
        for item in result["data"]:
            day = _iso(item[day_key])
            if item[code_key] != code or not start <= day <= end:
                raise ValueError
            key = (day, item.get("END_DATE"), item.get("REPORTDATE"))
            if key in seen:
                raise ValueError
            seen.add(key)
            yield day, item
        if page >= int(result["pages"]):
            return
    raise Unavailable("请求的区间过长，请缩短回测区间。")


def _china(dataset, symbol, start, end):
    values = _eastmoney(dataset, symbol, start, end)
    if dataset == "margin":
        rows = []
        for day, item in values:
            if ("沪" if symbol.startswith("SH") else "深") not in item["MARKET"]:
                raise ValueError
            rows.append([
                day, _number(item["RZYE"]), _number(item["RQYL"], whole=True),
                _number(item["RZMRE"]), _number(item["RZCHE"]),
                _number(item["RQMCL"], whole=True), _number(item["RQCHL"], whole=True),
            ])
        return Table("东方财富", "按交易日统计，实际披露可能更晚。仅覆盖融资融券标的。",
                     [("trade_date", "交易日"), ("margin_balance_cny", "融资余额（元）"),
                      ("short_shares", "融券余量（股）"), ("margin_buy_cny", "融资买入（元）"),
                      ("margin_repaid_cny", "融资偿还（元）"), ("short_sold_shares", "融券卖出（股）"),
                      ("short_repaid_shares", "融券偿还（股）")], rows)
    if dataset == "holders":
        return Table("东方财富", "按公告日筛选。统计日是持有人名册的截止日。",
                     [("announced", "公告日"), ("period_end", "统计日"),
                      ("holders", "股东户数"), ("a_shares", "A 股总股本（股）")],
                     [[day, _iso(r["END_DATE"]), _number(r["HOLDER_NUM"], whole=True),
                       _number(r["TOTAL_A_SHARES"], whole=True)] for day, r in values])
    return Table("东方财富", "按公告日筛选。金额为年初至报告期末累计值，单位为人民币。",
                 [("announced", "公告日"), ("period_end", "报告期末"),
                  ("revenue_cny", "营业总收入（元）"), ("net_profit_parent_cny", "归母净利润（元）"),
                  ("eps_cny", "基本每股收益（元）"), ("operating_cash_per_share_cny", "每股经营现金流（元）")],
                 [[day, _iso(r["REPORTDATE"]), *[
                     _number(r[k], signed=True) for k in _CHINA["financials"][3][1:]
                 ]] for day, r in values])


def _us_short(symbol, start, end):
    url = f"https://api.nasdaq.com/api/quote/{symbol}/short-interest?assetclass=stocks"
    obj = json.loads(_read(url))["data"]
    if not obj:
        raise Unavailable("Nasdaq 暂未提供该股票的空头持仓。")
    if obj["symbol"].upper() != symbol:
        raise ValueError
    rows = []
    for row in (obj.get("shortInterestTable") or {}).get("rows") or []:
        day = datetime.strptime(row["settlementDate"], "%m/%d/%Y").date().isoformat()
        if start <= day <= end:
            days = _number(row.get("daysToCover"))
            rows.append([day, _number(row["interest"], whole=True),
                         _number(row["avgDailyShareVolume"], whole=True),
                         None if days == 999.99 else days])
    return Table("Nasdaq", "按结算日列示，通常每月两次，晚于结算日公布。只显示来源返回的近期记录。",
                 [("settlement_date", "结算日"), ("short_shares", "空头持仓（股）"),
                  ("avg_daily_volume", "日均成交量（股）"), ("days_to_cover", "回补天数")], rows)


# Flow concepts come first. Only values for the same duration in one accession
# are combined. An interim filing often reports both three- and nine-month data.
_FLOWS = {
    "revenue_usd": ("营业收入", "RevenueFromContractWithCustomerExcludingAssessedTax",
                    "Revenues", "SalesRevenueNet"),
    "net_income_usd": ("净利润", "NetIncomeLoss", "ProfitLoss"),
    "operating_cash_usd": ("经营现金流", "NetCashProvidedByUsedInOperatingActivities"),
    "capex_usd": ("购建固定资产", "PaymentsToAcquirePropertyPlantAndEquipment"),
    "repurchases_usd": ("回购普通股支出", "PaymentsForRepurchaseOfCommonStock"),
    "research_usd": ("研发支出", "ResearchAndDevelopmentExpense"),
}
_BALANCES = {
    "assets_usd": ("总资产", "Assets"),
    "liabilities_usd": ("总负债", "Liabilities"),
    "cash_usd": ("现金及等价物", "CashAndCashEquivalentsAtCarryingValue"),
    "inventory_usd": ("存货", "InventoryNet"),
}


def _sec(symbol, start, end, *, ratios=False):
    symbols = json.loads(_read("https://www.sec.gov/files/company_tickers.json"))
    matches = {int(x["cik_str"]) for x in symbols.values()
               if x["ticker"] == symbol.replace(".", "-")}
    if len(matches) != 1:
        raise Unavailable("SEC 无法唯一匹配此代码的公司，已跳过财报。")
    cik = matches.pop()
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    facts = json.loads(_read(url, limit=25_000_000))
    if int(facts["cik"]) != cik:
        raise ValueError
    gaap = facts["facts"].get("us-gaap", {})
    groups = defaultdict(list)
    concepts = {**_FLOWS, **_BALANCES}
    if ratios:
        concepts.update(equity=("股东权益", "StockholdersEquity"),
                        eps=("基本每股收益", "EarningsPerShareBasic"))
    for field, (_, *tags) in concepts.items():
        for tag in tags:
            unit = "USD/shares" if field == "eps" else "USD"
            for row in gaap.get(tag, {}).get("units", {}).get(unit, []):
                if row["form"] not in ("10-Q", "10-K") or not start <= row["filed"] <= end:
                    continue
                period_end = _iso(row["end"])
                filed = _iso(row["filed"])
                age = date.fromisoformat(filed) - date.fromisoformat(period_end)
                if not 0 <= age.days < 365:
                    continue
                since = None
                if field in _FLOWS or field == "eps":
                    since = _iso(row["start"])
                    span = date.fromisoformat(period_end) - date.fromisoformat(since)
                    if not 0 <= span.days <= 380:
                        continue
                groups[filed, row["form"], row["accn"]].append(
                    (period_end, since, field, _number(row["val"], signed=True))
                )
    rows = []
    for (filed, form, accession), items in groups.items():
        period_end = max(entry[0] for entry in items)
        since = min((s for d, s, _, _ in items if d == period_end and s), default=None)
        values = {}
        for day, begin, key, val in items:
            if day == period_end and (not begin or begin == since):
                values.setdefault(key, val)
        if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession):
            raise ValueError
        rows.append([filed, form, since, period_end, *(values.get(k) for k in concepts), accession])
    return Table("SEC EDGAR", "仅含美元 10-Q、10-K 原始申报。按提交日筛选，流量取所列期间，余额取期末。",
                 [("filed", "提交日"), ("form", "表格"), ("period_start", "期间起点"),
                  ("period_end", "报告期末"), *((k, v[0]) for k, v in concepts.items()),
                  ("accession", "申报编号")], rows)


_SFC_INDEX = (
    "https://www.sfc.hk/en/Regulatory-functions/Market/Short-position-reporting/"
    "Aggregated-reportable-short-positions-of-specified-shares"
)
_SFC_LINK = re.compile(
    r'href="(https://www\.sfc\.hk/-/media/EN/pdf/spr/(\d{4})/(\d\d)/(\d\d)/'
    r'Short_Position_Reporting_Aggregated_Data_(\d{8})\.csv(?:\?rev=[\da-f]+)?)"', re.I
)
_REPORTS = ThreadPoolExecutor(max_workers=3, thread_name_prefix="SFC-reports")


def _sfc_report(job):
    day, url, symbol = job
    raw = _read(url, accept="text/csv,*/*").decode("utf-8-sig")
    reader = csv.reader(io.StringIO(raw))
    header = next(reader, [])
    if (len(header) < 5 or header[:2] != ["Date", "Stock Code"]
            or "Shares" not in header[3] or "HK$" not in header[4]):
        raise ValueError
    for record in reader:
        if len(record) >= 5 and record[1].strip().zfill(5) == symbol[2:]:
            if datetime.strptime(record[0], "%d/%m/%Y").date().isoformat() != day:
                raise ValueError
            return [day, _number(record[3], whole=True), _number(record[4])]
    return None


def _hk_short(symbol, start, end):
    index = _read(_SFC_INDEX, accept="text/html").decode("utf-8")
    links = {}
    for url, year, month, day, stamp in _SFC_LINK.findall(index):
        if year + month + day == stamp:
            links[_iso(f"{year}-{month}-{day}")] = url
    if not links:
        raise ValueError
    dates = sorted((d for d in links if start <= d <= end), reverse=True)[:6]
    jobs = ((day, links[day], symbol) for day in dates)
    rows = [row for row in _REPORTS.map(_sfc_report, jobs) if row is not None]
    return Table("香港证监会", "区间内最近 6 期周报。仅统计达到申报门槛的淡仓，报告日晚于持仓统计日。",
                 [("position_date", "统计日"), ("reported_short_shares", "须申报淡仓（股）"),
                  ("reported_short_hkd", "须申报淡仓（港元）")], rows)


def _hk_options(symbol, end):
    stamp = date.fromisoformat(end)
    url = f"https://www.hkex.com.hk/eng/stat/dmstat/dayrpt/dqe{stamp:%y%m%d}.htm"
    # The summary precedes the very large contract-by-contract section.
    data = _read(url, limit=120_000, prefix=True, accept="text/html").decode("latin1")
    month = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()[stamp.month - 1]
    if not re.search(rf"STOCK OPTIONS DAILY MARKET REPORT AS AT\s+0?{stamp.day} {month} {stamp.year}\b", data):
        raise Unavailable("港交所暂无本次区间末日的期权日报。")
    if "SUMMARY OPEN INTEREST" not in data:
        raise ValueError
    rows = []
    for line in data.splitlines():
        match = re.fullmatch(rf"([A-Z0-9]{{2,6}})\s+.+?\({symbol[2:]}\)\s+(.+)", line.strip())
        if not match:
            continue
        counts = [_number(v, whole=True) for v in match[2].split()[:6]]
        total, calls, puts, oi, call_oi, put_oi = counts
        if total != calls + puts or oi != call_oi + put_oi:
            raise ValueError
        rows.append([end, match[1], oi, call_oi, put_oi, total, calls, puts])
    return Table("香港交易所", "回测末日的股票期权日报，单位为合约张数。不同期权类别分行列示。",
                 [("as_of", "交易日"), ("hkats", "期权代码"), ("open_interest", "未平仓量"),
                  ("call_oi", "认购持仓"), ("put_oi", "认沽持仓"), ("volume", "成交量"),
                  ("call_volume", "认购成交"), ("put_volume", "认沽成交")], rows)


def _venue(value):
    if value in (None, "", " "):
        return None
    if not re.fullmatch(r"[A-Z0-9]{1,4}", value):
        raise ValueError
    return value


def _us_tape(dataset, quote, end):
    import alpaca_feed
    import alpaca_local
    import minute_feed

    symbol = quote["symbol"]
    feed = quote["provider"].split()[-1].lower()
    credentials, configured, _, paused = alpaca_local._read_profile()
    if not credentials or configured != feed or feed not in ("sip", "iex"):
        raise Unavailable("请连接与这次回测相同的 Alpaca 行情源。")
    if paused:
        raise Unavailable("Alpaca 请求暂时受限，请稍后再试。")
    day = date.fromisoformat(end)
    bounds = minute_feed._sessions(day, day).get(day)
    if not bounds:
        raise Unavailable("回测结束日没有可用的美股常规交易时段。")
    opening, close = bounds
    params = dict(start=alpaca_feed._utc(opening), end=alpaca_feed._utc(close),
                  feed=feed, sort="desc", limit=200, asof="-")
    try:
        # One page by design. Never download a full day of high-frequency ticks.
        payload = alpaca_feed._get(f"/v2/stocks/{symbol}/{dataset}", params, credentials)
    except alpaca_feed.AlpacaError as exc:
        if exc.kind == "permission":
            raise Unavailable("当前 Alpaca 行情权限不含这组数据。") from None
        raise Unavailable(alpaca_local._problem(exc)) from None
    if payload["symbol"] != symbol:
        raise ValueError
    rows = []
    for item in (payload[dataset] or [])[:200]:
        stamp = item["t"]
        dt = datetime.fromisoformat(stamp)
        if not dt.tzinfo or not opening <= dt <= close:
            raise ValueError
        # Python datetimes stop at microseconds. Preserve the feed's nanoseconds.
        frac = re.search(r"\.(\d{1,9})(?:Z|[+-]\d\d:\d\d)$", stamp)
        fraction = (frac[1] if frac else "").ljust(9, "0")
        local = dt.astimezone(alpaca_feed._NY).strftime("%Y-%m-%d %H:%M:%S") + "." + fraction
        tape = _venue(item.get("z"))
        if dataset == "quotes":
            rows.append([
                local, _number(item["bp"]), _number(item["bs"], whole=True),
                _number(item["ap"]), _number(item["as"], whole=True),
                _venue(item.get("bx")), _venue(item.get("ax")), tape,
            ])
        else:
            rows.append([
                local, _number(item["p"]), _number(item["s"]), _venue(item.get("x")), tape,
            ])
    note = "仅取回测结束日常规交易时段的最后一页，最多 200 条。"
    columns = [("time_ny", "纽约时间")]
    if dataset == "trades":
        return Table(quote["provider"], note + "来源未标记主动买卖方向。",
                     columns + [("price_usd", "成交价（美元）"), ("size_shares", "成交量（股）"),
                                ("exchange", "交易场所代码"), ("tape", "市场分组（Tape）")], rows)
    unit, key = ("股", "shares") if end >= "2025-11-03" else ("整手", "round_lots")
    return Table(quote["provider"], note + "仅显示最优报价，价格为 0 表示该侧没有有效报价。",
                 columns + [("bid_usd", "买一价（美元）"), ("bid_" + key, f"买一量（{unit}）"),
                            ("ask_usd", "卖一价（美元）"), ("ask_" + key, f"卖一量（{unit}）"),
                            ("bid_exchange", "买方交易所"), ("ask_exchange", "卖方交易所"),
                            ("tape", "市场分组（Tape）")], rows)


def _fetch(dataset, quote, start, end):
    symbol, currency = quote["symbol"], quote["currency"]
    if dataset not in market_view.sources(quote):
        raise Unavailable("不支持该市场数据。")
    if dataset in market_view.ALPACA:
        return _us_tape(dataset, quote, end)
    if currency == "CNY":
        return _china(dataset, symbol, start, end)
    if currency == "HKD":
        if dataset == "options":
            return _hk_options(symbol, end)
        return _hk_short(symbol, start, end)
    if dataset == "short":
        return _us_short(symbol, start, end)
    return _sec(symbol, start, end)


def load(folder, dataset, quote, start, end):
    """Publish only complete tables, separately from prices, signals and balances."""
    try:
        table = _fetch(dataset, quote, start, end)
        table.rows.sort(key=lambda r: r[0], reverse=True)
        if any(len(r) != len(table.columns) or not start <= r[0][:10] <= end for r in table.rows):
            raise ValueError
    except Unavailable:
        raise
    except _DATA_ERRORS:
        raise Unavailable("数据格式、日期或股票代码无法核实，未写入报告。") from None
    except (ImportError, OSError, HTTPException, RuntimeError):
        raise Unavailable("暂时无法取得这组数据，请稍后重试。") from None
    fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if table.rows:
        target = folder / (dataset + ".csv")
        with _SAVE, TemporaryDirectory(dir=folder) as staging:
            tmp = Path(staging) / target.name
            with tmp.open("x", encoding="utf-8-sig", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["symbol", *(k for k, _ in table.columns), "source", "fetched_utc"])
                for row in table.rows:
                    writer.writerow([quote["symbol"], *row, table.source, fetched])
            tmp.replace(target)
    return dict(source=table.source, note=table.note, columns=table.columns,
                rows=table.rows, fetched=fetched)
