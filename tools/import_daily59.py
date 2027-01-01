"""Build reviewed Quant Research target-weight ports from immutable Git objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A = "0xh0551"
PROJECTS = {
    A: (
        "Quant_research",
        "0218f55de06d24ce389a2fc1c2f9ff504d52dbee",
        "4308c5193474373a80ac4f93802ac77a99aa125a895ed04a562fe8d5478608a4",
        "Quant Research Contributors",
        "MIT",
        "QRDaily",
    )
}
MODULES = ["src.features.library", "src.strategies.rules", "src.backtesting.engine"]
SCRIPT = "src/strategies/rules.py"
RULES = {
    "hammer_pattern": (
        "长影线方向锁存",
        "下影至少两倍实体且上影短于实体则满仓，反向则清仓，不限阴阳，实体下限1e-9。",
        """
size=max(1e-9,abs(c-o))
upper=h-max(o,c)
lower=min(o,c)-low
if lower>=2*size and upper<size:
    self.weight=1
elif upper>=2*size and lower<size:
    self.weight=0
""",
    ),
    "engulfing": (
        "异色实体放大锁存",
        "前阴今阳且实体超过前日实体1.2倍则满仓，前阳今阴且同样放大则清仓。前实体下限1e-9。原名吞没，实际不要求覆盖前日实体。",
        """
body=c-o
if abs(body)>1.2*max(1e-9,abs(self.previous)):
    if self.previous<0 and body>0:
        self.weight=1
    elif self.previous>0 and body<0:
        self.weight=0
self.previous=body
""",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。筛查时0星。原加密日线转单股，目标在事件间保持。原版无股数，信号后一根变仓并按换手扣0.1%费和0.02%滑点，再下一根计收盘间收益。平台每日按收盘权益折整股，次开市价，默认单边0.05%，不另模拟滑点。满仓或跳空可能反复拒单，实际持仓可能持续偏离目标，不代表可投资业绩。"
DISCLOSURES = {
    "hammer_pattern": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、25/24、15/116、24/13。两档演示最低权益约10000、100000，三组10万探针最低约29921。两档演示无成交，仅探针有成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
    "engulfing": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为22/8、21/66、52/141、70/122、70/145。两档演示最低权益约9285、82891，三组10万探针最低约57899。部分场景拒单多于成交，结果受执行限制影响大。有场景权益不足初始资金七成，回撤风险高。",
}


def logic_for(body):
    from textwrap import indent

    return (
        """class DailySignal:
    def __init__(self):
        self.weight=0
        self.previous=0

    def step(self,o,h,low,c):
"""
        + indent(body.strip(), "        ")
        + "\n        return self.weight\n"
    )


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    paths = [m.replace(".", "/") + ".py" for m in MODULES] + [
        "src/analysis/global_report.py",
        "configs/research.yaml",
        "LICENSE",
    ]
    blobs = {p: read(root, commit, p) for p in paths}
    files = {p: digest(b) for p, b in blobs.items()}
    if (
        files["LICENSE"] != license_hash
        or subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
    ):
        raise ValueError("Wrong revision or license")
    notice = "\n".join(
        "# " + line.rstrip() if line.strip() else "#"
        for line in blobs["LICENSE"].decode().splitlines()
    )
    for name, (title, note, body) in RULES.items():
        path = SCRIPT
        raw = blobs[path]
        (cls,) = [
            x
            for x in ast.parse(raw).body
            if isinstance(x, (ast.ClassDef, ast.FunctionDef)) and x.name == name
        ]
        lines = [cls.lineno, cls.end_lineno]
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            COMMON + note + DISCLOSURES.get(name, ""),
            framework,
        )
        logic = logic_for(body)
        row.update(
            author=author,
            sourceFunction=name,
            sourceLines=lines,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}#L{lines[0]}-L{lines[1]}
# Modified for StockLab: stream daily weights, size integer next-open orders
{notice}
import backtrader as bt
{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.open[0],self.data.high[0],self.data.low[0],c)
        self.order_target_size(target=int(self.broker.getvalue()*w/c))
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
        collect=lambda root: {"entries": [r for _, r, _ in records(owner, root)]},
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
