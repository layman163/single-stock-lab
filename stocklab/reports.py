"""Independent accounts paired within symbol, period and execution assumptions."""

from collections import defaultdict
from statistics import median


def paired_rows(key, results):
    hold = results["hold"]
    for rule, metrics in results.items():
        yield dict(
            **key,
            rule=rule,
            excess=metrics["ret"] - hold["ret"],
            dd_improvement=metrics["dd"] - hold["dd"],
            **metrics,
        )


def aggregate(rows):
    buckets = defaultdict(list)
    for row in rows:
        buckets[row["sample"], row["months"], row["scenario"], row["rule"]].append(row)
    stats = []
    for (sample, months, scenario, rule), group in buckets.items():
        stats.append(
            dict(
                sample=sample,
                months=months,
                scenario=scenario,
                rule=rule,
                accounts=len(group),
                profitable=sum(r["ret"] > 0 for r in group),
                losing=sum(r["ret"] < 0 for r in group),
                flat=sum(r["ret"] == 0 for r in group),
                no_fills=sum(r["orders"] == 0 for r in group),
                ahead=sum(r["excess"] > 0 for r in group),
                behind=sum(r["excess"] < 0 for r in group),
                tied=sum(r["excess"] == 0 for r in group),
                smaller_dd=sum(r["dd_improvement"] > 0 for r in group),
                both=sum(r["excess"] > 0 and r["dd_improvement"] > 0 for r in group),
                with_open_loss=sum(r["open_losses"] > 0 for r in group),
                median_ret=median(r["ret"] for r in group),
                median_excess=median(r["excess"] for r in group),
                median_dd=median(r["dd"] for r in group),
                median_dd_improvement=median(r["dd_improvement"] for r in group),
                worst_ret=min(r["ret"] for r in group),
                worst_dd=min(r["dd"] for r in group),
            )
        )
    return stats


def report(summary):
    kind = (
        "synthetic"
        if summary["demo"]
        else ("snapshot" if summary.get("snapshot_id") else "local CSV")
    )
    calendar = (
        summary.get("exchange")
        or summary.get("snapshot_calendar")
        or ("CSV" if summary["calendar_checked"] else "unchecked")
    )
    lines = [
        f"# Single Stock Lab · {kind} · {summary['id'][:12]}",
        "",
        f"Indicators · {summary.get('indicators', 'builtin')} | Calendar · {calendar}",
        "",
        f"{summary['initial_base']:,} base units per independent account. "
        "Excess and DD improvement compare with hold in percentage points (pp).",
        "",
    ]
    if summary.get("statistics"):
        lines.extend(
            [
                "## Paired comparisons",
                "",
                "Each row counts accounts in one sample, horizon and scenario. "
                "Both counts higher returns with smaller drawdowns. "
                "Open loss counts accounts with at least one losing unfinished cycle.",
                "",
                "| Sample | Window | Scenario | Rule | N | Losses | Open loss | Ahead | Smaller DD | Both | Median return | Median excess (pp) | Worst DD |",
                "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for r in summary["statistics"]:
            horizon = f"{r['months']}m" if r["months"] else "period"
            lines.append(
                f"| {r['sample']} | {horizon} | {r['scenario']} | {r['rule']} | {r['accounts']} "
                f"| {r['losing']} | {r['with_open_loss']} | {r['ahead']} | {r['smaller_dd']} | {r['both']} "
                f"| {r['median_ret']:.2%} | {r['median_excess']*100:+.2f} | {r['worst_dd']:.2%} |"
            )
        lines.extend(
            [
                "",
                "Returns include open positions at the last close. "
                "Open P&L includes net fills and accrued dividends for unfinished cycles. "
                "Overlapping windows are correlated. Historical results cannot guarantee future returns.",
                "",
                "[All results](results.csv) · [Statistics](statistics.csv) · [Ledger groups](books/)",
                "",
                "## Primary periods",
                "",
            ]
        )
    lines.extend(
        [
            "| Symbol | Period | Sample | Scenario | Rule | Return | Excess (pp) | Max DD | DD improvement (pp) | Open P&L (USD) | Fills |",
            "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in summary["results"]:
        if r.get("months"):
            continue
        delta = f"{r['dd_improvement']*100:+.2f}" if "dd_improvement" in r else "—"
        pnl = f"{r['open_pnl_usd']:,.2f}" if "open_pnl_usd" in r else "—"
        lines.append(
            f"| {r['symbol']} | {r['start']} – {r['end']} | {r.get('sample','main')} "
            f"| {r['scenario']} | {r['rule']} | {r['ret']:.2%} | {r['excess']*100:+.2f} "
            f"| {r['dd']:.2%} | {delta} | {pnl} | {r['orders']} |"
        )
    return "\n".join(lines) + "\n"
