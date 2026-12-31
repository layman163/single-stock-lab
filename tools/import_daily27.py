"""Build reviewed daily Quant Tools position ports from immutable source objects."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

PROJECTS = {
    "scaso01": (
        "quant-tools",
        "3f5c11358e542fb216d20da1b8e618db9031e6d9",
        "fcf1a64b6c813f234da6a03f6565c73136d5b1cc97d42dd33560c34a5ea665c3",
        "Sean Caso",
        "MIT",
        "QuantTools",
    )
}
SOURCE = "src/quant_tools/backtest/strategies_advanced.py"
ENGINE = "src/quant_tools/backtest/engine.py"
FILES = (SOURCE, ENGINE, "LICENSE", "tests/test_strategies_advanced.py")
RULES = {
    "mean_reversion": (
        "双向偏离与中性区",
        "20日样本标准分低于−2做多，高于2做空，绝对值小于0.5归零，极低方差保持原方向。",
        """
if i>=19:
    avg=sum(C[-20:])/20
    std=(sum((x-avg)**2 for x in C[-20:])/19)**.5
    if std>=1e-12:
        z=(c-avg)/std
        if z<-2:
            s.side=1
        elif z>2:
            s.side=-1
        elif abs(z)<.5:
            s.side=0
return s.side
""",
    ),
    "breakout": (
        "放量收盘通道反手",
        "收盘突破此前20日收盘极值时转向，前20日均量为正时须高于均量，否则不设量门槛。",
        """
if i>=20:
    avg=sum(s.vols[-20:])/20
    if avg<=0 or v>avg:
        if c>max(C[-21:-1]):
            s.side=1
        elif c<min(C[-21:-1]):
            s.side=-1
s.vols.append(v)
return s.side
""",
    ),
    "volatility_targeting": (
        "滞后一日波动预算",
        "按截至昨日的20个简单收益样本标准差定仓，目标年化15%，上限100%。按收盘权益折整股，可能拒单。",
        """
if i<21:
    return 0
r=[(C[j]-C[j-1])/C[j-1] for j in range(i-20,i)]
avg=sum(r)/20
std=(sum((x-avg)**2 for x in r)/19)**.5
return 1 if std<1e-12 else min(1,.15/(252**.5)/std)
""",
    ),
}


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    for name, (title, note, step) in RULES.items():
        weighted = name == "volatility_targeting"
        path = SOURCE
        raw = blob(path)
        files = {file: digest(blob(file)) for file in FILES}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            note
            + ("" if weighted else "方向映射为多一股、空仓或空一股。")
            + " 原版收盘收益按仓位变化扣0.1%，标准化研究回放按次开市价、每边0.05%，不复现原收益。",
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        action = (
            """        delta=int(self.broker.getvalue()*w/c)-self.position.size
        if delta>0:
            self.buy(size=delta)
        elif delta<0:
            self.sell(size=-delta)
"""
            if weighted
            else """        self.order_target_size(target=w)
"""
        )
        row.update(
            author=author,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(None,self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
{action}""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": row["id"],
            },
            row,
            logic,
        )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": [row for _, row, _ in records(owner, root) if row]},
    )


def collect(roots):
    items = [x for owner in PROJECTS for x in records(owner, roots[owner])]
    rows = [row for _, row, _ in items if row]
    if {r["name"] for r, row, _ in items if row} != set(RULES) or len(rows) != len(RULES):
        raise ValueError("Missing or duplicate rule")
    recs = [x[0] for x in items]
    return {"entries": rows}, {"records": recs, "counts": Counter(r["reason"] for r in recs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    data, queue = collect(vars(args))
    args.output.write_text(json.dumps(data, ensure_ascii=False))
    args.inventory.write_text(json.dumps(queue, indent=2))
