"""Run pinned MIT market-order studies with explicit tick costs in isolated Studio only."""

import argparse
import ast
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from pine_persistent import PERSISTENT_TEMPLATE, persistent
from pine_subset import family_key, options, require
from scan_pine_subset import blobs
from scan_sidechair_catalog import COMMIT, inventory
from verify_causal_ports import digest, market, studio


def compile_study(source, tick):
    require(
        type(tick) in (int, float) and math.isfinite(tick) and 1e-8 <= tick <= 10,
        "Positive explicit tick size required",
    )
    declaration = re.findall(r"^strategy\(.*\)$", source, re.MULTILINE)
    require(len(declaration) == 1 and source.count("//@version=6") == 1, "Single v6 declaration")
    c = ast.parse(declaration[0], mode="eval").body
    require(
        isinstance(c, ast.Call)
        and len(c.args) == 1
        and isinstance(ast.literal_eval(c.args[0]), str),
        "Title",
    )
    kw = options(
        c,
        "overlay initial_capital default_qty_type default_qty_value pyramiding commission_type commission_value slippage margin_long margin_short",
    )
    require(
        {
            "initial_capital",
            "default_qty_type",
            "default_qty_value",
            "commission_type",
            "commission_value",
            "slippage",
        }
        <= kw.keys(),
        "Explicit costs",
    )
    require(
        ast.unparse(kw.pop("default_qty_type")) == "strategy.percent_of_equity"
        and ast.unparse(kw.pop("commission_type")) == "strategy.commission.percent",
        "Units",
    )
    kw.pop("overlay", None)
    vals = {k: ast.literal_eval(v) for k, v in kw.items()}
    require(
        all(type(v) in (int, float) and math.isfinite(v) for v in vals.values()), "Numeric settings"
    )
    pct = vals["default_qty_value"]
    ticks = vals["slippage"]
    fee = vals["commission_value"]
    margin = vals.get("margin_long", 100)
    cash = vals["initial_capital"]
    require(
        pct in (95, 100)
        and type(ticks) is int
        and 1 <= ticks <= 10
        and margin in (50, 100)
        and vals.get("margin_short", 100) == margin
        and vals.get("pyramiding", 0) == 0
        and fee in (0.01, 0.02, 0.05)
        and cash in (10000, 100000),
        "Research settings",
    )
    # Account and execution properties are consumed here. Only the signal graph
    # is delegated to the closed parser. There is no public catalog write path.
    signals = source.replace(
        declaration[0],
        f'strategy("study",default_qty_type=strategy.percent_of_equity,default_qty_value={pct})',
    )
    require(
        not re.search(r"strategy\.(exit|cancel|order|short)\b|\b(?:stop|limit|qty)\s*=", signals),
        "Long market only",
    )
    # Restricted indicator expansions for the pinned source forms.
    signals = signals.replace(
        "[mid, upper, lower] = ta.kc(close, 20, 2)",
        "mid=ta.ema(close,20)\nupper=mid+2*ta.ema(ta.tr,20)\nlower=mid-2*ta.ema(ta.tr,20)",
    )
    signals = signals.replace(
        "ta.wpr(14)", "(-100*(highest(high,14)-close)/(highest(high,14)-lowest(low,14)))"
    )
    signals = signals.replace("ta.roc(close, 1)", "(100*(close-close[1])/close[1])")
    signals = signals.replace(
        "streak := close > close[1] ? (streak[1] > 0 ? streak[1] + 1 : 1) : close < close[1] ? (streak[1] < 0 ? streak[1] - 1 : -1) : 0",
        "streak := iff(close>close[1],iff(streak[1]>0,streak[1]+1,1),iff(close<close[1],iff(streak[1]<0,streak[1]-1,-1),0))",
    )
    orders, percent, states, layers, qty, bracket = persistent(signals)
    require(
        layers == 1
        and not bracket
        and percent
        and [o[:2] for o in orders] == [(True, 1), (False, 1)],
        "One long pair",
    )
    key = family_key(orders, states)
    cost = {
        "tickSize": tick,
        "ticks": ticks,
        "feePercent": fee,
        "marginPercent": margin,
        "cash": cash,
        "targetPercent": pct,
    }
    # This broker belongs to a single disposable Studio worker. Leverage is
    # collateral only. Size is computed independently of the broker leverage.
    template = PERSISTENT_TEMPLATE.replace(
        "    def __init__(self):",
        f"""    def __init__(self):
        self.broker.set_slippage_fixed({ticks} * {tick!r}, slip_open=True, slip_match=True, slip_out=True)
        self.broker.setcommission(commission={fee / 100!r}, leverage={100 / margin!r})""",
    )
    template = template.replace(
        "self.order_target_percent(target=target)",
        f"self.order_target_size(target=int(target*self.broker.getvalue()*{pct / 100!r}/self.data.close[0]))",
    )
    code = (
        template.replace("EXTRA_GRAPH", repr((states, layers, qty, bracket)))
        .replace("ORDER_GRAPH", repr(orders))
        .replace("PERCENT_SIZE", "True")
    )
    return cost, key, code


