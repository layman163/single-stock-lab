"""Offline only: exercise clipping, a gain above 99% and a margin rejection."""

import argparse
import csv
import io
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import verify_daily53 as batch
from import_daily53 import A, records
from verify_causal_ports import run


def scenario(i, rejection):
    rows = list(csv.reader(io.StringIO(batch.market("trend", 768)["prices"])))
    p = float(rows[i + 1][5])
    for j, m in enumerate(([1.4] if rejection else [1.01, 2.1, 2.05, 0.70, 0.68]), start=i + 2):
        price = p * m
        rows[j][2:6] = [f"{price * x:.6f}" for x in (1, 1.0001, 0.9999, 1)]
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    return {"source": "csv", "prices": buf.getvalue()}


def check(root):
    catalog = {r["id"]: r for r in batch.oss_catalog.load()["entries"]}
    tapes = {
        k: t.split(",")
        for k, m, t in (line.split(":") for line in batch.ORDERS.read_text().splitlines())
        if m == "trend"
    }
    for item, _, src in records(A, root):
        k = item["id"]
        i = next(i for i, v in enumerate(tapes[k]) if v)
        for reject in (False, True):
            req = scenario(i, reject)
            traces = batch.bt.isolated(
                batch.reference,
                {
                    "prices": req["prices"],
                    "fee": 0.001,
                    "cash": 100000,
                    "name": item["name"],
                    "source": src,
                },
            )
            for rate, t in zip((0.001, 0.0005), traces, strict=True):
                batch.account(req["prices"], t, 100000, rate, item["name"])
                if t[i][0] <= 0 or t[i + 1][7] != int(reject):
                    raise ValueError("Gap did not reach requested path")
            expected = batch.ledger(req, [s[0] for s in traces[1]])
            batch.compare(expected, run(catalog[k], req))
            if not reject:
                bars = list(csv.DictReader(io.StringIO(req["prices"])))
                first, second = expected["fills"][:2]
                if (
                    first[0] != i + 1
                    or first[2] != float(bars[i + 1]["High"])
                    or second[0] != i + 3
                    or second[2] != float(bars[i + 3]["Low"])
                    or second[1] not in (-math.ceil(first[1] / 5), -first[1])
                ):
                    raise ValueError((item["name"], first, second))
                print(item["name"], first[1], second[1], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tradebot", type=Path)
    check(parser.parse_args().tradebot)
