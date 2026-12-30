"""Fetch complete daily bars only. Feed stocklab unadjusted prices and explicit events."""

from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from urllib.error import HTTPError
from http.client import HTTPException
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import csv
import io
import json
import re
import time

from stocklab.market import FIELDS
from stocklab import random_data
import alpaca_local
import bar_rules
import strategy_params


class QuoteError(ValueError):
    pass


CACHE = Path(__file__).resolve().parents[2] / "cache" / "daily"
LOCK = Lock()


BENCHMARKS = {
    "USD": ("us.INX", "SPX", "标普 500"),
    "CNY": ("sh000300", "CSI300", "沪深 300"),
    "HKD": ("hkHSI", "HSI", "恒生指数"),
}
HOURS = {
    "USD": ("America/New_York", 16),
    "HKD": ("Asia/Hong_Kong", 16),
    "CNY": ("Asia/Shanghai", 15),
}


def cutoff(currency):
    zone, hour = HOURS[currency]
    now = datetime.now(ZoneInfo(zone))
    # Conservative on early closes. Never use an intraday candle.
    prior = (now.hour, now.minute) < (hour, 30)
    return (now.date() - timedelta(days=prior)).isoformat()


def normalize(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 20:
        raise QuoteError("请输入股票代码，例如 AAPL、600519 或 00700。")
    text = value.strip().upper()
    if text.startswith(random_data.PREFIX):
        raise QuoteError("RANDMUxDy 为合成日线，只能用于回测，不能用于实时监控或在线行情查询。")
    m = re.fullmatch(r"(?:(SH|SS|SZ|HK)\.?([0-9]{1,6})|([0-9]{1,6})(?:\.(SH|SS|SZ|HK))?)", text)
    if m:
        prefix, number, bare, suffix = m.groups()
        number, market = number or bare, prefix or suffix
        if not market:
            if len(number) <= 5:
                market = "HK"
            elif number[0] in "56":
                market = "SH"
            elif number[0] in "013":
                market = "SZ"
        if market == "HK" and len(number) <= 5:
            return "HK" + number.zfill(5), "HKD"
        if market in ("SH", "SS", "SZ") and len(number) == 6:
            if (market == "SZ" and number.startswith("2")) or (
                market != "SZ" and number.startswith("9")
            ):
                raise QuoteError("此入口不支持 B 股，请输入沪深 A 股、美股或港股代码。")
            return ("SH" if market == "SS" else market) + number, "CNY"
        raise QuoteError("暂支持沪深 A 股、港股和美股，请检查代码和交易所后缀。")
    text = text.removesuffix(".US").replace("-", ".")
    if re.fullmatch(r"[A-Z][A-Z0-9]{0,8}(?:\.[A-Z])?", text):
        return text, "USD"
    raise QuoteError("股票代码格式有误，可输入 AAPL、600519、000001.SZ 或 0700.HK。")


def read_url(url, timeout=6):
    try:
        with urlopen(
            Request(url, headers={"User-Agent": "SingleStockLab/0.2 (local research)"}),
            timeout=timeout,
        ) as response:
            data = response.read(3_000_000)
            if not data or len(data) >= 3_000_000:
                raise QuoteError("行情源未返回可用数据，请稍后重试。")
            return data
    except (OSError, HTTPException) as exc:
        raise QuoteError("行情源暂时无法连接，请检查网络后重试。") from exc


def provider_symbol(symbol, currency):
    if currency != "USD":
        return symbol[:2].lower() + symbol[2:]
    # Ask for this exact ticker. Ambiguous partial matches must never be traded.
    raw = read_url("https://qt.gtimg.cn/q=us" + symbol).decode("gb18030", "replace")
    fields = raw.split("~")
    if len(fields) < 4 or not re.fullmatch(re.escape(symbol) + r"\.[A-Z]{1,5}", fields[2]):
        raise QuoteError(f"未找到美股 {symbol}，请检查代码和上市市场。")
    return "us" + fields[2]


def payments(symbol, dates, etf):
    # Only use exact matches for dates. Prices and per-share amounts are from
    # the SAME unadjusted series, never from a split-adjusted dividend table.
    try:
        page = read_url("https://dividendhistory.org/payout/" + symbol + "/", 3).decode(
            "utf-8", "replace"
        )
    except QuoteError:
        page = ""
    records = dict(
        re.findall(
            r"<tr(?: hidden)?><td>(\d{4}-\d{2}-\d{2})</td><td>(\d{4}-\d{2}-\d{2})</td>", page
        )
    )
    matched = {d: (p, "DividendHistory.org") for d, p in records.items() if d in dates and p >= d}
    if dates - matched.keys():
        try:
            kind = "e" if etf else "s"
            data = json.loads(
                read_url(f"https://stockanalysis.com/api/symbol/{kind}/{symbol}/dividend", 3)
            )
            for item in data["data"]["history"]:
                d, p = item["dt"], item["pay"]
                if d in dates and d not in matched and p and p >= d:
                    matched[d] = (date.fromisoformat(p).isoformat(), "Stock Analysis")
        except (ValueError, TypeError, KeyError):
            pass
    return matched


def primary(symbol, currency, last, index=False):
    code = BENCHMARKS[currency][0] if index else provider_symbol(symbol, currency)
    endpoint = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param="
    raw = read_url(f"{endpoint}{code},day,2000-01-01,{last},2000,")
    return parse(symbol, currency, last, index, code, json.loads(raw))


def parse(symbol, currency, last, index, code, root):
    info = root.get("data")
    item = info.get(code) if isinstance(info, dict) else None
    if not item or not item.get("day"):
        raise QuoteError(f"没有找到 {symbol} 的历史日线，请检查股票代码。")
    qt = (item.get("qt") or {}).get(code) or []
    if len(qt) > 2 and qt[2].upper() != code[2:].upper():
        raise QuoteError("返回代码与请求不符，已停止回测。")
    quoted = {v for v in qt if isinstance(v, str) and v in HOURS}
    if not index and quoted and currency not in quoted:
        raise QuoteError("证券计价币种与市场不符，已停止回测。")
    name = qt[1][:42] if len(qt) > 1 and qt[1] else symbol
    rows = []
    for fields in item["day"]:
        day = date.fromisoformat(fields[0]).isoformat()
        if day > last:
            continue
        if rows and day <= rows[-1][0]:
            raise QuoteError("行情日期重复或顺序异常，请稍后重试。")
        op, close, high, low, volume = map(Decimal, fields[1:6])
        if volume == 0:  # Suspensions and provider placeholders.
            continue
        if (
            not all(x.is_finite() for x in [op, high, low, close, volume])
            or volume < 0
            or not (0 < low <= min(op, close) <= max(op, close) <= high)
        ):
            raise QuoteError(f"{symbol} 在 {day} 的价格或成交量异常，已停止回测。")
        multiplier = 100 if currency == "CNY" and not symbol.startswith(("SH688", "SH689")) else 1
        event = fields[6] if len(fields) > 6 and isinstance(fields[6], dict) else {}
        rows.append((day, op, high, low, close, int(volume * multiplier), event))
    if len(rows) < 2:
        raise QuoteError("可用的已收盘行情不足两个交易日。")
    pay = {}
    distributions = {row[0] for row in rows if row[-1].get("FHcontent")}
    if not index and currency == "USD" and distributions:
        pay = payments(symbol, distributions, "ETF" in name.upper())
    return name, rows, pay, "腾讯财经", ""


def store(symbol, currency, last, info, index=False, fetched=None):
    name, rows, pay, provider, note = info
    fetched = fetched or datetime.now().astimezone().isoformat(timespec="seconds")
    saved = dict(
        symbol=symbol,
        currency=currency,
        cutoff=last,
        index=index,
        name=name,
        rows=rows,
        pay=pay,
        provider=provider,
        note=note,
        fetched=fetched,
    )
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    filename = ("index-" if index else "") + symbol + ".json"
    with NamedTemporaryFile(mode="w", dir=CACHE, delete=False, encoding="utf8") as stream:
        json.dump(saved, stream, ensure_ascii=False, default=str, separators=(",", ":"))
    Path(stream.name).replace(CACHE / filename)
    return fetched


def backup(symbol, currency, last):
    if currency == "USD":
        import usbackup as source
    elif currency == "CNY":
        import cnbackup as source
    else:
        import hkbackup as source
    rows, pay, note = source.load(symbol, last)
    if len(rows) < 2:
        raise QuoteError("历史数据不足。")
    name = symbol
    if currency == "USD":
        try:
            matches = json.loads(read_url("https://stockanalysis.com/api/search?q=" + symbol, 2))
            for match in matches["data"]:
                if match.get("s") == symbol and match.get("t") in ("s", "e") and match.get("n"):
                    name = str(match["n"])[:42]
                    break
        except (ValueError, TypeError, KeyError, AttributeError):
            pass  # A name lookup is optional. Daily prices were already validated.
    return name, rows, pay, source.PROVIDER, note


def history(symbol, currency, last, index=False):
    """Never splice prices from different providers. Keep existing paths for HK/CN and indices."""
    if currency != "USD" or index:
        return _existing_history(symbol, currency, last, index)
    alpaca, reason = alpaca_local.history(symbol, last)
    if alpaca is not None:
        # A previously cached company name is local metadata, not a source of prices.
        try:
            previous = json.loads((CACHE / (symbol + ".json")).read_text(encoding="utf8"))
            if (
                previous.get("symbol") == symbol
                and previous.get("currency") == "USD"
                and previous.get("name")
            ):
                return (str(previous["name"])[:42], *alpaca[1:])
        except (OSError, ValueError, AttributeError):
            pass
        return alpaca
    try:
        result = _existing_history(symbol, currency, last)
    except QuoteError as exc:
        if reason:
            raise QuoteError(reason + str(exc)) from None
        raise
    if reason:
        name, rows, pay, provider, note, fetched, cached = result
        notice = reason + f"本次使用{provider}日线。"
        return name, rows, pay, provider, notice + note, fetched, cached
    return result


def _existing_history(symbol, currency, last, index=False):
    # Limit requests to the quote service. Persist settled trading days, never
    # imported CSV files or trading parameters. Retry incomplete days after 30 min.
    with LOCK:
        filename = ("index-" if index else "") + symbol + ".json"
        old = None
        try:
            entry = json.loads((CACHE / filename).read_text(encoding="utf8"))
            if (entry["symbol"], entry["currency"], entry["index"]) == (symbol, currency, index):
                rows = [(r[0], *map(Decimal, r[1:5]), *r[5:]) for r in entry["rows"]]
                age = time.time() - datetime.fromisoformat(entry["fetched"]).timestamp()
                if 0 <= age < 7 * 86400 and rows[-1][0] <= last:
                    old = (
                        entry["name"],
                        rows,
                        entry["pay"],
                        entry["provider"],
                        entry["note"],
                        entry["fetched"],
                    )
                    if entry["cutoff"] == last and (rows[-1][0] == last or age < 1800):
                        return (*old, True)
        except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
            pass
        CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
        pause = CACHE / ".cooldown"
        try:
            if pause.exists() and time.time() - pause.stat().st_mtime < 900:
                raise QuoteError("主行情源暂时不可用。")
            info = primary(symbol, currency, last, index)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            cause = exc.__cause__
            if isinstance(cause, HTTPError) and cause.code in (403, 429, 501):
                pause.touch()
            try:
                if index and currency != "CNY":
                    raise QuoteError("基准不可用。")
                info = backup("SH000300" if index else symbol, currency, last)
            except (
                ImportError,
                OSError,
                HTTPException,
                ValueError,
                ArithmeticError,
                KeyError,
                TypeError,
                IndexError,
                AttributeError,
            ):
                if old:
                    return (*old, True)
                if index:
                    raise QuoteError("无法获取市场基准，请稍后重试或取消「基准趋势」。") from exc
                raise QuoteError(f"未取得 {symbol} 的历史日线，请核对代码或稍后重试。") from exc
        fetched = store(symbol, currency, last, info, index)
        return (*info, fetched, False)


def event_details(day, evt, currency, pay):
    """Dividend is denominated per share held immediately before the action."""
    cash, ratio = Decimal(0), Decimal(1)
    dist = (evt.get("FHcontent") or "").strip()
    change = (evt.get("hgcgContent") or "").strip()
    if change:
        m = re.fullmatch(r"每([0-9.]+)股(?:拆分|合并)成([0-9.]+)股", change)
        if not m:
            raise QuoteError(f"{day} 存在无法识别的拆合股，请改选该日之后的区间。")
        ratio = Decimal(m[2]) / Decimal(m[1])
    if currency == "CNY":
        if "配股" in dist or "配售" in dist:
            raise QuoteError(f"{day} 涉及配股，暂不能可靠地模拟，请改选更晚的区间。")
        for qty in re.findall(r"(?:转增?|送)([0-9.]+)股", dist):
            ratio += Decimal(qty) / 10
        m = re.search(r"派([0-9.]+)元", dist)
        cash = Decimal(evt.get("fh_sh") or (m[1] if m else "0")) / 10
    else:
        suffix = "美元" if currency == "USD" else "港元"
        amounts = re.findall(r"([0-9]+(?:\.[0-9]+)?)" + suffix, dist)
        cash = sum(map(Decimal, amounts), Decimal(0))
    if ratio <= 0 or cash < 0:
        raise QuoteError(f"{day} 公司行动数据异常。")
    unknown = bool(dist and not cash and ratio == 1)
    payment = (pay[day][0] if day in pay else evt.get("paixiri")) or ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", payment) or payment < day:
        payment = ""
    return ratio, cash, payment, unknown


def as_csv(symbol, rows, currency, pay, start, end, notes, index=False, factors=None):
    # Back-scale only non-integer share actions the native ledger cannot express.
    # Do not include actions beyond the selected end (no look-ahead).
    out = []
    factor = Decimal(1)
    estimated = ignored = adjusted = 0
    matched = set()
    for day, op, high, low, close, volume, evt in reversed(rows):
        if day > end:
            continue
        if factors is not None and factor != 1:
            factors[day] = factor
        try:
            ratio, cash, payment, unknown = event_details(day, {} if index else evt, currency, pay)
        except QuoteError:
            if day > start:
                raise
            out.append(
                [
                    symbol,
                    day,
                    *[round(v / factor, 8) for v in (op, high, low, close)],
                    volume,
                    1,
                    0,
                    "",
                ]
            )
            notes.append(f"{day} 之前的行情存在不支持的公司行动，已缩短指标预热区间")
            break
        if not index and day > start:
            ignored += int(unknown)
            estimated += int(bool(cash and not payment))
            if cash and payment and day in pay:
                matched.add(pay[day][1])
        prices = [round(v / factor, 8) for v in (op, high, low, close)]
        if ratio != int(ratio):
            factor *= ratio
            adjusted += int(day > start)
            ratio = Decimal(1)
        # A split and dividend on the same date: engine pays on post-split shares.
        div = round(cash / (factor * ratio), 8)
        out.append([symbol, day, *prices, volume, int(ratio), div, (payment or day) if div else ""])
    out.reverse()
    for before, after in zip(out, out[1:]):
        gap = after[2] * after[7] / before[5]
        if gap < Decimal("0.38") or gap > Decimal("3.0"):
            raise QuoteError(f"{after[1]} 价格跳变过大，无法确认拆股信息，已停止回测。")
    if estimated:
        notes.append(f"{estimated} 笔分红缺少支付日，按除息日到账")
    if ignored:
        notes.append(f"{ignored} 笔实物或未识别的分派未计入收益")
    if adjusted:
        notes.append(f"{adjusted} 次非整数股本变动按变动后股数折算历史价格和每股分红")
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(out)
    return buf.getvalue(), matched


def daily_benchmark(body):
    names = body.get("rules", [])
    params = body.get("strategy_params", {})
    market = next((p for key, p in strategy_params.leaves(params) if key == "market"), None)
    if market is None and "market" not in names and "all" not in names:
        return False
    mode = (market or {}).get("mode")
    return body.get("timeframe", "1Day") == "1Day" or (
        mode == "calendar" if mode else not bar_rules.plan(body)
    )


def prepare_random(body):
    symbol = body["ticker"].strip().upper()
    try:
        up, down = random_data.parse(symbol)
    except ValueError as exc:
        raise QuoteError("代号须为 RANDMUxDy（例如 RANDMU2D1），上涨 0–100%，下跌 0–小于100%，最长15位。") from exc
    if body.get("timeframe", "1Day") != "1Day":
        raise QuoteError("随机行情仅支持日线，不生成虚假的分时行情。")
    try:
        records = random_data.rows(symbol)
    except ValueError as exc:
        raise QuoteError("随机价格超出可回测范围，请缩小涨跌幅。") from exc
    dates = [r[1] for r in records]
    if body.get("start") or body.get("end"):
        left = bisect_left(dates, date.fromisoformat(body["start"]).isoformat())
        right = bisect_right(dates, date.fromisoformat(body["end"]).isoformat()) - 1
    else:
        years = body.get("years", 0)
        if type(years) is not int or years not in (0, 1, 3, 5):
            raise QuoteError("请选择近一年、三年、五年或全部区间。")
        target = date.fromisoformat(dates[-1]).replace(year=int(dates[-1][:4]) - years)
        left = bisect_left(dates, target.isoformat()) if years else 0
        right = len(dates) - 1
    if not 0 <= left < right < len(dates):
        raise QuoteError("所选日期没有足够的合成行情。")
    start, end = dates[left], dates[right]
    quote = dict(symbol=symbol, name="随机合成行情", currency="USD", provider="RANDMU · 合成日线",
                 synthetic=True, seed=random_data.DEFAULT_SEED, cached=False, latest=dates[-1],
                 close=float(records[right][5]), fetched="固定种子生成", payment_sources=[],
                 benchmark_name=None, notes=[
                     f"初始价格100；每日收盘收益均匀分布于 -{down}% 至 +{up}%；种子42",
                     "合成周一至周五日线，非真实行情；成交量固定，零股息及拆股",
                 ])
    benchmark = None
    if daily_benchmark(body):
        benchmark = random_data.text(random_data.rows("RANDMU1D1", seed=random_data.DEFAULT_SEED+1)[:right+1], "RANDINDEX")
        quote.update(benchmark_name="独立合成基准 RANDINDEX（±1%）", benchmark_provider="RANDMU · 合成日线")
    return dict(body, prices=random_data.text(records[:right+1]), benchmark=benchmark,
                start=start, end=end, _factors={}, _activity={}), quote, dates


def prepare(body):
    ticker = body.get("ticker")
    if isinstance(ticker, str) and ticker.strip().upper().startswith(random_data.PREFIX):
        return prepare_random(body)
    symbol, currency = normalize(body["ticker"])
    end_limit = cutoff(currency)
    return from_history(body, symbol, currency, end_limit, history(symbol, currency, end_limit))


def from_history(body, symbol, currency, end_limit, series):
    """Use the same corporate actions, price checks and dates for local and online bars."""
    name, rows, pay, provider, note, fetched, cached = series
    dates = [row[0] for row in rows]
    notes = [note] if note else []
    if (
        cached
        and date.fromisoformat(end_limit) > datetime.fromisoformat(fetched).date()
        and not provider.startswith("Alpaca ")
    ):
        notes.append("行情更新暂不可用，使用此前缓存")
    intraday = body.get("timeframe", "1Day") != "1Day"
    if body.get("start") or body.get("end"):
        requested = [date.fromisoformat(body[k]).isoformat() for k in ("start", "end")]
        left, right = bisect_left(dates, requested[0]), bisect_right(dates, requested[1]) - 1
        if not 0 <= left <= right < len(dates) or (left == right and not intraday):
            raise QuoteError("所选日期没有足够的行情，请使用近一年或全部区间。")
        if [dates[left], dates[right]] != requested:
            notes.append("起止日已向区间内的可用交易日对齐")
    elif intraday and "years" not in body:
        count = body.get("days", 60)
        if type(count) is not int or count not in (0, 5, 20, 60):
            raise QuoteError("请选择近 5、20、60 个交易日或全部区间。")
        left, right = max(0, len(dates) - count) if count else 0, len(dates) - 1
    else:
        years = body.get("years", 3)
        if type(years) is not int or years not in (0, 1, 3, 5):
            raise QuoteError("请选择近一年、三年、五年或全部区间。")
        left, right = 0, len(dates) - 1
        if years:
            end_day = date.fromisoformat(dates[-1])
            try:
                target = end_day.replace(year=end_day.year - years)
            except ValueError:
                target = end_day.replace(year=end_day.year - years, day=28)
            left = bisect_left(dates, target.isoformat())
            if (date.fromisoformat(dates[0]) - target).days > 7:
                notes.append(f"历史不足 {years} 年，已使用全部 {len(dates)} 个交易日")
    start, end = dates[left], dates[right]
    if (date.fromisoformat(end_limit) - date.fromisoformat(dates[-1])).days > 8:
        notes.append("最新可用日线距今超过 8 天，请留意停牌或行情延迟")
    factors = {}
    prices, matched = as_csv(symbol, rows, currency, pay, start, end, notes, factors=factors)
    quote = dict(
        symbol=symbol,
        name=name,
        currency=currency,
        provider=provider,
        cached=cached,
        latest=dates[-1],
        close=float(rows[right][4]),
        fetched=fetched,
        payment_sources=sorted(matched),
        benchmark_name=None,
        notes=notes,
    )
    benchmark = None
    if daily_benchmark(body):
        code, index_id, title = BENCHMARKS[currency]
        if symbol.lower() == code:
            raise QuoteError("个股和基准不能相同，请取消基准趋势策略。")
        _, refs, _, benchmark_provider, _, _, _ = history(index_id, currency, end_limit, True)
        days = {r[0] for r in refs}
        if any(d not in days for d in dates[left : right + 1]):
            raise QuoteError(f"{title} 缺少对应交易日，请缩短区间或移除「基准趋势」。")
        benchmark, _ = as_csv(index_id, refs, currency, {}, start, end, notes, True)
        quote["benchmark_name"] = title
        quote["benchmark_provider"] = benchmark_provider
    activity = {}
    if not intraday and provider in ("Alpaca SIP", "Alpaca IEX"):
        activity = {r[0]: r[-1].get("activity") for r in rows[left : right + 1]}
    return (
        dict(body, prices=prices, benchmark=benchmark, start=start, end=end,
             _factors=factors, _activity=activity),
        quote,
        dates,
    )


def load(body):
    try:
        return prepare(body)
    except QuoteError:
        raise
    except (ValueError, ArithmeticError, IndexError, TypeError, KeyError, AttributeError) as exc:
        raise QuoteError("无法解析行情，请核对股票代码与日期，或稍后重试。") from exc
