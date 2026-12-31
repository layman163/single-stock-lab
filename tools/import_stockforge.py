"""Pin and port daily pandas position functions without executing upstream Python."""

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
    "localghosters": (
        "StockForge",
        "4a534c0d00f61c04b41af397ebd878810d097f2a",
        "0ea4c1ffa2c24f18fcdc041d3754896521a2adc9ee7906ac9ae79c75a54da621",
        "StockForge",
    )
}
MODULES = (
    "indicators",
    "regime",
    "trend_breakout",
    "mean_reversion",
    "momentum",
    "trend_filter",
    "sma_crossover",
    "selector",
    "registry",
)
FILES = ("LICENSE", "config.py", "backtesting/engine.py", *(f"strategies/{m}.py" for m in MODULES))

WILDER = """
if not i:
    s.atr=h-l
    s.plus=s.minus=s.gain=s.loss=0
    s.adx=float('nan')
else:
    a=h-H[-2]
    b=L[-2]-l
    delta=c-C[-2]
    s.plus=(13*s.plus+(a if a>b and a>0 else 0))/14
    s.minus=(13*s.minus+(b if b>a and b>0 else 0))/14
    s.atr=(13*s.atr+max(h-l,abs(h-C[-2]),abs(l-C[-2])))/14
    if s.plus+s.minus:
        dx=100*abs(s.plus-s.minus)/(s.plus+s.minus)
        s.adx=dx if s.adx!=s.adx else (13*s.adx+dx)/14
    n=1 if i==1 else PERIOD
    s.gain=((n-1)*s.gain+max(delta,0))/n
    s.loss=((n-1)*s.loss+max(-delta,0))/n
rsi=100*s.gain/(s.loss+s.gain) if s.loss+s.gain else float('nan')
"""
VOL = """
if i:
    s.vols.append(c/C[-2]-1)
if i>=WINDOW:
    data=s.vols[-WINDOW:]
    mean=sum(data)/WINDOW
    vol=(sum((x-mean)**2 for x in data)/(WINDOW-1))**0.5
    s.slow.append(vol)
"""
RULES = {
    "momentum_12_1": (
        "跳月动量",
        "21日前收盘高于252日前收盘时持有。",
        "return int(i>=252 and C[-22]/C[-253]-1>0)",
    ),
    "trend_filter_vol10": (
        "三周期投票与波动预算",
        "收盘超过50、100、200日均线各占三分之一，再按60日波动率限制年化风险至10%。",
        VOL.replace("WINDOW", "60")
        + """
if i<60:
    return 0
votes=sum(1 for n in (50,100,200) if i>=n-1 and c>sum(C[-n:])/n)/3
return votes*(min(1,0.1/(vol*252**0.5)) if vol else 1)
""",
    ),
    "sma_crossover_filtered": (
        "五项确认均线",
        "20日均线高于50日且通过ADX、ATR间距、RSI、MACD与成交量确认入场，均线反向离场。",
        WILDER.replace("PERIOD", "14")
        + """
s.vols.append(v)
if not i:
    s.fast=s.long=c
    s.line=0
s.fast+=(c-s.fast)*2/13
s.long+=(c-s.long)*2/27
macd=s.fast-s.long
s.line+=(macd-s.line)/5
if i>=49:
    diff=sum(C[-20:])/20-sum(C[-50:])/50
    if diff<0:
        s.active=False
    elif diff>0 and s.adx>=20 and diff>=0.5*s.atr and rsi>50 and macd>s.line and v>=sum(s.vols[-20:])/20:
        s.active=True
return int(s.active)
""",
    ),
    "regime_long": (
        "趋势与区间切换",
        "持续维护20/10日通道及RSI2反转状态。ADX择路，波动排名前20%或中性期空仓。",
        WILDER.replace("PERIOD", "2")
        + VOL.replace("WINDOW", "20")
        + """
s.up=not (i>=10 and c<min(L[-11:-1])) if s.up else i>=20 and c>max(H[-21:-1])
s.down=not (i>=4 and c>sum(C[-5:])/5) if s.down else rsi<10
if len(s.slow)<252:
    return 0
window=s.slow[-252:]
rank=(sum(x<vol for x in window)+(1+sum(x==vol for x in window))/2)/252
return int(rank<0.8 and ((s.adx>=25 and s.up) or (s.adx<=20 and s.down)))
""",
    ),
}


def records(owner, root):
    repo, commit, mit, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != mit
    ):
        raise ValueError("Wrong source revision or license")
    path = "strategies/registry.py"
    raw = blob(path)
    files = {p: digest(blob(p)) for p in FILES}
    for name, (title, note, step) in RULES.items():
        key = framework + "_" + name
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            "MIT",
            note
            + " 原版日线目标权重，每日收盘权益折整股，次日开盘按平台费率成交，满仓可能拒单，次日重新计算，不复现原收益。",
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        row.update(
            author=owner,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: MIT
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
        delta=int(self.broker.getvalue()*w/c)-self.position.size
        if delta>0:
            self.buy(size=delta)
        elif delta<0:
            self.sell(size=-delta)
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
