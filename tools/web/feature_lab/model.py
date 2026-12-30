"""Causal transforms. Missing observations are never converted to zero returns."""
import json
import re

import numpy as np
import pandas as pd


def change(x, n=1):
    return x.pct_change(n, fill_method=None)


def clean(data):
    return data.replace([np.inf, -np.inf], np.nan).reset_index(drop=True)


def daily(bars):
    b = bars.sort_values("day").reset_index(drop=True)
    if b.day.duplicated().any() or b.symbol.nunique() != 1 or b.source.nunique() != 1:
        raise ValueError("mixed history")
    # Forward scale to initial share basis. No future split changes a past feature.
    factor = b.split.cumprod()
    c, v = b.close * factor, b.volume / factor
    hi = (b.high * factor).shift().rolling(20).max()
    r = change(c)
    prev = v.shift().rolling(20)
    vol = r.rolling(20).std()
    amount = b.volume * b.vwap.where(b.vwap > 0)
    ratio = v / prev.mean()
    out = b[["symbol", "day", "currency", "source", "close", "volume", "available_utc"]].copy()
    out["ret_1"] = r
    out["total_ret_1"] = (b.close + b.dividend) * b.split / b.close.shift() - 1
    out["momentum_20"] = change(c, 20)
    out["reversal_5"] = -change(c, 5)
    out["breakout_20"] = (c > hi).astype(float).where(hi.notna())
    out["volume_ratio_20"] = ratio
    out["volume_z_20"] = (v - prev.mean()) / prev.std()
    out["volume_state"] = np.select([ratio >= 1.5, ratio <= .5], [1., -1.], 0.)
    out.loc[ratio.isna(), "volume_state"] = np.nan
    out["price_volume_corr_20"] = r.rolling(20).corr(change(v)).clip(-1, 1)
    out["divergence_5"] = (np.sign(change(c, 5)) - np.sign(change(v, 5))) / 2
    out["volatility_20"] = vol * np.sqrt(252)
    out["downside_20"] = np.sqrt(r.clip(upper=0).pow(2).rolling(20).mean() * 252)
    out["ma_20"] = c.rolling(20).mean() / factor
    out["volume_change"] = change(v)
    out["turnover_vwap"] = amount
    out["illiquidity_20"] = (1e6 * r.abs() / amount.where(amount > 0)).rolling(20).mean()
    out["range_20"] = ((b.high - b.low) / b.close).rolling(20).mean()
    return clean(out)


def financials(data, prices):
    """Only match comparable YTD periods. TTM = last FY + YTD - prior YTD."""
    out = []
    actions = [] if prices.empty else list(prices.loc[prices.split.ne(1), ["day", "split"]]
                                           .itertuples(index=False, name=None))
    for row in data.sort_values("disclosed").to_dict("records"):
        end = pd.Timestamp(row["period_end"])
        months = (round((end - pd.Timestamp(row["period_start"])).days / 30.44)
                  if row.get("period_start") else end.month)
        if months not in (3, 6, 9, 12) or row["disclosed"] < row["period_end"]:
            continue
        row["months"] = months
        earlier = [x for x in out if x["disclosed"] < row["disclosed"]]
        comparable = [x for x in earlier if x["months"] == months
                      and 350 <= (end - pd.Timestamp(x["period_end"])).days <= 380]
        annual = [x for x in earlier if x["months"] == 12
                  and abs((end - pd.Timestamp(x["period_end"])).days - months * 30.44) < 18]
        prior = comparable[-1] if comparable else {}
        for key in ("income", "eps"):
            old = prior.get(key)
            value = row.get(key)
            ttm = None
            if pd.notna(value):
                if months == 12:
                    ttm = value
                elif annual and pd.notna(old) and pd.notna(annual[-1].get(key)):
                    def basis(report):
                        if key != "eps":
                            return 1
                        return np.prod([factor for day, factor in actions
                                        if report["disclosed"] < day <= row["disclosed"]])
                    ttm = annual[-1][key] / basis(annual[-1]) + value - old / basis(prior)
            row[key + "_ttm"] = ttm
        base = prior.get("income")
        row["profit_yoy"] = (row["income"] / base - 1 if pd.notna(base) and base > 0
                             and pd.notna(row.get("income")) else None)
        row["roe_ttm"] = None
        if all(pd.notna(x) for x in (row.get("equity"), prior.get("equity"), row["income_ttm"])):
            equity = (row["equity"] + prior["equity"]) / 2
            if equity > 0:
                row["roe_ttm"] = row["income_ttm"] / equity
        out.append(row)
    if not out:
        return pd.DataFrame(), pd.DataFrame()
    reports = pd.DataFrame(out)
    if prices.empty:
        return clean(reports), pd.DataFrame()
    # A filing with only a date becomes usable the next session, never at period end.
    keys = ["disclosed", "period_end", "eps_ttm", "profit_yoy", "roe_ttm", "source"]
    if "roe_ytd" in reports:
        keys.append("roe_ytd")
    f = reports[keys].rename(columns={"source": "filing_source"})
    p = prices[["day", "symbol", "close", "split", "source", "available_utc"]].sort_values("day")
    p = p.assign(_key=pd.to_datetime(p.day), _factor=p.split.cumprod())
    f["_key"] = pd.to_datetime(f.disclosed)
    f = pd.merge_asof(f, p[["_key", "_factor"]], on="_key").rename(columns={"_factor":"_base"})
    v = pd.merge_asof(p, f, on="_key", allow_exact_matches=False).dropna(subset=["disclosed"])
    eps = pd.to_numeric(v.eps_ttm, errors="coerce") * v._base / v._factor
    v["pe_ttm"] = v.close / eps.where(eps > 0)
    return clean(reports), clean(v.drop(columns=["_key", "_base", "_factor"]))


