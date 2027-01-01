"""Build reviewed daily single-stock exposure ports from immutable source objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily47 import RISK
from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

A = "CrazyAlgo"
PROJECTS = {
    A: (
        "technical-analysis-strategies",
        "49497e6183f8d6278365457a631fbeb87ba14fb3",
        "f2f9c1628b7f7bdda0f213ea3bb58798b656476e25e6a6384dbe4a00f5b59d1d",
        "CrazyAlgo",
        "MIT",
        "CrazyAlgo",
    )
}
BASE = "src/technical_analysis/"
FILES = {A: ("LICENSE", BASE + "indicators/vwap.py", BASE + "evaluation/backtest.py")}
COSTS = {
    A: "来源筛查时0星。上游只给方向，无原生股数或成交反馈。按研究约定将+1/0/−1分别映射为全仓多/空仓/全仓空，逐日再平衡。上游独立评估器按收盘收益及换手0.1%计费，平台次开整股，可能因拒单偏离目标，不代表原收益。"
}
DISCLOSURES = {
    "FullGap": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为60/20、46/27、10/2、8/2、10/2。两档演示最低权益约10000、100000，三组10万探针最低约96653。部分样本成交稀疏。",
    "VWAPCross": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为33/3、20/10、10/4、19/5、21/6。两档演示最低权益约10000、100000，三组10万探针最低约95631。",
    "VWAPRetest": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为4/1、4/1、6/1、12/0、10/4。两档演示最低权益约10000、100000，三组10万探针最低约97626。部分样本成交稀疏。",
}
VWAP = """s.flow+=(h+l+c)/3*v
s.valid+=v
avg=s.flow/s.valid if s.valid else float('nan')
"""
RULES = {
    "FullGap": (
        A,
        BASE + "strategies/gap_trading.py",
        "整根缺口顺势",
        "当日最低严格高于前高则做多，最高严格低于前低则做空，其余空仓。须等今日收盘确认整根缺口。",
        """if not i:return 0
return 1 if l>H[-2] else -1 if h<L[-2] else 0""",
    ),
    "VWAPCross": (
        A,
        BASE + "strategies/vwap_crossover.py",
        "累计量权均价穿越",
        "按日线典型价自样本起点累计量权均价，非逐笔均价。仅收盘上穿或下穿当天给多或空，未穿越即空仓。",
        VWAP
        + """prior=s.prev
s.prev=avg
if not i:return 0
return 1 if c>avg and C[-2]<=prior else -1 if c<avg and C[-2]>=prior else 0""",
    ),
    "VWAPRetest": (
        A,
        BASE + "strategies/vwap_pullback.py",
        "累计量权回踩确认",
        "按日线典型价自样本起点累计量权均价，非逐笔均价。此前五根至少四次收在均价同侧，当天触线回到该侧且实体顺向才给多或空，否则空仓。",
        VWAP
        + """prior=s.slow[-5:]
s.slow.append(1 if c>avg else -1 if c<avg else 0)
if i<5:return 0
if prior.count(1)>=4 and l<=avg<c and c>o:return 1
if prior.count(-1)>=4 and h>=avg>c and c<o:return -1
return 0""",
    ),
}


def records(
    owner,
    root,
    *,
    projects=PROJECTS,
    rules=RULES,
    disclosures=DISCLOSURES,
    files_by_owner=FILES,
    costs=COSTS,
):
    repo, commit, license_hash, author, license_id, framework = projects[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != license_hash
    ):
        raise ValueError("Wrong source revision or license")
    for name, (source_owner, path, title, note, step) in rules.items():
        if source_owner != owner:
            continue
        raw = blob(path)
        cls = next(
            n
            for n in ast.parse(raw).body
            if isinstance(n, ast.FunctionDef) and n.name == "generate_signals"
        )
        lines = f"源文件第{cls.lineno}–{cls.end_lineno}行。"
        files = {file: digest(blob(file)) for file in (*files_by_owner[owner], path)}
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            RISK + costs[owner] + lines + note + disclosures.get(name, ""),
            framework,
        )
        logic = "import numpy as np\n" + signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        strategy = f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""
        row.update(
            author=author,
            sourceFunction=cls.name,
            sourceLines=[cls.lineno, cls.end_lineno],
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}#L{cls.lineno}-L{cls.end_lineno}
# Author: {author}
# Modified for StockLab: {name}, daily streaming, next-open integer orders
{notice}

{logic}
{strategy}
""",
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
