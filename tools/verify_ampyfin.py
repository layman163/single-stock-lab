"""Independent next-open accounting against original functions on expanding prefixes."""

import argparse
import csv
import hashlib
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from import_ampyfin import CANDLES, RULES, START, disposition, inventory, probe, selection
from verify_causal_ports import digest, oss_catalog
from verify_system_sources import isolated, market


def reference():
    confine()  # noqa: F821
    import io
    import warnings

    import numpy as np
    import pandas as pd
    import talib

    job = json.load(sys.stdin)
    if "pairs" in job:
        out = {}
        for prices in job["markets"].values():
            frame = pd.read_csv(io.StringIO(prices))
            bars = [frame[k].to_numpy() for k in ("Open", "High", "Low", "Close")]
            for left, right in job["pairs"]:
                a = getattr(talib, left)(*bars) != 0
                b = getattr(talib, right)(*bars) != 0
                counts = out.setdefault(left + "/" + right, [0, 0, 0])
                for i, mask in enumerate((a & ~b, a & b, b & ~a)):
                    counts[i] += int(mask.sum())
        print(json.dumps(out))
        return
    r = job["rule"]
    ns = {"pd": pd, "np": np, "ta": talib, "trade_asset_limit": 0.1}
    exec(r["code"], ns)  # noqa: S102
    rule = ns[r["name"]]
    result = {}
    warnings.simplefilter("ignore", FutureWarning)
    warnings.simplefilter("ignore", RuntimeWarning)
    for mode, prices in job["markets"].items():
        frame = pd.read_csv(io.StringIO(prices), index_col="Date", parse_dates=True)[
            ["Open", "High", "Low", "Close", "Volume"]
        ].astype(float)
        if not r["ta"]:
            frame.columns = frame.columns.str.lower()
        cash = 100000.0
        shares = order = rejected = 0
        prev = 0
        tape = []
        fills = []
        equity = []
        errors = []
        for i, (op, h, l, c, v) in enumerate(frame.itertuples(index=False, name=None)):
            if order:
                if order > 0 and cash < max(prev, op) * order * 1.0005:
                    rejected += 1
                else:
                    fee = abs(order) * op * 0.0005
                    cash -= order * op + fee
                    shares += order
                    fills.append([i, order, op, fee, "Market"])
            nav = cash + shares * c
            equity.append(nav)
            args = ("TEST", c, frame.iloc[: i + 1].copy(), cash, shares, nav)
            try:
                action, qty, *_ = ns["simulate_strategy"](rule, *args) if r["ta"] else rule(*args)
            except (
                ValueError,
                IndexError,
                ZeroDivisionError,
                TypeError,
                KeyError,
                AttributeError,
            ) as exc:
                errors.append([i, str(exc)[:90]])
                if i > 100:
                    break
                action, qty = "hold", 0
            if (
                action not in ("hold", "buy", "strong buy", "sell", "strong sell")
                or qty < 0
                or int(qty) != qty
                or ("sell" in action and qty > shares)
            ):
                raise ValueError((action, qty))
            order = int(qty) * (1 if "buy" in action else -1 if "sell" in action else 0)
            tape.append(order)
            prev = c
        result[mode] = {
            "fills": fills,
            "equity": equity,
            "rejected": rejected,
            "errors": errors,
            "tape": tape,
        }
    print(json.dumps(result, allow_nan=False))


def check_candles(prices):
    pairs = [
        ("CDLCLOSINGMARUBOZU", "CDLBELTHOLD"),
        ("CDLCLOSINGMARUBOZU", "CDLLONGLINE"),
        ("CDLSHORTLINE", "CDLLONGLINE"),
        ("CDLSHORTLINE", "CDLSPINNINGTOP"),
        ("CDLTASUKIGAP", "CDLXSIDEGAP3METHODS"),
        ("CDLHIGHWAVE", "CDLSPINNINGTOP"),
        ("CDLHARAMICROSS", "CDLHARAMI"),
        ("CDLMARUBOZU", "CDLCLOSINGMARUBOZU"),
    ]
    counts = isolated(reference, {"markets": prices, "pairs": pairs})
    if set(counts) != {a + "/" + b for a, b in pairs}:
        raise ValueError("Incomplete candle comparison")
    for left, right in pairs:
        a, _, b = counts[left + "/" + right]
        if (a > 0 and b > 0) != (left in CANDLES):
            raise ValueError((left, right, "review trigger overlap"))
    print(json.dumps(counts, sort_keys=True))


