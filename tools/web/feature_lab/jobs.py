"""Incremental research feeds, separate from the portfolio simulator."""
from datetime import date, datetime, timedelta
from collections import Counter
from decimal import Decimal
import json
import re

import numpy as np
import pandas as pd

import marketdata
from . import sources as src, model
from .store import stamp


def offline(store, body):
    symbol, currency = marketdata.normalize(body["ticker"])
    p = store.read(symbol, "bars")
    if p.empty or "raw_event" not in p or p.symbol.nunique() != 1 or p.symbol.iloc[0] != symbol:
        raise marketdata.QuoteError("未找到该代码的完整本地行情，请先在特征库中更新。")
    rows, pay = [], {}
    for r in p.itertuples():
        rows.append((r.day, *map(Decimal, json.loads(r.raw_prices)), int(r.volume),
                     json.loads(r.raw_event)))
        if payment := json.loads(r.payment):
            pay[r.day] = tuple(payment)
    series = (symbol, rows, pay, str(p.source.iloc[-1]), "离线回测，使用特征库快照",
              str(p.fetched_utc.iloc[-1]), True)
    return marketdata.from_history(body, symbol, currency, rows[-1][0], series)


def prices(store, symbol, currency):
    p = src.daily(symbol, currency)
    if p.empty:
        return False
    old = store.read(symbol, "bars")
    if not old.empty:
        if old.source.iloc[-1] != p.source.iloc[-1]:
            if not (p.source.iloc[-1].startswith("Alpaca ") and not old.source.iloc[-1].startswith("Alpaca ")
                    and p.day.min() <= old.day.min() and p.day.max() >= old.day.max()):
                raise ValueError("provider changed")
        if p.day.max() < old.day.max():
            raise ValueError("stale")
        if old.day.min() < p.day.min():
            if not old.day.isin(p.day).any():
                raise ValueError("gap")
            p = pd.concat([old[old.day < p.day.min()], p], ignore_index=True)
    d = model.daily(p)
    store.save(symbol, "bars", p)
    store.save(symbol, "daily", d)
    old_reports = store.read(symbol, "financials")
    if not old_reports.empty:
        _, valuation = model.financials(old_reports, p)
        store.save(symbol, "valuation", valuation)
    return True


def reports(store, symbol, currency):
    if currency == "HKD":
        data = src.hk_reports(symbol)
        store.save(symbol, "hk_reports", data)
        return not data.empty
    bars = store.read(symbol, "bars")
    old = store.read(symbol, "financials")
    end = marketdata.cutoff(currency)
    incremental = not old.empty and (currency == "USD" or "roe_ytd" in old)
    first = (date.fromisoformat(old.disclosed.max()) - timedelta(days=45)).isoformat() if incremental else "2000-01-01"
    f = src.filings(symbol, currency, first, end)
    if not f.empty:
        f["fetched_utc"] = stamp()
    if not old.empty:
        f = pd.concat([old, f], ignore_index=True).drop_duplicates(["disclosed", "period_end"], keep="last")
    if f.empty:
        return False
    if "period_start" in f:
        f = f.dropna(subset=["period_start"])
    f["available_utc"] = [src.after_disclosure(d, currency) for d in f.disclosed]
    data, valuation = model.financials(f, bars)
    store.save(symbol, "financials", data)
    store.save(symbol, "valuation", valuation)
    return not data.empty


def session_summary(store, symbol):
    all_bars = [store.read(symbol, table) for table in ("extended", "overnight")]
    b = pd.concat([f for f in all_bars if not f.empty]).sort_values("start_utc")
    sums = b.groupby(["day", "source", "session", "symbol"], as_index=False).agg(
        open=("open", "first"), close=("close", "last"), high=("high", "max"),
        low=("low", "min"), volume=("volume", "sum"), bars=("close", "size"),
        first_ny=("time_ny", "first"), last_ny=("time_ny", "last"),
        available_utc=("available_utc", "max"))
    sums["return"] = sums.close / sums.open - 1
    store.save(symbol, "sessions", sums)


