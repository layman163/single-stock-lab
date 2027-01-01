"""Daily single-share ports of TrendLab's fixed-size Rust strategy interface."""

import argparse
import json
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_systems import signal
from import_user_rules import digest, entry
from trendlab_oracle import BASE, HASHES, REV, sources

REPO = "https://github.com/trustdan/TrendLab"
AUTHOR = "TrendLab Contributors"
FRAME = "TrendLab"
PATH = BASE + "strategy.rs"
RISK = "标准化研究回放，原成本及收益不可直接比较，不代表可投资业绩。来源筛查时1星。保留原固定1股只做多、收盘判定、次开市价、零滑点、不加仓。原默认零佣金，平台单边0.05%。原版允许现金透支，平台资金不足会拒单。固定1股对总权益影响通常很小。"
DISCLOSURES = {
    "STARCBreakout": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为12/0、12/0、9/0、37/0、19/0。两档演示最低权益约9997、99997，三组10万探针最低约99950。部分样本成交稀疏。",
    "LarryWilliams": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为128/0、128/0、57/0、47/0、73/0。两档演示最低权益约10000、100000，三组10万探针最低约99948。",
    "HeikinAshiRegime": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为148/0、148/0、143/0、86/0、172/0。两档演示最低权益约10000、100000，三组10万探针最低约99972。",
    "Ichimoku": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为2/0、2/0、3/0、35/0、17/0。两档演示最低权益约9994、99994，三组10万探针最低约99930。部分样本成交稀疏。",
    "DmiAdx": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为36/0、36/0、23/0、43/0、35/0。两档演示最低权益约9998、99998，三组10万探针最低约99964。",
    "MACDAdx": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为90/0、90/0、41/0、33/0、29/0。两档演示最低权益约9953、99953，三组10万探针最低约99992。",
    "OscillatorConfluence": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为50/0、50/0、28/0、38/0、28/0。两档演示最低权益约9988、99988，三组10万探针最低约99971。",
    "DarvasBox": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为26/0、26/0、2/0、0/0、0/0。两档演示最低权益约9964、99964，三组10万探针最低约100000。部分样本成交稀疏。",
    "RSIBollinger": "1万、10万演示及趋势、周期、冲击的成交/拒单分别为11/0、11/0、8/0、26/0、20/0。两档演示最低权益约9932、99932，三组10万探针最低约99879。部分样本成交稀疏。",
}
TR = """tr=h-l if not i else max(h-l,abs(h-C[-2]),abs(l-C[-2]))
s.vols.append(tr)
"""
RSI = """if i<14:return False,False
if i==14:
    ds=[C[j]-C[j-1] for j in range(1,15)]
    s.g=sum(max(x,0) for x in ds)/14
    s.loss=sum(max(-x,0) for x in ds)/14
else:
    s.g=s.g*(1-1/14)+max(c-C[-2],0)*(1/14)
    s.loss=s.loss*(1-1/14)+max(C[-2]-c,0)*(1/14)
old=s.prev
s.prev=100 if not s.loss else 100-100/(1+s.g/s.loss)
"""
DMI = (
    TR
    + """u=h-H[-2] if i else 0
d=L[-2]-l if i else 0
p=u if u>max(d,0) else 0
m=d if d>max(u,0) else 0
if i<=13:
    s.up+=p
    s.down+=m
    s.flow+=tr
    if i<13:return False,False
    s.up/=14
    s.down/=14
    s.flow/=14
else:
    s.up=s.up*(1-1/14)+p*(1/14)
    s.down=s.down*(1-1/14)+m*(1/14)
    s.flow=s.flow*(1-1/14)+tr*(1/14)
a=100*s.up/s.flow if s.flow else 0
b=100*s.down/s.flow if s.flow else 0
dx=100*abs(a-b)/(a+b) if a+b else 0
s.valid=s.valid+dx if i<=26 else s.valid*(1-1/14)+dx*(1/14)
if i==26:s.valid/=14
"""
)
RULES = {
    "STARCBreakout": (
        "双边真幅通道",
        "20日简单均线加减两倍15日简单真幅，越上轨买，跌破下轨退出。",
        TR
        + """s.flow+=c
s.valid+=tr
if i>=15:s.valid-=s.vols[-16]
if i<20:return False,False
s.flow-=C[-21]
mid=s.flow/20
width=2*(s.valid/15)
return c>mid+width,c<mid-width""",
    ),
    "LarryWilliams": (
        "前日振幅与五日高点",
        "收盘高于当日开盘加昨日半幅买，收盘低于含当日的五日最高价减两倍14日简单真幅退出。无盘中止损。",
        TR
        + """s.flow+=tr
if i<14:return False,False
s.flow-=s.vols[-15]
return c>o+0.5*(H[-2]-L[-2]),c<max(H[-5:])-2*(s.flow/14)""",
    ),
    "HeikinAshiRegime": (
        "平均蜡烛阴转阳",
        "前一平均蜡烛严格阴线且本日严格阳线才入场，阴线离场，十字不触发。",
        """x=(o+c)/2 if not i else (s.top+s.bottom)/2
y=(o+h+l+c)/4
prior=s.bottom<s.top
s.top=x
s.bottom=y
return prior and y>x,y<x""",
    ),
    "Ichimoku": (
        "当日云层与转换线上穿",
        "用未平移的当日云层，转换线上穿基准线且在云上才买，收盘低于云底或交叉转弱退出。",
        """if i<77:return False,False
a=(max(H[-9:])+min(L[-9:]))/2
b=(max(H[-26:])+min(L[-26:]))/2
x=(a+b)/2
y=(max(H[-52:])+min(L[-52:]))/2
prior=s.active
s.active=a>b
return i>=78 and c>max(x,y) and a>b and not prior,c<min(x,y) or (prior and a<=b)""",
    ),
    "DmiAdx": (
        "方向强度失效退出",
        "14日方向正值占优且ADX高于25买入，正值不再占优或ADX低于25退出。",
        DMI + """return i>=28 and a>b and s.valid>25,a<=b or s.valid<25""",
    ),
    "MACDAdx": (
        "趋势强度过滤快慢线",
        "12与26日指数均线差上穿9日信号且ADX高于25买入，反向交叉退出，不因强度单独转弱卖出。",
        """if i==11:s.fast=sum(C)/12
if i>11:s.fast=c*(2/13)+s.fast*(1-2/13)
"""
        + DMI
        + """if i<25:return False,False
s.top=sum(C)/26 if i==25 else c*(2/27)+s.top*(1-2/27)
diff=s.fast-s.top
s.slow.append(diff)
if i<33:return False,False
s.bottom=sum(s.slow)/9 if i==33 else diff*0.2+s.bottom*0.8
prior=s.active
s.active=diff>s.bottom
return i>=35 and s.active and not prior and s.valid>25,prior and not s.active""",
    ),
    "OscillatorConfluence": (
        "强弱恢复与随机线状态",
        "RSI上穿30且平滑K高于D买，RSI下穿70或K由严格高于变为严格低于D卖。",
        """if i<13:return False,False
lo=min(L[-14:])
span=max(H[-14:])-lo
s.vols.append((c-lo)/span*100 if span else 50)
s.flow+=s.vols[-1]
if i>=16:s.flow-=s.vols[-4]
if i>=15:
    s.slow.append(s.flow/3)
    s.valid+=s.slow[-1]
    if i>=18:s.valid-=s.slow[-4]
"""
        + RSI
        + """if i<17:return False,False
prior=s.active
s.active=s.slow[-1]>s.valid/3
return i>=20 and old<=30<s.prev and s.active,(old>=70>s.prev) or (prior and s.slow[-1]<s.valid/3)""",
    ),
    "DarvasBox": (
        "双阶段箱体",
        "三次低于候选顶确认上边，按原版累计低点抬升确认底边。收盘突破已完成箱顶买，低于当前或前一箱底退出。",
        """prior=s.top if s.active else float('nan')
low=s.bottom if s.up>=3 else float('nan')
if not i or (s.active and h>s.top) or (s.up<3 and h>=s.top):
    s.active=False
    s.top=h
    s.bottom=l
    s.up=s.down=0
elif not s.active:
    if s.up<3:
        s.up+=1
        s.bottom=min(l,s.bottom)
    elif l>L[-2]:
        s.down+=1
        s.active=s.down>=3
    elif l<s.bottom:
        s.down=0
        s.bottom=l
return i>=8 and (c>prior or (s.active and c>s.top)),c<low or (s.up>=3 and c<s.bottom)""",
    ),
    "RSIBollinger": (
        "下轨与双重离场",
        "14日RSI低于30且收盘不高于20日两倍标准差下轨买，高于中线或RSI高于50退出。",
        RSI
        + """if i==14:s.flow=sum(C[:-1])
s.flow+=c
if i<20:return False,False
s.flow-=C[-21]
mid=s.flow/20
width=2*(sum((x-mid)**2 for x in C[-20:])/20)**0.5
return s.prev<30 and c<=mid-width,c>mid or s.prev>50""",
    ),
}


