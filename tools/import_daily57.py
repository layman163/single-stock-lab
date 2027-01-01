"""Build reviewed Trade Lab target-weight ports from immutable Git objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A = "gistrec"
PROJECTS = {
    A: (
        "trade-lab",
        "f7a29deb5b2aadc67a5acefaf7db271e68917c9e",
        "deaa49cba5fec52007be65d83b05c23a619299da2e661658d8869cf2ba4d4dea",
        "Aleksandr Kovalko",
        "MIT",
        "TradeLab",
    )
}
BASE = "src/trade_lab/"
MODULES = ["base", "_trend_layers", "donchian_trend", "pma_ratio", "tsmom", "regime_sma_cross"]
RULES = {
    "RegimeSMACrossStrategy": (
        "regime_sma_cross",
        "长趋势门控均线状态",
        "20日均线高于100日且收盘高于200日均线时目标满仓，其余空仓。",
        "return int(len(xs)>=200 and math.fsum(xs[-20:])/20>math.fsum(xs[-100:])/100 and above(200))",
    ),
    "DonchianTrendEnsembleStrategy": (
        "donchian_trend",
        "多周期通道状态与双均线过滤",
        "按前20、50、100日收盘通道独立锁存突破状态，三票均值再要求收盘同时在100和200日均线上方。不启用可选BTC过滤。",
        """
for n in (20,50,100):
    if len(xs)>n:
        prev=xs[-n-1:-1]
        if c>max(prev):
            self.states[n]=1
        elif c<min(prev):
            self.states[n]=0
raw=sum(self.states.values())/3 if above(100) and above(200) else 0
""",
    ),
    "PriceMaRatioStrategy": (
        "pma_ratio",
        "价格均线五票波动调仓",
        "收盘高于5、10、20、50、100日均线的票数除以5。未就绪的窗口计零，无额外趋势过滤。",
        """
raw=sum(above(n) for n in (5,10,20,50,100))/5
""",
    ),
    "TimeSeriesMomentumStrategy": (
        "tsmom",
        "多期收益投票与长均线过滤",
        "30、90、180、365根正收益各投一票，除以4，未就绪计零。另要求收盘高于200日均线。",
        """
raw=sum(len(xs)>n and c>xs[-1-n] for n in (30,90,180,365))/4 if above(200) else 0
""",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。筛查时1星。原加密资产日线转单股。原版按滞后一根的权重计收盘到收盘收益，按换手扣0.1%费用和0.05%滑点，无股数。平台每日按收盘权益折整股，次开市价，默认单边0.05%，不另模拟滑点。满仓或跳空可能反复拒单，实际持仓可能持续偏离目标，不代表可投资业绩。"
DISCLOSURES = {
    "RegimeSMACrossStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为13/8、15/36、22/15、6/34、3/52。两档演示最低权益约9407、83828，三组10万探针最低约73349。部分样本成交稀疏。部分场景拒单多于成交，结果受执行限制影响大。",
    "DonchianTrendEnsembleStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为84/0、204/2、128/1、99/0、95/0。两档演示最低权益约10000、100000，三组10万探针最低约80286。换手频繁，成本敏感。",
    "PriceMaRatioStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为493/8、636/52、476/4、498/0、514/0。两档演示最低权益约9819、98161，三组10万探针最低约80676。换手频繁，成本敏感。",
    "TimeSeriesMomentumStrategy": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为174/1、313/18、138/0、101/0、95/0。两档演示最低权益约9744、97399，三组10万探针最低约81983。换手频繁，成本敏感。",
}


def logic_for(body):
    from textwrap import indent

    return (
        """import math

class DailySignal:
    def __init__(self):
        self.prices=[]
        self.states={20:0,50:0,100:0}
        self.weight=0

    def step(self,c):
        xs=self.prices
        xs.append(c)
        if len(xs)>366:
            xs.pop(0)
        def above(n):
            return len(xs)>=n and c>math.fsum(xs[-n:])/n
"""
        + indent(body.strip(), "        ")
        + (
            ""
            if body.startswith("return ")
            else """
        target=0
        if raw and len(xs)>30:
            r=[xs[i]/xs[i-1]-1 for i in range(-30,0)]
            mean=math.fsum(r)/30
            vol=math.sqrt(math.fsum((x-mean)**2 for x in r)/29*365)
            if vol:
                target=min(1,raw*0.25/vol)
        if not target or not self.weight or abs(target-self.weight)>=0.05:
            self.weight=target
        return self.weight
"""
        )
    )


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    paths = (
        [BASE + "strategies/" + m + ".py" for m in MODULES]
        + [BASE + "backtest/" + m + ".py" for m in ("engine", "compare", "yearly")]
        + ["LICENSE"]
    )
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
    for name, (module, title, note, body) in RULES.items():
        path = BASE + "strategies/" + module + ".py"
        raw = blobs[path]
        (cls,) = [x for x in ast.parse(raw).body if isinstance(x, ast.ClassDef) and x.name == name]
        lines = [cls.lineno, cls.end_lineno]
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            license_id,
            COMMON
            + (
                ""
                if module == "regime_sma_cross"
                else "保留365年化、30日样本波动率、25%目标波动和100%上限。进出不设门槛，其他权重变化至少5个百分点才更新。"
            )
            + note
            + DISCLOSURES.get(name, ""),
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
