"""Read-only full/base diagnostics. No scoring inputs or changes to the underlying books."""

import math
from itertools import pairwise
from statistics import fmean, stdev

# name, unit, formula, observation type
DEFINITIONS = {
    "cvar95": (
        "CVaR 95%",
        "比例",
        "最差 ceil(5%×N) 个日收益均值的相反数，至少100个日收益",
        "日收益",
    ),
    "ulcer": ("Ulcer Index", "比例", "每日权益距历次峰值的回撤均方根，含首日", "交易日"),
    "beta": ("Beta", "倍", "日收益与共同价格基准的协方差 / 基准方差，至少60日", "日收益"),
    "alpha": (
        "Alpha",
        "年化比例",
        "252 × (平均日收益 − Beta × 基准平均日收益)，无风险率取0",
        "日收益",
    ),
    "ir": ("信息比率", "倍", "√252 × 平均日超额 / 日超额样本标准差，至少60日", "日收益"),
    "payoff": ("盈亏比", "倍", "已平盈利周期平均净利 / 已平亏损周期平均净亏绝对值", "已平周期"),
    "pf": ("Profit Factor", "倍", "已平周期总净利正项 / 负项绝对值之和", "已平周期"),
    "utilization": (
        "资金利用率",
        "比例",
        "每日绝对收盘持仓市值 / 同日权益的均值，可超过1",
        "交易日",
    ),
    "duration": ("平均持仓", "交易日", "已平周期平仓序号减开仓序号的均值，日内为0", "已平周期"),
    "decay": (
        "留出衰减",
        "年化比例差",
        "研究段年化超额 − 留出段年化超额，按各段实际日历天数",
        "有效区间",
    ),
    "hac": (
        "超额均值 HAC t",
        "倍",
        "均值 / Newey-West 标准误，Bartlett 5阶，至少252日。未校正搜索次数，不证明无过拟合",
        "日收益",
    ),
    "sensitivity": ("参数敏感性", "比例差", "指定单参数扰动的全期收益 − 基础收益", "附加回放"),
    "slippage": (
        "滑点压力",
        "比例差",
        "开盘市价不利滑点情景全期收益 − 基础收益，成交价受当日高低点限制",
        "附加回放",
    ),
}
QUALITY = ("payoff", "pf", "duration", "utilization")


def point(value, n, reason=None):
    if value is not None and not math.isfinite(value):
        return {"value": None, "n": n, "reason": "数值越界"}
    return {"value": value, "n": n, "reason": reason if value is None else None}


def studio_book(equity, fills, closes, capital):
    """Stock-like accounting only. Reverse splits a fill and its actual fee pro rata."""
    cash, pos, pnl, start = capital, 0, 0, 0
    trades, exposure = [], []
    k = 0
    for i, (v, close) in enumerate(zip(equity, closes, strict=True)):
        while k < len(fills) and fills[k][0] == i:
            _, q, p, fee = fills[k][:4]
            k += 1
            if not q or p <= 0 or fee < 0:
                raise ValueError
            cash -= q * p + fee
            closing = -pos if pos * q < 0 and abs(q) >= abs(pos) else 0
            if closing:
                part = fee * abs(closing / q)
                pnl -= closing * p + part
                trades.append((pnl, i - start))
                q -= closing
                fee -= part
                pos = pnl = 0
            if q:
                if not pos:
                    start = i
                pos += q
                pnl -= q * p + fee
        if not math.isclose(cash + pos * close, v, abs_tol=1e-5, rel_tol=1e-9):
            raise ValueError
        exposure.append(abs(pos * close))
    if k != len(fills):
        raise ValueError
    return exposure, trades


def native_book(book, labels):
    dates = {d: i for i, d in enumerate(labels)}
    return [m.exposure / 100 for m in book.path], [
        (c.pnl / 100, dates[c.closed] - dates[c.opened]) for c in book.cycles if c.closed
    ]


