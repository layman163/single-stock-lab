"""Build reviewed Swing Agent target-weight ports from immutable Git objects."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from import_daily_bt import read
from import_user_rules import digest, entry

A = "zdh2292390"
PROJECTS = {
    A: (
        "swing-agent",
        "684a59c3ff937d2208959decdf0d21c3355a4d64",
        "a3dbe2e049a9f6707857d0d68034b0237d08710f4aedb34da011e50b17ee61ba",
        "Swing Agent authors",
        "MIT",
        "SwingOffline",
    )
}
MODULES = [
    "tradebot.strategies." + name
    for name in ("base", "indicators", "swing", "reversal", "momentum")
] + ["tradebot.backtest.metrics", "tradebot.backtest.engine"]
RULES = {
    "TrendPullback": (
        "swing",
        "趋势回调转强",
        "收盘与50日均线均高于200日均线，RSI14从40下方回升至40时入，RSI超过65或收盘低于200日线时退。2.5倍ATR跟踪。",
        2.5,
        """
enter=n>=200 and c>avg(200) and avg(50)>avg(200) and self.prev_rsi<40<=rsi
leave=rsi>65 or (n>=200 and c<avg(200))
self.prev_rsi=rsi
""",
    ),
    "Breakout": (
        "swing",
        "量确认通道突破",
        "收盘突破前55日最高收盘且高于100日均线，成交量超过含当日20日均量1.2倍时入。收盘跌破前20日最低收盘时退。2.5倍ATR跟踪。",
        2.5,
        """
enter=n>=100 and c>max(xs[-56:-1]) and c>avg(100) and v>1.2*math.fsum(vs[-20:])/20
leave=n>20 and c<min(xs[-21:-1])
""",
    ),
    "OversoldBounce": (
        "reversal",
        "深跌后阳向确认",
        "较前20日最高价跌至少8%并满足其一（RSI14低于30或收盘跌破两倍标准差下轨），次日收涨才入。RSI超过55、收复20日线或持满10根退。固定2倍ATR。",
        2,
        """
enter=self.oversold and c>xs[-2]
self.oversold=False
if n>20:
    mid=avg(20)
    sd=math.sqrt(math.fsum((x-mid)**2 for x in xs[-20:])/19)
    self.oversold=(rsi<30 or c<mid-2*sd) and c<=max(hs[-21:-1])*0.92
leave=rsi>55 or (n>=20 and c>avg(20)) or self.bars>=10
""",
    ),
    "BottomRecovery": (
        "reversal",
        "低点抬高后突破",
        "低点左右各5根确认，较含该低点的120根高点回落至少12%，低点抬高后突破前10日最高且站上较5日前抬升的20日线。跌破低点或20日线减ATR时退。2.5倍ATR跟踪。",
        2.5,
        """
if pivot:
    self.older,self.bottom=self.bottom,ls[-6]
    if n>=25:
        self.prior=max(hs[-125:-5])
enter=(n>=25 and self.prior>0 and self.older>0 and self.bottom>self.older and 1-self.bottom/self.prior>=0.12
       and c>max(hs[-11:-1]) and c>self.bottom and c>avg(20) and avg(20)>math.fsum(xs[-25:-5])/20)
leave=c<self.bottom or (n>=20 and c<avg(20)-self.atr)
""",
    ),
    "DoubleBottom": (
        "reversal",
        "双底颈线收盘确认",
        "左右各5根确认两低点，间隔15至60根，价差不超3%，首底回落至少10%，颈线反弹至少5%，次底40根内收盘破颈线才入。跌破次底或20日线减ATR时退。2.5倍ATR跟踪。",
        2.5,
        """
if pivot:
    b=n-6
    for a in reversed(self.lows):
        if b-a>60:
            break
        if b-a<15 or abs(ls[b]/ls[a]-1)>0.03 or min(ls[a+1:b])<min(ls[a],ls[b]):
            continue
        neck=max(hs[a:b+1])
        if neck/max(ls[a],ls[b])-1<0.05 or 1-ls[a]/max(hs[max(0,a-120):a+1])<0.10:
            continue
        self.patterns.append((b,neck))
        break
    self.lows.append(b)
waiting=[]
enter=False
for b,neck in self.patterns:
    if n-1>b+40 or c<ls[b]:
        continue
    if c>neck:
        enter=True
        self.bottom=ls[b]
    else:
        waiting.append((b,neck))