def hours(store, symbol, feed, creds, days=31):
    end = src.sip_cutoff(src.now())
    end = end.replace(minute=end.minute // 5 * 5, second=0, microsecond=0)
    old = store.read(symbol, "overnight" if feed == "boats" else "extended")
    start = end - timedelta(days=days)
    if not old.empty:
        times = old[old.source == "Alpaca " + feed.upper()].start_utc
        if not times.empty:
            tail = datetime.fromisoformat(times.max()) - timedelta(minutes=60)
            if days > 31 and start < datetime.fromisoformat(times.min()):
                end = datetime.fromisoformat(times.min()) + timedelta(minutes=5)
            else:
                start = tail
    start = start.replace(minute=0, second=0, microsecond=0)
    any_rows = False
    # Backfill backwards, so the oldest committed bar is also a restart point.
    while start < end:
        begin = max(start, end - timedelta(days=30)) if days > 31 else start
        stop = end if days > 31 else min(end, start + timedelta(days=30))
        b = src.extended(symbol, feed, begin, stop, creds)
        if not b.empty:
            for table, mask in (("overnight", b.session == "overnight"),
                                ("extended", b.session != "overnight")):
                store.merge(symbol, table, b[mask], ["source", "start_utc"])
            any_rows = True
        if days > 31:
            end = begin
        else:
            start = stop
    if any_rows:
        session_summary(store, symbol)
    return any_rows


def china_book(store, symbol):
    frame = src.china_book(symbol)
    if frame.empty:
        return False
    old = store.read(symbol, "cn_book")
    if old.empty or frame.time_cn.iloc[0] > old.time_cn.max():
        store.merge(symbol, "cn_book", frame, ["source","time_cn"])
    return True


def tape(store, symbol, feed, table):
    p = store.read(symbol, "bars")
    if p.empty:
        return False
    frame = src.tape(symbol, feed, p.day.max(), table)
    if frame.empty:
        return False
    frame["fetched_utc"] = stamp()
    frame["available_utc"] = src.close_time(p.day.max(), "USD")
    if table == "quotes":
        frame = model.book(frame)
    # Same nanosecond can contain multiple different trades. Replace that whole sample.
    old = store.read(symbol, table)
    if not old.empty:
        keep = (old.time_ny.str[:10] != p.day.max()) | (old.source != frame.source.iloc[0])
        frame = pd.concat([old[keep], frame], ignore_index=True)
    store.save(symbol, table, frame)
    return True


def articles(store, symbol, creds):
    if creds is None:
        data = src.announcements(symbol)
        store.merge(symbol, "news", data, ["article_id", "available_utc"])
        return not data.empty
    old = store.read(symbol, "news")
    end = src.sip_cutoff(src.now()).replace(microsecond=0)
    if not old.empty:
        old = old[~old.article_id.astype(str).str.startswith("local-")]
    start = (datetime.fromisoformat(old.available_utc.max()) - timedelta(hours=6)
             if not old.empty else end - timedelta(days=14))
    data = src.news(symbol, start, end, creds)
    if not data.empty:
        data["article_id"] = data.article_id.astype(str)
    store.merge(symbol, "news", data, ["article_id", "available_utc"])
    return not data.empty


def semantics(store, symbol):
    """Local latent semantic analysis. A fitted snapshot is only valid after fit time."""
    news = store.read(symbol, "news")
    if news.empty:
        return True
    latest = news.drop_duplicates("article_id", keep="last").tail(256).copy()
    texts = latest.headline.fillna("")
    if "body" in latest:
        texts = texts + " " + latest.body.fillna("").str[:2000]
    counts, freq = [], Counter()
    for text in texts:
        words = re.findall(r"[a-z]{3,}|[\u3400-\u9fff]+", text.lower())
        bag = Counter()
        for w in words:
            if w.isascii():
                bag[w] += 1
            else:
                bag.update(w[i:i+2] for i in range(len(w)-1))
        freq.update(bag.keys())
        counts.append(bag)
    vocab = [k for k, _ in freq.most_common(2048)]
    if not vocab:
        return True
    tf = np.array([[row[k] for k in vocab] for row in counts], dtype=float)
    idf = 1 + np.log((1+len(counts)) / (1+(tf>0).sum(axis=0)))
    x = np.log1p(tf)*idf
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
    vals, vecs = np.linalg.eigh(x @ x.T)
    projection = vecs[:,::-1][:,:16] * np.sqrt(vals[::-1][:16].clip(min=0))
    result = latest[["available_utc","symbol","headline","source","article_id"]].rename(
        columns={"available_utc":"published_utc"})
    result["lsa_vector"] = [json.dumps(row.round(7).tolist()) for row in projection]
    result["available_utc"] = stamp()
    store.save(symbol, "semantics", result)
    return True


def macro(store, series):
    data = src.macro(series)
    if data.empty:
        return False
    old = store.read("ALL", series)
    data["fetched_utc"] = stamp()
    if not old.empty:
        # Preserve previous vintages. Only new observations or revisions get a new timestamp.
        previous = old.sort_values("available_utc").drop_duplicates("day", keep="last")
        data = data[~data.value.eq(data.day.map(previous.set_index("day").value))]
        data = pd.concat([old, data], ignore_index=True)
    store.save("ALL", series, data)
    return True


def sectors(store, creds, feed):
    old = store.read("ALL", "sector_prices")
    start = "2016-01-01"
    if not old.empty and old.source.iloc[-1] == "Alpaca " + feed.upper():
        start = (date.fromisoformat(old.day.max()) - timedelta(days=20)).isoformat()
    data = src.sectors(creds, feed, start)
    if data.empty or set(data.symbol) != set(src.SECTORS):
        return False
    if not old.empty and start != "2016-01-01":
        # An adjusted price series may have been rescaled since the previous pull.
        overlap = data.merge(old, on=["symbol", "day"], suffixes=("", "_old"))
        if set(overlap.symbol) != set(src.SECTORS) or not np.allclose(overlap.close, overlap.close_old):
            data = src.sectors(creds, feed, "2016-01-01")
        else:
            data = pd.concat([old[old.day < start], data], ignore_index=True)
    if (data.empty or set(data.symbol) != set(src.SECTORS)
            or (not old.empty and old.day.max() > data.day.max())):
        raise ValueError("coverage")
    values = data.pivot(index="day", columns="symbol", values="close").sort_index()
    frame = model.universe(values, "SPY")
    frame["source"] = data.source.iloc[-1]
    frame["available_utc"] = [src.close_time(d, "USD") for d in frame.day]
    store.save("ALL", "sector_prices", data)
    store.save("ALL", "sectors", frame)
    return True


def peers(store, currency):
    pool = {}
    with store.lock:
        names = list(store.catalog)
    for name in names:
        if name != "shared" and marketdata.normalize(name)[1] == currency:
            p = store.read(name, "bars")
            if not p.empty:
                pool[name] = (p.close * p.split.cumprod()).set_axis(p.day)
    if len(pool) > 1:
        frame = model.universe(pd.DataFrame(pool).sort_index())
        frame["available_utc"] = [src.close_time(d, currency) for d in frame.day]
        for name, group in frame.groupby("symbol"):
            store.save(name, "peers", group)
    return True


def imports(store, symbol, currency):
    folder = store.root / "inbox"
    for name in ("relations", "depth", "news", "financials"):
        path = folder / f"{name}-{symbol}.csv"
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 128 * 1024**2:
            continue
        data = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
        if data.empty or data.isna().any().any():
            raise ValueError("missing values")
        if name == "relations":
            data = data[["disclosed", "counterparty", "role", "source"]].copy()
            if not data.role.isin(["supplier", "customer"]).all():
                raise ValueError("role")
            data["available_utc"] = [src.after_disclosure(d, currency) for d in data.disclosed]
            keys = ["disclosed", "counterparty", "role", "source"]
        elif name == "depth":
            if currency != "USD":
                raise ValueError("US book")
            data = data[["time_ny", "level", "bid", "bid_size", "ask", "ask_size"]].copy()
            pd.to_datetime(data.time_ny, format="ISO8601", errors="raise")
            for col in data.columns[1:]:
                data[col] = pd.to_numeric(data[col], errors="raise")
            data = model.depth(data)
            data["source"] = "Local L2"
            keys = ["time_ny", "source"]
        elif name == "financials":
            data = data[["disclosed", "period_start", "period_end", "income", "eps", "equity", "source"]].copy()
            for col in ("income", "eps", "equity"):
                data[col] = pd.to_numeric(data[col])
            data["symbol"] = symbol
            data["available_utc"] = [src.after_disclosure(d, currency) for d in data.disclosed]
            data, valuation = model.financials(data, store.read(symbol, "bars"))
            store.save(symbol, "valuation", valuation)
            store.save(symbol, "financials", data)
            continue
        else:
            data = data[["available_utc", "article_id", "headline", "body", "source"]].copy()
            data["article_id"] = "local-" + data.article_id
            for t in data.available_utc:
                if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", t):
                    raise ValueError("time")
                datetime.fromisoformat(t)
            topics = [model.language(r.headline + " " + r.body) for r in data.itertuples()]
            data = pd.concat([data, pd.DataFrame(topics)], axis=1)
            keys = ["article_id", "available_utc"]
        data["symbol"] = symbol
        store.merge(symbol, name, data, keys)
    return True