def book(data):
    b = data.sort_values("time_ny", kind="stable").reset_index(drop=True).copy()
    bid, ask, bs, az = (b[k] for k in ("bid", "ask", "bid_size", "ask_size"))
    good = (bid > 0) & (ask >= bid) & (bs > 0) & (az > 0)
    b["spread_bps"] = ((ask - bid) * 20000 / (ask + bid)).where(good)
    b["imbalance"] = ((bs - az) / (bs + az)).where(good)
    same = b.time_ny.str[:10].eq(b.time_ny.str[:10].shift()) & good & good.shift(fill_value=False)
    # Changes in displayed depth, not aggressor-classified trades.
    b["quote_ofi"] = (bs.where(bid >= bid.shift(), 0) - bs.shift().where(bid <= bid.shift(), 0)
                      - az.where(ask <= ask.shift(), 0) + az.shift().where(ask >= ask.shift(), 0)
                     ).where(same)
    return clean(b)


def depth(frame):
    """User-supplied snapshots: one row per paired level, sizes in shares."""
    rows = []
    for stamp, ladder in frame.groupby("time_ny"):
        x = ladder.sort_values("level")
        if (len(x) < 2 or list(x.level) != list(range(1, len(x)+1))
                or not x.bid.is_monotonic_decreasing or not x.ask.is_monotonic_increasing
                or (x.bid >= x.ask).any() or not np.isfinite(x.iloc[:, 2:].to_numpy(float)).all()
                or (x.iloc[:, 2:] <= 0).any().any()):
            raise ValueError("invalid ladder")
        row = x.iloc[0].to_dict()
        sizes = x.bid_size.sum(), x.ask_size.sum()
        row["levels"] = len(x)
        row["depth_imbalance"] = (sizes[0] - sizes[1]) / sum(sizes)
        take = np.minimum(x.ask_size, (1000 - x.ask_size.cumsum().shift(fill_value=0)).clip(lower=0))
        row["buy_1000_bps"] = ((take * x.ask).sum() / 1000 / row["ask"] - 1) * 1e4 if sizes[1] >= 1000 else None
        rows.append(row)
    return book(pd.DataFrame(rows))


def universe(prices, benchmark=None):
    """Common calendar of same-market closes. Never forward-fill halted securities."""
    momentum = change(prices, 20)
    returns = change(prices)
    base = returns[benchmark] if benchmark else returns.mean(axis=1)
    if benchmark:
        momentum = momentum.drop(columns=[benchmark])
    count = momentum.count(axis=1)
    ranks = momentum.rank(axis=1, ascending=False, method="min")
    reference = change(prices[benchmark], 20) if benchmark else momentum.mean(axis=1)
    rows = []
    for name in momentum:
        x = pd.DataFrame(dict(day=prices.index, symbol=name, pool_size=count,
                              momentum_20=momentum[name], rank_20=ranks[name],
                              relative_20=momentum[name] - reference,
                              corr_60=returns[name].rolling(60).corr(base).clip(-1, 1)))
        rows.append(x[(count >= 2) & x.momentum_20.notna()])
    return clean(pd.concat(rows, ignore_index=True).sort_values(["day", "rank_20", "symbol"]))


TOPICS = {
    "earnings": r"earnings|revenue|profit|业绩|利润|营收",
    "capital": r"dividend|buyback|repurchase|分红|回购",
    "deal": r"merger|acquisition|takeover|收购|并购",
    "supply": r"supplier|supply chain|supply agreement|供应商|供应链",
    "risk": r"lawsuit|probe|investigation|recall|诉讼|调查|召回",
    "product": r"launch|introduce|unveil|上市新品|发布新品",
}


def language(text):
    t = text.casefold()
    positive = len(re.findall(r"\b(?:beats?|raises?|upgrades?|growth|gains?|surges?)\b|增长|上调|超预期", t))
    negative = len(re.findall(r"\b(?:misses|cuts?|downgrades?|loss|falls?|drops?)\b|下降|下调|亏损", t))
    counts = [len(re.findall(p, t)) for p in TOPICS.values()]
    return {
        "sentiment": (positive-negative) / max(positive+negative, 1),
        "event": list(TOPICS)[int(np.argmax(counts))] if any(counts) else "other",
        "topic_vector": json.dumps(counts),
    }
