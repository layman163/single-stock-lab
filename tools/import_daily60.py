"""Build reviewed Stock Daily direction ports from immutable Git objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A = "yudabitrends"
PROJECTS = {
    A: (
        "stock-daily",
        "a7d08b0cb0f7da3290d3510afe151a39bb4896f0",
        "2428aec7531520644e49a30163111fda8e041b4bfde180c1129b2bed95029470",
        "yudabitrends",
        "MIT",
        "StockDaily",
    )
}
SCRIPT = "scripts/strategies.py"
RULES = {
    "s1_trend_signal": (
        "排列与动量冷却",
        "第26根起内部判定，第30根才输出。收盘低于7日均线且7日线低于20日线则退出。非此排列且10日收益为正、距退出至少7根时进入。",
        """
if i>=25:
    fast=math.fsum(xs[-7:])/7
    bearish=c<fast<math.fsum(xs[-20:])/20
    if bearish and self.long:
        self.long=False
        self.last_sell=i
    elif not bearish and i-self.last_sell>=7 and c>xs[-11]:
        self.long=True
return int(i>=29 and self.long)
""",
    ),
    "s2_score_signal": (
        "多指标积分与持有期",
        "第253根起按均线排列、MACD、动量、RSI、布林带和波动率评分，第260根才输出。至少5分且离场满3根才入。持有满3根且当日非正分，或满2根空头排列且RSI大于50时退。另以信号日收盘价为基数，收盘跌超8%即退，或涨超20%且RSI大于70时退。只按收盘判断，不模拟盘中保护单。",
        """
if not i:
    self.fast=self.slow=c
self.fast+=(c-self.fast)*2/13
self.slow+=(c-self.slow)*2/27
diff=self.fast-self.slow
self.macd+=(diff-self.macd)*0.2
if i>=20:
    returns=[math.log(xs[j]/xs[j-1]) for j in range(-20,0)]
    self.vols.append(self.std(returns))
if i>=252:
    fast=math.fsum(xs[-7:])/7
    mid=math.fsum(xs[-20:])/20
    bearish=c<fast<mid
    moves=[xs[j]-xs[j-1] for j in range(-14,0)]
    gain=math.fsum(max(x,0) for x in moves)
    loss=math.fsum(max(-x,0) for x in moves)
    rsi=100*gain/(gain+loss) if gain+loss else 50
    score=-2 if bearish else 2
    score+=int(diff>self.macd)+int(c>math.fsum(xs[-200:])/200)
    score+=int(c>xs[-22])+int(c>xs[-64])
    score+=2*int(rsi<30)-2*int(rsi>75)
    score+=int(c<mid-2*self.std(xs[-20:]))
    score+=int(self.vols[-1]>1.25*math.fsum(self.vols[-20:])/20)
    if self.long:
        self.hold+=1
        if ((score<=0 and self.hold>=3) or (bearish and rsi>50 and self.hold>=2)
            or c<self.entry*0.92 or (c>self.entry*1.20 and rsi>70)):
            self.long=False
            self.last_sell=i
    elif score>=5 and i-self.last_sell>=3:
        self.entry=c
        self.long=True
        self.hold=0
return int(i>=259 and self.long)
""",
    ),
    "s3_momentum_signal": (
        "月初双区间动量锁存",
        "第253根起仅在月份变化首根决策，第260根才输出。252至21根前涨超5%且近21根收益高于负5%时入，前段跌超5%或后段跌超8%时退。周期探针无成交。",
        """
if i>=252 and month!=self.previous:
    older=xs[-22]/xs[-253]-1
    recent=c/xs[-22]-1
    if not self.long and older>0.05 and recent>-0.05:
        self.long=True
    elif self.long and (older< -0.05 or recent< -0.08):
        self.long=False
self.previous=month
return int(i>=259 and self.long)
""",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。筛查时1星。原SPY或QQQ日线信号转单股，按原signal字段，未就绪不持仓。原版没有股数、账户或费用。平台持多一股或空仓，次开市价、默认单边0.05%，无额外滑点。资金利用率可能极低，拒单可能导致持仓偏离目标，不代表可投资业绩。"
DISCLOSURES = {
    "s1_trend_signal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为44/0、44/0、19/0、39/0、43/0。两档演示最低权益约9991、99991，三组10万探针最低约99946。",
    "s2_score_signal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为56/0、56/0、25/0、27/0、31/0。两档演示最低权益约9958、99958，三组10万探针最低约99954。",
    "s3_momentum_signal": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为7/0、7/0、4/0、0/0、2/0。两档演示最低权益约9991、99991，三组10万探针最低约99979。部分样本成交稀疏。",
}


def logic_for(body):
    from textwrap import indent

    return (
        """import math

class DailySignal:
    def __init__(self):
        self.prices=[]
        self.long=False
        self.last_sell=-999
        self.previous=0
        self.macd=0
        self.vols=[]

    def std(self,values):
        mean=math.fsum(values)/20
        return math.sqrt(math.fsum((x-mean)**2 for x in values)/19)

    def step(self,c,month):
        xs=self.prices
        i=len(xs)
        xs.append(c)
"""
        + indent(body.strip(), "        ")
        + "\n"
    )


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    paths = [SCRIPT, "scripts/report.py", "LICENSE"]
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
# Modified for StockLab: stream daily signals, map LONG to one share at next open
{notice}
import backtrader as bt
{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(c,self.data.datetime.date(0).month)
        self.order_target_size(target=w)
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
