"""Versioned research statistics. No pricing, execution or signals in this module."""

import math
from datetime import date
from itertools import pairwise
from statistics import mean, median, pstdev

VERSION = "3.0"
WEIGHTS = {
    "annual": 20,
    "risk": 20,
    "robustness": 15,
    "holdout": 20,
    "stress": 15,
    "reliability": 10,
}


def weights(value):
    if value is None:
        return WEIGHTS.copy()
    if (
        not isinstance(value, dict)
        or value.keys() != WEIGHTS.keys()
        or not all(type(v) is int and 0 <= v <= 100 for v in value.values())
        or sum(value.values()) != 100
    ):
        raise ValueError("六项整数权重之和须为 100。")
    return value


def enrich(metrics, values, baseline, days, capital):
    """CAGR on elapsed calendar days. Signals never receive these ex-post metrics."""
    if not len(values) == len(baseline) == len(days) or len(days) < 2:
        raise ValueError("曲线与交易日期未对齐。")
    years = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days / 365.2425
    if years <= 0 or min(values) <= 0 or min(baseline) <= 0:
        return

    def annual(end):
        return math.expm1(math.log(end / capital) / years)

    returns = [b / a - 1 for a, b in pairwise(values)]
    ret = annual(values[-1])
    peak = capital
    peak_i = longest = 0
    trough = 0
    trough_i = 0
    recovered = None
    groups = {"up": [], "down": [], "flat": []}
    for i, value in enumerate(values):
        if value >= peak:
            if trough < 0 and recovered is None:
                recovered = i - trough_i
            peak, peak_i = value, i
        else:
            longest = max(longest, i - peak_i)
            depth = value / peak - 1
            if depth < trough:
                trough, trough_i, recovered = depth, i, None
        # Label return ending at i using only the prior 20 benchmark intervals.
        if i >= 21:
            trend = baseline[i - 1] / baseline[i - 21] - 1
            group = "up" if trend > 0.03 else "down" if trend < -0.03 else "flat"
            groups[group].append(returns[i - 1] - (baseline[i] / baseline[i - 1] - 1))
    metrics.update(
        annual=ret,
        benchmark_annual=annual(baseline[-1]),
        annual_excess=ret - annual(baseline[-1]),
        sortino=mean(returns) * 252 / metrics["downside"] if metrics["downside"] else None,
        calmar=ret / abs(trough) if trough else None,
        recovery_sessions=recovered,
        unrecovered=trough < 0 and recovered is None,
        max_underwater=longest,
        regimes={
            k: {"sessions": len(v), "mean_daily_excess": mean(v) if v else None}
            for k, v in groups.items()
        },
    )


def rank_key(row):
    return (row["score"] is None, -(row["score"] or 0), row.get("title", ""), row.get("uid") or row.get("id", ""))


def score(report):
    """Only called on newly computed V2 chunks. Never upgrade historical files."""
    cfg = weights(report["plan"]["weights"])
    report.update(
        schema=2,
        weights=cfg,
        methodology={
            "version": VERSION,
            "diagnostics": report["methodology"]["diagnostics"],
            "score_anchors": {
                **{
                    k: v for k, v in report["methodology"]["score_anchors"].items() if k != "return"
                },
                "annual": "clip(50 + 200 * median_full_annual_excess)",
            },
            "limits": report["methodology"]["limits"],
            "coverage": report["methodology"]["coverage"],
            "annual_days": 365.2425,
            "return_sessions": 252,
            "benchmark": report["methodology"]["benchmark"],
            "accounting": report["methodology"]["accounting"],
            "engine_comparison": report["methodology"]["engine_comparison"],
            "scored_scenarios": report["methodology"]["scored_scenarios"],
            "fee_bp": {"base": 5, "cost": 25},
            "regime": "prior 20 benchmark intervals, +/-3%",
            "rolling_independent": False,
            "slippage": None,
            "lag": "diagnostic only where supported, excluded from eligibility and score",
            "capital_reset": True,
        },
    )
    for s in report["summaries"]:
        rows = [
            r
            for r in report["rows"]
            if r["id"] == s["id"]
            and r["engine"] == s["engine"]
            and r["status"] == "ok"
            and r["scenario"] == "base"
        ]
        full = [r["metrics"] for r in rows if r["window"] == "full"]
        rolling = [r["excess"] for r in rows if r["window"].startswith("roll")]
        for k in (
            "annual",
            "annual_excess",
            "benchmark_annual",
            "calmar",
            "sortino",
            "max_underwater",
            "recovery_sessions",
        ):
            data = [x.get(k) for x in full if x.get(k) is not None]
            s[k] = median(data) if data and len(data) == len(full) else None
        s.update(
            fills=sum(x["fills"] for x in full),
            unrecovered=sum(x.get("unrecovered", False) for x in full),
            rolling_dispersion=pstdev(rolling) if len(rolling) > 1 else None,
            rolling_count=len(rolling),
        )
        if not s["eligible"] or s["annual_excess"] is None:
            s.update(eligible=False, dimensions=None, score=None)
            continue
        dim = s["dimensions"]
        del dim["return"]
        dim["annual"] = min(100, max(0, 50 + 200 * s["annual_excess"]))
        s["score"] = round(sum(dim[k] * w for k, w in cfg.items()) / 100, 2)
    report["summaries"].sort(
        key=rank_key
    )
    return report