self.patterns=waiting
leave=c<self.bottom or (n>=20 and c<avg(20)-self.atr)
""",
    ),
}
COMMON = "标准化研究回放，原成本及收益不可直接比较。筛查时0星。按原版离线单股测试，无SPY时不启用大盘过滤。保留五个名额中的一个，目标20%或空仓。原版次开持仓按开盘间收益计，零佣金、换手滑点0.02%，无股数，原未平仓交易表按倒数第二根收盘估值。平台末根收盘估值，逐日收盘按实际权益折整股，次开市价、默认单边0.05%，无额外滑点，拒单可能偏离目标，不代表可投资业绩。ATR14按原版日终用当日最低价判断，跟踪线先用最高收盘更新，触发只改变目标，无盘中保护价成交。退出后同根可重新入场。"
DISCLOSURES = {
    "TrendPullback": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为20/0、42/0、17/0、0/0、2/0。两档演示最低权益约9524、95146，三组10万探针最低约97411。部分样本成交稀疏。",
    "Breakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、61/0、35/0、40/0。两档演示最低权益约10000、100000，三组10万探针最低约97554。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
    "OversoldBounce": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为117/0、237/0、216/0、206/0、204/0。两档演示最低权益约9032、90181，三组10万探针最低约74865。换手频繁，成本敏感。",
    "BottomRecovery": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为102/0、255/0、71/0、88/0、81/0。两档演示最低权益约9936、99354，三组10万探针最低约95107。换手频繁，成本敏感。",
    "DoubleBottom": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为0/0、0/0、9/0、23/0、15/0。两档演示最低权益约10000、100000，三组10万探针最低约96028。两档演示无成交，仅探针有成交。部分样本成交稀疏。",
}


def logic_for(name, mult, body):
    from textwrap import indent

    return (
        """import math

class DailySignal:
    def __init__(self):
        self.closes=[]
        self.highs=[]
        self.lows_data=[]
        self.volumes=[]
        self.held=False
        self.bars=0
        self.prev_rsi=0
        self.oversold=False
        self.older=self.bottom=self.prior=0
        self.lows=[]
        self.patterns=[]

    def step(self,h,low,c,v):
        xs,hs,ls,vs=self.closes,self.highs,self.lows_data,self.volumes
        xs.append(c)
        hs.append(h)
        ls.append(low)
        vs.append(v)
        n=len(xs)
        def avg(k):
            return math.fsum(xs[-k:])/k
        tr=h-low if n==1 else max(h-low,abs(h-xs[-2]),abs(low-xs[-2]))
        self.atr=tr if n==1 else self.atr*(1-1/14)+tr/14
        if n>1:
            gain=max(0,c-xs[-2])
            loss=max(0,xs[-2]-c)
            self.gain=gain if n==2 else self.gain*(1-1/14)+gain/14
            self.loss=loss if n==2 else self.loss*(1-1/14)+loss/14
        rsi=(100-100/(1+self.gain/self.loss) if self.loss else 100) if n>=15 else 50
        pivot=n>=11 and ls[-6]<min(ls[-11:-6]) and ls[-6]<=min(ls[-5:])
        if self.held:
            self.bars+=1
"""
        + indent(body.strip(), "        ")
        + f"""
        if self.held:
            if {name != "OversoldBounce"}:
                self.peak=max(self.peak,c)
                self.stop=max(self.stop,self.peak-{mult}*self.atr)
            if leave or low<=self.stop:
                self.held=False
        if not self.held and enter:
            self.held=True
            self.peak=c
            self.stop=c-{mult}*self.atr
            self.bars=0
        return 0.2 if self.held else 0
"""
    )


def records(owner, root):
    repo, commit, license_hash, author, license_id, framework = PROJECTS[owner]
    paths = [m.replace(".", "/") + ".py" for m in MODULES] + [
        "tests/conftest.py",
        "tests/test_reversal.py",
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
    for name, (module, title, note, mult, body) in RULES.items():
        path = "tradebot/strategies/" + module + ".py"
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
        logic = logic_for(name, mult, body)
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
        w=self.rule.step(self.data.high[0],self.data.low[0],c,self.data.volume[0])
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
    excluded = "tradebot/strategies/momentum.py"
    recs.append(
        {
            "owner": A,
            "revision": PROJECTS[A][1],
            "path": excluded,
            "name": "High52Breakout",
            "sha256": rows[0]["sourceFiles"][excluded],
            "reason": "inactive on both demos and all probes",
            "id": None,
        }
    )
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