def records(root):
    files = sources(root)
    lines = files["strategy.rs"].splitlines()
    for name, (title, note, step) in RULES.items():
        cls = name + "Strategy"
        start = lines.index("pub struct " + cls + " {") + 1
        impl = lines.index("impl Strategy for " + cls + " {")
        end = lines.index("}", impl) + 1
        key = FRAME + "_" + name
        row = entry(
            REPO,
            REV,
            PATH,
            key,
            FRAME + " · " + title,
            "MIT",
            RISK + f"源文件第{start}–{end}行。" + note + DISCLOSURES.get(name, ""),
            FRAME,
        )
        logic = signal(name, step)
        notice = indent(files["LICENSE"].strip(), "# ")
        row.update(
            author=AUTHOR,
            sourceClass=cls,
            sourceLines=[start, end],
            sourceSha256=HASHES[PATH],
            sourceFiles=HASHES,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}#L{start}-L{end}
# Modified for StockLab: incremental daily Python port of {cls}::standard()
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
    def next(self):
        buy,sell=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],self.data.close[0],self.data.volume[0])
        if not self.position and buy:self.buy(size=1)
        elif self.position and sell:self.sell(size=1)
""",
        )
        yield row


def importer():
    return SimpleNamespace(
        REPO=REPO, COMMIT=REV, collect=lambda root: {"entries": list(records(root))}
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    rows = list(records(args.root))
    args.output.write_text(json.dumps({"entries": rows}, ensure_ascii=False))
    inv = [
        {
            "id": r["id"],
            "name": r["sourceClass"],
            "owner": "trustdan",
            "revision": REV,
            "path": PATH,
            "sha256": HASHES[PATH],
            "reason": "reviewed",
        }
        for r in rows
    ]
    args.inventory.write_text(
        json.dumps({"records": inv, "counts": {"reviewed": len(inv)}}, indent=2)
    )
