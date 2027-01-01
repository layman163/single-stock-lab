"""Closed bars for local alerts. Intraday data only lives in bounded memory.

The historical minute store requires complete sessions. This reader deliberately
does not put a growing session in that store, nor change the user's Alpaca feed.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from functools import lru_cache
from http.client import HTTPException
import math

from stocklab.market import Bar
import alpaca_feed
import alpaca_local
import asia_minutes
import bar_rules
import marketdata
import minute_feed
from minute_store import PERIODS, PeriodError
from monitor_clock import calendar_note, session_hours, zone
import period_benchmark
import strategy_params
import technical
from market_timing import SIP_DELAY_MINUTES, BUFFER_SECONDS, sip_cutoff


def _closing(currency, day):
    periods = session_hours(currency, day)
    return periods[-1][1] if periods else None


@lru_cache(maxsize=1024)
def _month_end(currency, day):
    if day.day < 20 or not _closing(currency, day):
        return False
    candidate = day + timedelta(days=1)
    while candidate.month == day.month:
        if _closing(currency, candidate):
            return False
        candidate += timedelta(days=1)
    return True


@lru_cache(maxsize=64)
def _intervals(currency, minutes, periods):
    """Map exchange-local close to start. Do not cross lunch or a short session."""
    slots = {}
    for begin, finish in periods:
        i = begin.hour * 60 + begin.minute
        stop = finish.hour * 60 + finish.minute
        while i < stop:
            end = min(stop, i + minutes)
            if currency == "CNY" and minutes == 1 and i == 14 * 60 + 57:
                end = stop
            slots[asia_minutes._clock(end)] = asia_minutes._clock(i)
            i = end
    return slots


def _slots(currency, minutes, day):
    return _intervals(currency, minutes, session_hours(currency, day))


def _stamp(moment):
    return moment.strftime("%Y-%m-%d %H:%M")


def _profile():
    credentials, configured, message, paused = alpaca_local._read_profile()
    if not credentials:
        raise PeriodError("美股监控需要先连接 Alpaca。")
    if paused:
        raise PeriodError(message or "Alpaca 请求暂时受限，请稍后重试。")
    return credentials, configured


def _alpaca(call, *, empty_ok=False):
    creds, configured = _profile()
    try:
        return call(creds)
    except alpaca_feed.AlpacaError as exc:
        if exc.kind in ("auth", "rate", "unavailable"):
            alpaca_local._report(creds, configured, exc)
        if exc.kind == "empty":
            if empty_ok:
                return []
            raise PeriodError("Alpaca 暂未返回已收盘行情。") from None
        raise PeriodError(alpaca_local._problem(exc)) from None


@lru_cache(maxsize=40)
def _daily_source(symbol, currency, cutoff, index, feed, bucket):
    # Only use the existing daily cache when its time boundary agrees with
    # ours. This also handles early closes and historical clock replay.
    normal = cutoff == marketdata.cutoff(currency)
    if currency == "USD" and not index and (feed or not normal):
        end = date.fromisoformat(cutoff)

        def load(creds):
            records = alpaca_feed._bars(
                symbol, date(2016, 1, 1), end, creds, feed, alpaca_feed._now()
            )
            return records, alpaca_feed._actions(symbol, records, creds)

        rows, pay = _alpaca(load)
        return rows, pay, "Alpaca " + feed.upper(), ""
    if normal:
        info = marketdata.history(symbol, currency, cutoff, index)
    else:
        info = marketdata.primary(symbol, currency, cutoff, index)
    return info[1:5]


@lru_cache(maxsize=80)
def _asia_event(symbol, currency, today):
    # Never hand an in-progress daily price to the signal evaluator. Read
    # today's corporate action annotation only, without touching disk caches.
    if symbol == "SH000300":
        return {}, ""
    try:
        rows = marketdata.primary(symbol, currency, today)[1]
        if rows and rows[-1][0] == today:
            return rows[-1][-1], ""
    except (OSError, HTTPException, ValueError, KeyError, TypeError, ArithmeticError):
        pass
    if currency == "CNY" and symbol.startswith(("SH6", "SZ0", "SZ3")):
        import cnbackup

        current = {}
        try:
            cnbackup._actions(symbol, [(today, current)])
            return current, ""
        except (OSError, HTTPException, ValueError, KeyError, TypeError, ArithmeticError):
            pass
    return {}, "当日公司行动暂不可核对，分时仅使用当日实际价格变动"


@lru_cache(maxsize=80)
def _us_actions(symbol, days):
    # Corporate actions are not feed-specific. Historical bars may contain
    # no qualifying prints on some sessions, so key events to observed days.
    positions = [(d, {}) for d in days]
    pay = _alpaca(lambda creds: alpaca_feed._actions(symbol, positions, creds))
    return dict(positions), pay


@lru_cache(maxsize=48)
def _us_rows(symbol, first, final, feed, minutes, bucket):
    """Separate a reusable historical prefix from the short-lived live tail."""
    return _alpaca(
        lambda creds: minute_feed.load(symbol, first, final, creds, feed, minutes), empty_ok=True
    )


def _us_minutes(symbol, minutes, count, feed, cutoff):
    day = cutoff.date()
    sessions = math.ceil(count / bar_rules.bars_per_day("USD", minutes))
    # Extra sessions accommodate holidays, short trading days and sparse IEX.
    first = max(date(2016, 1, 1), day - timedelta(days=math.ceil(1.65 * sessions) + 8))
    prior = (day - timedelta(days=1)).isoformat()
    rows = _us_rows(symbol, first.isoformat(), prior, feed, minutes, None)
    today = day.isoformat()
    slots = _slots("USD", minutes, day)
    if slots and cutoff.strftime("%H:%M") >= next(iter(slots)):
        tail = _us_rows(symbol, today, today, feed, minutes, int(cutoff.timestamp() // 15))
        rows = rows + tail

    valid = []
    limit = _stamp(cutoff)
    prev = None
    for row in rows:
        stamp = row[0]
        key = stamp[:10]
        if key != prev:
            mapping = {
                start: end for end, start in _slots("USD", minutes, date.fromisoformat(key)).items()
            }
            prev = key
        end = mapping.get(stamp[11:16])
        if end and key + " " + end <= limit:
            valid.append((row, key + " " + end))
    return valid


def _asia_rows(records, currency, cutoff, native, minutes):
    # Asia sources timestamp the end, including unfinished bars. Validate
    # timestamps against each trading segment before combining complete bins.
    limit = _stamp(cutoff)
    days = {}
    previous = ""
    for record in records:
        stamp = record["day"]
        if stamp > limit + ":00":
            continue
        dt = datetime.fromisoformat(stamp)
        if dt.isoformat(" ") != stamp or dt.second or stamp <= previous:
            raise PeriodError("分钟线时间重复或顺序异常。")
        previous = stamp
        slots = _slots(currency, native, dt.date())
        if stamp[11:16] not in slots:
            continue
        day = stamp[:10]
        days.setdefault(day, {})[stamp[11:16]] = record

    valid = []
    for day, items in days.items():
        d = date.fromisoformat(day)
        raw = _slots(currency, native, d)
        for end, opening in _slots(currency, minutes, d).items():
            stamp = day + " " + end
            if stamp > limit:
                continue
            clocks = [end] if minutes == native else [t for t in raw if opening < t <= end]
            if not all(t in items for t in clocks):
                # Rolling sources may omit the left edge, and an incomplete
                # last print may arrive on a later poll. Never invent a bar.
                if not valid or (d == cutoff.date() and end > max(items)):
                    continue
                raise PeriodError(f"{day} 分时行情存在缺口，请等待行情源更新。")
            values = [asia_minutes._prices(items[t], day + " " + t) for t in clocks]
            row = (
                day + " " + opening,
                values[0][0],
                max(v[1] for v in values),
                min(v[2] for v in values),
                values[-1][3],
                sum(v[4] for v in values),
            )
            valid.append((row, stamp))
    return valid


def _asia_minutes(symbol, currency, minutes, cutoff):
    bucket = ("monitor", int(cutoff.timestamp() // 20))
    if currency == "CNY":
        records = asia_minutes._fetch(symbol, minutes, bucket)
        return _asia_rows(records, currency, cutoff, minutes, minutes), "新浪财经"
    scales = [m for m in (30, 15, 5, 1) if m <= minutes and (m > 1 or minutes == 1)]
    for native in scales:
        try:
            rows = asia_minutes._fetch_hk(symbol, cutoff.date().isoformat(), native, bucket)
            valid = _asia_rows(rows, currency, cutoff, native, minutes)
            if valid:
                return valid, "东方财富"
        except (ValueError, KeyError, TypeError, ArithmeticError):
            continue
    raise PeriodError("港股分钟行情不完整，请稍后重试或选择更长周期。")


def _convert(rows, ends, currency, actions, pay, notes):
    """Use a total return level with a single action at each ex-date's open.

    Fractional splits are applied to the return index, never to the quoted
    reference price displayed in an alert. No sell/buy fill is simulated.
    """
    bars = []
    level = Decimal(100)
    previous = None
    for i, (stamp, op, high, low, close, volume) in enumerate(rows):
        day = stamp[:10]
        ratio, cash, payment = Decimal(1), Decimal(0), ""
        if previous != day and day in actions:
            try:
                ratio, cash, payment, unknown = marketdata.event_details(
                    day, actions[day], currency, pay
                )
                if unknown:
                    notes.append("部分非现金公司行动未计入价格收益")
            except (ValueError, ArithmeticError):
                if i == len(rows) - 1 or day == rows[-1][0][:10]:
                    raise PeriodError("最新交易日公司行动异常，已暂停本次信号计算。") from None
                # Ignore an unusable older prefix without corrupting the
                # current interval's return or silently crossing a rights issue.
                bars.clear()
                level = Decimal(100)
                ratio, cash, payment = Decimal(1), Decimal(0), ""
                notes.append(f"{day} 公司行动无法核对，指标预热从当日重新开始")
        if bars:
            level *= (ratio * close + cash) / rows[i - 1][4]
        if not math.isfinite(level) or level <= 0:
            raise PeriodError("含息价格异常，已暂停本次监控检查。")
        d = date.fromisoformat(day)
        closing = _closing(currency, d)
        final = bool(
            closing and ends[i][11:16] == closing.strftime("%H:%M") and _month_end(currency, d)
        )
        split = int(ratio) if ratio == int(ratio) else Fraction(ratio)
        bars.append(
            Bar(
                day,
                float(op),
                float(high),
                float(low),
                float(close),
                volume,
                split,
                float(cash / ratio),
                payment or (day if cash else ""),
                final,
                float(level),
                1 if day >= "2024-05-28" else 2,
            )
        )
        previous = day
    return bars


def _daily(symbol, currency, cutoff, feed, now, notes, index=False):
    rows, pay, provider, note = _daily_source(
        symbol, currency, cutoff, index, feed, int(now.timestamp() // 300)
    )
    if note:
        notes.append(note)
    closed = []
    ends = []
    for row in rows:
        if row[0] > cutoff:
            continue
        close = _closing(currency, date.fromisoformat(row[0]))
        if close:
            closed.append(row[:-1])
            ends.append(row[0] + " " + close.strftime("%H:%M"))
    if not closed:
        raise PeriodError("没有可用的已收盘日线。")
    events = {r[0]: r[-1] for r in rows if r[-1]}
    bars = _convert(closed, ends, currency, events, pay, notes)
    return bars, ends[-len(bars) :], provider, events, pay


def _lookback(params):
    required = [512]
    for key, p in strategy_params.leaves(params):
        clock = bar_rules.cadence(key, p, 1)
        if clock:
            # Initial direction is evaluated one interval before activation.
            prior = clock.interval if key in strategy_params.DIRECTIONAL else 0
            required.append(clock.needed(key) + prior + 65)
        elif "mode" not in p:
            required.append(max(technical.needed(key, p), p.get("exit", 0) + 1) + 64)
    return max(required)


def _catchup(currency, minutes, since, cutoff):
    """Leave room for indicator history before a batch of missed candles."""
    if since is None or since >= _stamp(cutoff - timedelta(minutes=minutes * 64)):
        return 0
    # Do not ask a rolling quote source for an unlimited history after an
    # abandoned watch. Count actual slots, not overnight or weekend minutes.
    first = max(since[:10], (cutoff.date() - timedelta(days=14)).isoformat())
    day = date.fromisoformat(first)
    last = _stamp(cutoff)
    count = 0
    while day <= cutoff.date():
        prefix = day.isoformat() + " "
        count += sum(since < prefix + t <= last for t in _slots(currency, minutes, day))
        day += timedelta(days=1)
    return min(count, 4096) if count > 64 else 0


def _intraday(symbol, currency, minutes, now, cutoff, last, feed, count, notes, use_daily, pending):
    daily = []
    if currency == "USD":
        if use_daily:
            daily, _, _, _, _ = _daily(symbol, currency, last, feed, now, notes)
        entries = _us_minutes(symbol, minutes, count, feed, cutoff)
        provider = "Alpaca " + feed.upper()
    else:
        if symbol == "SH000300" and not use_daily:
            events, pay = {}, {}
        elif use_daily:
            daily, _, _, events, pay = _daily(symbol, currency, last, None, now, notes)
        else:
            history, pay, _, _ = _daily_source(
                symbol, currency, last, False, None, int(now.timestamp() // 300)
            )
            events = {r[0]: r[-1] for r in history if r[-1]}
        entries, provider = _asia_minutes(symbol, currency, minutes, cutoff)
    if pending:
        close = _closing(currency, now.date())
        stop = now.date().isoformat() + " " + close.strftime("%H:%M")
        entries = [(r, t) for r, t in entries if t < stop]
    if not entries:
        raise PeriodError("未取得可用的已收盘分时行情。")
    raw, ends = map(list, zip(*entries[-count:]))
    days = tuple(dict.fromkeys(row[0][:10] for row in raw))
    if currency == "USD":
        events, pay = _us_actions(symbol, days)
    elif days[-1] > last:
        evt, note = _asia_event(symbol, currency, days[-1])
        if evt:
            events[days[-1]] = evt
        if note:
            notes.append(note)
    bars = _convert(raw, ends, currency, events, pay, notes)
    labels = [r[0] for r in raw[-len(bars) :]]
    if len(bars) < count:
        notes.append(f"{symbol} 行情源可用历史为 {len(bars)} 根，窗口不足的策略将等待")
    return bars, labels, ends[-len(bars) :], daily, provider


def get_series(ticker, timeframe, params, now, feed=None, *, since=None):
    """Return validated oldest-first observations with market-local open and close labels."""
    try:
        symbol, currency = marketdata.normalize(ticker)
        if now.utcoffset() is None or timeframe not in (*PERIODS, "1Day"):
            raise PeriodError("监控时间或 K 线周期无效。")
        local = now.astimezone(zone(currency))
        today = local.date()
        close = _closing(currency, today)
        deadline = datetime.combine(today, close, local.tzinfo) if close else None
        settled = bool(deadline and local >= deadline + timedelta(minutes=30))
        last = (today if settled else today - timedelta(days=1)).isoformat()
        notes = []
        note = calendar_note(currency, today)
        if note:
            notes.append(note)
        if currency != "USD":
            feed = None
        elif feed or timeframe != "1Day" or last != marketdata.cutoff(currency):
            _, configured = _profile()
            feed = feed or configured or "sip"
            if feed not in ("iex", "sip"):
                raise PeriodError("请选择支持的美股监控行情。")
        pending = False
        ref = []
        # All benchmark members share a validated source mode. Individual
        # sampling intervals are handled later by the signal evaluator.
        market = next((p for k, p in strategy_params.leaves(params) if k == "market"), None)
        if timeframe == "1Day":
            delay = 30
            daily, ends, provider, _, _ = _daily(symbol, currency, last, feed, local, notes)
            bars = daily
            labels = [b.day for b in bars]
        else:
            minutes = PERIODS[timeframe]
            delay = SIP_DELAY_MINUTES if feed == "sip" else 0
            cutoff = sip_cutoff(local) if feed == "sip" else local
            use_daily = use_monthly(params)
            pending = bool(
                use_daily
                and deadline
                and not settled
                and cutoff >= deadline
                and _month_end(currency, today)
            )
            if pending:
                notes.append("等待月末日线确认，最后一根分时信号将在收市半小时后检查")
            count = _lookback(params) + _catchup(currency, minutes, since, cutoff)
            bars, labels, ends, daily, provider = _intraday(
                symbol,
                currency,
                minutes,
                local,
                cutoff,
                last,
                feed,
                count,
                notes,
                use_daily,
                pending,
            )
            if feed == "iex":
                notes.append("IEX 单一交易所行情，未成交的时段可能没有 K 线")
            elif feed == "sip":
                notes.append(f"SIP 在 K 线收盘 {SIP_DELAY_MINUTES} 分钟 {BUFFER_SECONDS} 秒后检查")

        if market:
            if timeframe == "1Day" or market["mode"] == "calendar":
                code, index, title = marketdata.BENCHMARKS[currency]
                if symbol.lower() == code:
                    raise PeriodError("监控标的与基准相同，请更改基准趋势策略。")
                values, _, _, _, _ = _daily(index, currency, last, None, local, notes, index=True)
                # The service checks the exact decision dates, retaining the
                # usable prefix when the newest benchmark quote is delayed.
                ref = values if market["mode"] == "calendar" else [(v.day, v.tr) for v in values]
            else:
                base, alt = period_benchmark._PROXIES[currency]
                title = alt if base.upper() == symbol else base
                values, stamps, _, _, _ = _intraday(
                    title,
                    currency,
                    minutes,
                    local,
                    cutoff,
                    last,
                    feed,
                    count,
                    notes,
                    False,
                    pending,
                )
                ref = [(t, b.tr) for t, b in zip(stamps, values, strict=True)]
            notes.append("基准 " + title)
        if (
            daily
            and use_monthly(params)
            and any(b.month_end and b.day > daily[-1].day for b in bars)
        ):
            raise PeriodError("月末日线尚未更新，等待下一次检查。")
        return dict(
            bars=bars,
            labels=labels,
            ends=ends,
            daily=daily,
            reference=ref,
            provider=provider,
            delay=delay,
            notes=list(dict.fromkeys(notes)),
            pending_daily=pending,
        )
    except PeriodError:
        raise
    except (
        ValueError,
        TypeError,
        ArithmeticError,
        KeyError,
        IndexError,
        OSError,
        HTTPException,
        AttributeError,
        ImportError,
        RuntimeError,
    ):
        raise PeriodError("本次监控行情暂不可用，请检查代码或稍后重试。") from None


def use_monthly(params):
    return any(p.get("mode") == "calendar" for _, p in strategy_params.leaves(params))