def collect(root, tick):
    items = list(inventory(root))
    license_text = next(blobs(root, COMMIT, ["LICENSE"]))[1]
    candidates = []
    for item, (path, source) in zip(
        items, blobs(root, COMMIT, [x["path"] for x in items]), strict=True
    ):
        item["baselineSyntax"] = item.pop("syntax", None)
        require(item["path"] == path, "Path")
        try:
            cost, key, code = compile_study(source, tick)
        except (ValueError, SyntaxError, TypeError) as exc:
            item["blocked"] = str(exc).split(" (")[0]
            continue
        item.update(cost=cost, family=key)
        header = [
            "SPDX-License-Identifier: MIT",
            *license_text.splitlines(),
            item["sourceUrl"],
            "Modified daily research adapter. Cost and sizing assumptions in report.",
        ]
        candidates.append((item, "".join("# " + l + "\n" for l in header) + code))
    return items, candidates


def post(host, request):
    c = HTTPConnection(host, timeout=45)
    try:
        c.request(
            "POST",
            "/api/studio",
            json.dumps(request),
            {
                "Content-Type": "application/json",
                "Origin": "http://" + host,
                "X-StockLab-Studio": "1",
            },
        )
        response = c.getresponse()
        result = json.loads(response.read())
        require(response.status == 200, result.get("error", "HTTP failure"))
        return result
    finally:
        c.close()


def reconcile(cost, result, bars):
    balance = cost["cash"]
    units = 0
    trade = iter(result["fills"])
    fill = next(trade, None)
    for i, (op, close) in enumerate(bars):
        if fill and fill[0] == i:
            _, size, price, commission, kind = fill
            require(i > 0 and kind == "Market" and size != 0, "Unexpected fill")
            actual = op + math.copysign(cost["tickSize"] * cost["ticks"], size)
            require(actual > 0 and abs(price - actual) < 1e-7, "Tick price mismatch")
            expected = (
                int(balance * (cost["targetPercent"] / 100) / bars[i - 1][1])
                if size > 0
                else -units
            )
            require(expected == size and (size < 0 or units == 0), "Target size mismatch")
            fee = abs(size) * actual * cost["feePercent"] / 100
            require(abs(fee - commission) < 1e-7, "Commission mismatch")
            balance -= size * actual + fee
            units += size
            fill = next(trade, None)
        require(abs(balance + units * close - result["equity"][i]) < 1e-5, "Ledger mismatch")
    require(fill is None and len(result["equity"]) == len(bars), "Incomplete replay")


def verify(candidate, host):
    item, code = candidate
    cost = item["cost"]

    def replay(data):
        result = post(
            host,
            dict(
                action="run",
                cash=cost["cash"],
                fee=cost["feePercent"],
                years=0,
                stake=1,
                entry="PineAdapter",
                code=code,
                params={},
                **data,
            ),
        )
        if data["source"] == "csv":
            reconcile(
                cost,
                result,
                [
                    (float(l.split(",")[2]), float(l.split(",")[5]))
                    for l in data["prices"].splitlines()[1:]
                ],
            )
        return {k: result[k] for k in ("equity", "fills", "rejected")}

    traces = {}
    for mode in ("demo", "trend", "cycle", "shock"):
        full = replay({"source": "demo"} if mode == "demo" else market(mode, 768))
        if mode != "demo":
            for n in (257, 513):
                short = replay(market(mode, n))
                require(
                    short["fills"] == [f for f in full["fills"] if f[0] < n]
                    and short["equity"] == full["equity"][:n],
                    "Prefix mismatch",
                )
        traces[mode] = {
            "fills": len(full["fills"]),
            "rejected": full["rejected"],
            "sha256": digest(full),
            "directions": digest([(f[0], f[1] > 0) for f in full["fills"]]),
        }
    item.update(status="research-only", traces=traces)


def flag_overlap(items, published):
    """Keep every audit row. Families or identical direction paths count only once."""
    families = {}
    paths = {}

    def signature(traces):
        return tuple(traces[k]["directions"] for k in ("trend", "cycle", "shock"))

    for row in published:
        if row.get("fingerprint"):
            families.setdefault(row["fingerprint"], row["entry"])
        if row.get("prefixChecks"):
            paths.setdefault(signature(row["prefixChecks"]), row["entry"])
    for row in items:
        if "traces" not in row:
            continue
        for label, index, key in (
            ("familyOverlap", families, row["family"]),
            ("directionOverlap", paths, signature(row["traces"])),
        ):
            first = index.setdefault(key, row["path"])
            if first != row["path"]:
                row[label] = first


def main():
    import oss_catalog
    import server

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tick-size", type=float, required=True)
    args = parser.parse_args()
    require(studio.local_available(), "Isolated Studio required")
    items, candidates = collect(args.root, args.tick_size)
    require(candidates, "No research candidates")
    with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
        host = f"127.0.0.1:{httpd.server_port}"
        thread = Thread(target=httpd.serve_forever, daemon=True)
        thread.start()

        def check(candidate):
            item, _ = candidate
            try:
                verify(candidate, host)
            except (ValueError, OSError) as error:
                item.update(blocked=str(error)[:150])
            print(item["path"], item.get("blocked", item["status"]), flush=True)

        try:
            with ThreadPoolExecutor(2) as pool:
                list(pool.map(check, candidates))
        finally:
            httpd.shutdown()
            thread.join()
    flag_overlap(items, oss_catalog.load()["entries"])
    args.output.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf8")
    require(all("traces" in item for item, _ in candidates), "Not all replays passed")


if __name__ == "__main__":
    main()