def generate(root, out, scan=False, followup=False, candles=False):
    selected = selection(followup, candles)
    out.mkdir(exist_ok=True, mode=0o700)
    prices = {m: market(m, 768)["prices"] for m in ("trend", "cycle", "shock")}

    if candles:
        check_candles(prices)

    def check(r):
        start = time.monotonic()
        if not scan and r["key"] not in selected:
            return
        try:
            res = isolated(reference, {"rule": r, "markets": prices})
            if r["key"] in selected:
                validate_upstream(r["key"], res)
            if followup or (candles and r["key"] in selected):
                sides = {f[1] > 0 for d in res.values() for f in d["fills"]}
                status = disposition(r)
                if len(sides) != {"no_probe_fills": 0, "one_sided": 1}.get(status, 2):
                    raise ValueError("Upstream activity changed for " + r["key"])
            (out / r["key"]).write_text(json.dumps(res))
            errors = [x for d in res.values() for x in d["errors"]]
            print(
                r["key"],
                round(time.monotonic() - start, 1),
                [len(d["fills"]) for d in res.values()],
                len(errors),
                max(errors, default=[]),
                flush=True,
            )
        except Exception as e:
            if followup or r["key"] in selected:
                raise
            print(r["key"], "FAIL", str(e)[-230:], flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        recipes = inventory(root, include_excluded=followup or candles)
        list(pool.map(check, (r for r in recipes if not followup or probe(r))))


MODES = ("trend", "cycle", "shock")
TAPES = Path(__file__).parent / "web/tests/ampyfin_orders.txt"


def validate_upstream(key, result):
    if set(result) != set(MODES):
        raise ValueError("Incomplete reference")
    for data in result.values():
        errors = data["errors"]
        if len(data["tape"]) != 768 or [e[0] for e in errors] != list(range(START.get(key, 1) - 1)):
            raise ValueError((key, "unexpected history requirement", errors[:2]))
        for _, error in errors:
            if error not in (
                "cannot convert float NaN to integer",
                "single positional indexer is out-of-bounds",
            ):
                raise ValueError(error)


FOLLOWUP_TAPES = TAPES.with_name("ampyfin_followup.txt")
CANDLE_TAPES = TAPES.with_name("ampyfin_candles.txt")


def encode_orders(refs, rules=RULES):
    lines = []
    for key in sorted(rules):
        data = json.loads((refs / key).read_bytes())
        validate_upstream(key, data)
        for mode in MODES:
            values = ",".join(str(x) if x else "" for x in data[mode]["tape"])
            lines.append(f"{key}:{mode}:{values}")
    return "\n".join(lines) + "\n"


def orders(rules=RULES, path=TAPES):
    result = {}
    for line in path.read_text().splitlines():
        key, mode, values = line.split(":")
        tape = [int(v or 0) for v in values.split(",")]
        if len(tape) != 768 or (key, mode) in result:
            raise ValueError("Invalid daily tape")
        result[key, mode] = tape
    if set(result) != {(k, m) for k in rules for m in MODES}:
        raise ValueError("Unexpected signal set")
    return result


def ledger(request, tape, *, allow_short=False, initial=100000.0):
    # Reconstruct the cash account without Backtrader from original signed orders.
    bars = list(csv.DictReader(io.StringIO(request["prices"])))
    cash = initial
    position = rejected = short = 0
    fills = []
    curve = []
    for i, bar in enumerate(bars):
        quantity = tape[i - 1] if i else 0
        if quantity:
            price = float(bar["Open"])
            fee = abs(quantity) * 0.0005 * price
            if quantity > 0 and cash < quantity * max(price, float(bars[i - 1]["Close"])) * 1.0005:
                rejected += 1
            else:
                if not allow_short and position + quantity < 0:
                    raise ValueError("Uncovered sell")
                cash -= quantity * price + fee
                position += quantity
                fills.append([i, quantity, price, fee, "Market"])
        short += int(position < 0)
        curve.append(cash + position * float(bar["Close"]))
    return {"fills": fills, "equity": curve, "rejected": rejected, "shortBars": short}


def compare(expected, actual):
    if (
        expected["rejected"] != actual["rejected"]
        or actual.get("cancelled", 0)
        or actual.get("shortBars", 0) != expected.get("shortBars", 0)
    ):
        raise ValueError("Rejected, cancelled or short positions differ")
    for f, g in zip(expected["fills"], actual["fills"], strict=True):
        if f[:3] != g[:3] or f[4:] != g[4:] or not abs(f[3] - g[3]) <= 1e-7:
            raise ValueError((f, g))
    for i, (x, y) in enumerate(zip(expected["equity"], actual["equity"], strict=True)):
        if not abs(x - y) <= 1e-6:
            raise ValueError(("equity", i, x, y))


def verify(refs, proofs, manifest=None, followup=False, candles=False):
    rules = selection(followup, candles)
    path = CANDLE_TAPES if candles else FOLLOWUP_TAPES if followup else TAPES
    if manifest:
        from release_batch import checked

        ids = {item["id"] for item in checked(manifest)["items"]}
    else:
        ids = None
    if path.read_text() != encode_orders(refs, rules):
        raise ValueError("Original orders have changed")
    rows = {
        r["entry"][5:]: r
        for r in oss_catalog.load()["entries"]
        if r["framework"] == "AmpyFin"
        and (r["entry"][5:] in rules if ids is None else r["id"] in ids)
    }
    if set(rows) != set(rules) or (ids is not None and len(rows) != len(ids)):
        raise ValueError("Unexpected published rules")
    for (key, mode), tape in orders(rules, path).items():
        row = rows[key]
        request = market(mode, 768)
        check = row["prefixChecks"][mode]
        identity = row["id"] + digest(request) + check["sha256"]
        proof = json.loads((proofs / hashlib.sha256(identity.encode()).hexdigest()).read_bytes())
        if digest(proof) != check["sha256"]:
            raise ValueError("Replay checksum mismatch")
        expected = ledger(request, tape)
        try:
            compare(expected, json.loads((refs / key).read_bytes())[mode])
            compare(expected, proof)
        except ValueError as e:
            raise ValueError((key, mode, str(e))) from e
    print("Verified", len(rows) * 3, "original and isolated daily ledgers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("refs", type=Path)
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--proof-dir", type=Path)
    parser.add_argument("--manifest", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--followup", action="store_true")
    group.add_argument("--candles", action="store_true")
    args = parser.parse_args()
    generate(args.root, args.refs, args.scan, args.followup, args.candles)
    if args.proof_dir:
        verify(args.refs, args.proof_dir, args.manifest, args.followup, args.candles)