def quality(out, values, book):
    try:
        exposure, trades = book()
        norm = [abs(x) / v for x, v in zip(exposure, values, strict=True)]
    except (ValueError, ArithmeticError, TypeError, KeyError, IndexError, AttributeError):
        out.update({k: point(None, 0, "成交与权益无法逐日对账或缺少账本") for k in QUALITY})
        return
    out["utilization"] = point(fmean(norm), len(norm))
    n = len(trades)
    wins = [p for p, _ in trades if p > 1e-8]
    losses = [-p for p, _ in trades if p < -1e-8]
    out["duration"] = point(fmean(t for _, t in trades) if n else None, n, "没有已平周期")
    out["payoff"] = point(
        fmean(wins) / fmean(losses) if wins and losses else None, n, "缺少盈利或亏损周期"
    )
    out["pf"] = point(sum(wins) / sum(losses) if losses else None, n, "没有亏损周期")


def calculate(values, control, book):
    n = len(values) - 1
    out = {k: point(None, 0, "权益或基准非正，无法解释") for k in DEFINITIONS}
    for k in ("sensitivity", "slippage"):
        out[k] = point(None, 0, "未选择附加回放")
    if min(values) <= 0 or min(control) <= 0:
        return out
    returns = [b / a - 1 for a, b in pairwise(values)]
    market = [b / a - 1 for a, b in pairwise(control)]
    diff = [a - b for a, b in zip(returns, market, strict=True)]
    tail = math.ceil(n / 20)
    out["cvar95"] = point(-fmean(sorted(returns)[:tail]) if n >= 100 else None, n, "少于100日收益")
    peak = values[0]
    squares = 0
    for v in values:
        peak = max(peak, v)
        squares += (v / peak - 1) ** 2
    out["ulcer"] = point(math.sqrt(squares / len(values)), len(values))
    x, y = fmean(market), fmean(returns)
    var = sum((a - x) ** 2 for a in market)
    beta = (
        sum((a - x) * (b - y) for a, b in zip(market, returns)) / var
        if n >= 60 and var > 1e-20
        else None
    )
    missing = "少于60日收益" if n < 60 else "基准方差退化"
    out["beta"] = point(beta, n, missing)
    out["alpha"] = point(252 * (y - beta * x) if beta is not None else None, n, missing)
    sd = stdev(diff) if n >= 60 else 0
    out["ir"] = point(
        math.sqrt(252) * fmean(diff) / sd if sd > 1e-12 else None,
        n,
        "少于60日收益" if n < 60 else "跟踪误差为零",
    )
    m = fmean(diff)
    e = [r - m for r in diff]
    variance = sum(a * a for a in e)
    if n >= 252:
        for lag in range(1, 6):
            variance += 2 * (1 - lag / 6) * sum(a * b for a, b in zip(e, e[lag:]))
    out["hac"] = point(
        m * n / math.sqrt(variance) if n >= 252 and variance > 1e-20 else None,
        n,
        "少于252日收益" if n < 252 else "长期方差退化",
    )
    quality(out, values, book)
    return out


def diagnose(values, control, book):
    # A non-finite diagnostic must never affect eligibility.
    try:
        return calculate(values, control, book)
    except (ValueError, ArithmeticError, TypeError, IndexError):
        return {k: point(None, 0, "诊断证据不足或数值越界") for k in DEFINITIONS}


def add_decay(rows):
    from datetime import date

    grouped = {}
    for r in rows:
        if r["scenario"] == "base":
            grouped.setdefault((r["engine"], r["id"], r["symbol"]), {})[r["window"]] = r
    for windows in grouped.values():
        out = windows.get("full", {}).get("metrics", {}).get("diagnostics")
        if not out:
            continue
        excess = []
        for key in ("research", "holdout"):
            r = windows.get(key, {})
            if r.get("status") != "ok" or r["metrics"]["insolvent"]:
                continue
            days = (
                date.fromisoformat(r["actual_end"]) - date.fromisoformat(r["actual_start"])
            ).days
            try:
                excess.append(
                    (1 + r["ret"]) ** (365.2425 / days)
                    - (1 + r["baseline"]["ret"]) ** (365.2425 / days)
                )
            except ArithmeticError:
                continue
        out["decay"] = point(
            excess[0] - excess[1] if len(excess) == 2 else None,
            len(excess),
            "研究或留出段缺少有效复利收益",
        )
