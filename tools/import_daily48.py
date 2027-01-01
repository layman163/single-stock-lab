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

A = "adibhos"
PROJECTS = {
    A: (
        "technical-rules-replication",
        "80d315fc01ca02a4f172b798c7bdde851f5c129a",
        "9700af6f8bd735f7aaa3d2b44a78d0cc19bc2051057fc14e9fce355dc160f6f3",
        "Adib Hossain",
        "MIT",
        "BLLResearch",
    )
}
BASE = "src/techrules/"
FILES = {A: ("LICENSE", BASE + "reality_check.py", "scripts/index_study.py")}
COSTS = {
    A: "复现指数研究的无费多空目标，原版按收盘到收盘计对数收益，不是另行配置的ETF实盘模型。平台用所选个股每天再平衡。来源筛查时0星。"
}
DISCLOSURES = {
    "BFMA": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为82/6、79/46、49/29、183/138、147/63。两档演示最低权益约9106、91823，三组10万探针最低约87774。部分场景拒单频繁，现金约束显著影响回放。",
    "BTRB": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为374/23、395/107、296/118、167/51、180/77。两档演示最低权益约8662、54996，三组10万探针最低约69629。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
}
HOLD = """
if i<s.until:return s.side
if i==s.until:return 0
if trigger:
    s.side=trigger
    s.until=i+10
return trigger"""
RULES = {
    "BFMA": (
        A,
        BASE + "rules.py",
        "均线越界固定持仓",
        "当日收盘与50日均线比较，首次越过均线才触发，前日须已形成均线。持有10根，期间忽略新信号，第11根强制空仓。",
        """s.flow+=c
s.vols.append(s.flow)
if i<49:return 0
avg=(s.flow-(s.vols[-51] if i>=50 else 0))/50
state=1 if c>avg else -1 if c<avg else 0
trigger=state if i>=50 and state!=s.prev else 0
s.prev=state"""
        + HOLD,
    ),
    "BTRB": (
        A,
        BASE + "rules.py",
        "前收盘区间定时突破",
        "收盘突破前50根收盘极值即触发多空，可连续创新高或新低。持有10根，期间忽略新信号，第11根强制空仓。",
        """if i<50:return 0
prior=C[-51:-1]
trigger=1 if c>max(prior) else -1 if c<min(prior) else 0"""
        + HOLD,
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
            if isinstance(n, ast.FunctionDef) and n.name == "positions"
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
