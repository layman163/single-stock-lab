"""Build reviewed QuantVol and Nifty target-weight ports from immutable Git objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A, B = "shreyescodes", "Sujal6308"
PROJECTS = {
    A: (
        "vol-regime-backtester",
        "3fb481ccef36889db696cb0aed3d5f334bb4e231",
        "1126322e2cc8d165adc4c792eeb195717de2bcc7b39be1ce77959d78e87ef685",
        "Shreyas (shreyescodes)",
        "MIT",
        "QuantVol",
    ),
    B: (
        "nifty-algo-reality-check",
        "50bf0d31c020e4d35dd939284dbb8ca234bb1f2e",
        "a8d5cd1c71b20c63e1436c509f56c3ae9fc97b7429e8e608f320efeedcaefa48",
        "Sujal6308",
        "MIT",
        "NiftyCash",
    ),
}
BASE = "src/quantvol/"
MODULES = ["regimes", "metrics", "engine", "strategies.base", "strategies.ma_crossover"]
SCRIPT = "low_turnover_test.py"
RULES = {
    "RegimeFilteredMovingAverageCrossover": (
        A,
        BASE + "strategies/ma_crossover.py",
        "波动分区过滤双均线",
        "20日均线高于100日且年化波动低于20%时目标满仓，其他空仓。",
        "return int(math.fsum(xs[-20:])/20>avg and vol<0.20)",
    ),
    "run_vol_target": (
        B,
        SCRIPT,
        "波动预算与调仓缓冲",
        "不设趋势过滤，20日简单收益样本波动按252日年化，目标12%除以波动，上限满仓，零波动或未就绪时空仓。权重变化达到5个百分点或目标到达0或1才更新权重，持有权重期间仍逐日折股。",
        """
target=min(1,0.12/vol) if vol else 0
if target in (0,1) or abs(target-self.weight)>=0.05:
    self.weight=target
return self.weight
""",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。筛查时1星。原版按滞后一根的权重计收盘到收盘收益，无股数。平台每日按收盘权益折整股，次开市价，默认单边0.05%，不另模拟滑点或现金利息。满仓或跳空可能反复拒单，实际持仓可能持续偏离目标，不代表可投资业绩。"
COSTS = {
    A: "原SPY配置转单股，20日对数收益样本波动按252日年化，原换手费用0.02%、滑点0.03%。",
    B: "原Nifty指数转单股，原闲置资金年息6.5%，单边换手费用0.1%。",
}
DISCLOSURES = {
    "RegimeFilteredMovingAverageCrossover": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为81/13、38/150、13/7、3/7、0/43。两档演示最低权益约9680、98818，三组10万探针最低约97070。冲击场景无成交。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "run_vol_target": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为490/0、932/0、678/0、710/0、697/0。两档演示最低权益约8187、81803，三组10万探针最低约64859。换手频繁，成本敏感。有场景权益不足初始资金七成，回撤风险高。",
}


def logic_for(owner, body):
    from textwrap import indent

    change = "math.log(xs[i]/xs[i-1])" if owner == A else "xs[i]/xs[i-1]-1"
    return (
        f"""import math

class DailySignal:
    def __init__(self):
        self.prices=[]
        self.weight=0

    def step(self,c):
        xs=self.prices
        xs.append(c)
        if len(xs)>100:
            xs.pop(0)
        if len(xs)<{100 if owner == A else 21}:
            return 0
        r=[{change} for i in range(-20,0)]
        mean=math.fsum(r)/20
        vol=math.sqrt(math.fsum((x-mean)**2 for x in r)/19*252)
"""
        + ("        avg=math.fsum(xs)/100\n" if owner == A else "")
        + indent(body.strip(), "        ")
        + "\n"
    )


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    paths = (
        [BASE + m.replace(".", "/") + ".py" for m in MODULES] + [BASE + "assets/spy.yaml"]
        if owner == A
        else [SCRIPT]
    ) + ["LICENSE"]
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
    for name, (project, path, title, note, body) in RULES.items():
        if owner != project:
            continue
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
            COMMON + COSTS[owner] + note + DISCLOSURES.get(name, ""),
            framework,
        )
        logic = logic_for(owner, body)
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
        w=self.rule.step(c)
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
