"""Hand-reviewed daily rules. Git blobs provide provenance only, never executable input."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_community_catalog import entry, sha

AI = "ai_quant_trade"
PTS = "py-trade-signal"
SOURCES = {
    AI: (
        "charliedream1",
        "a74136f52631936665865433f4e5e785c4ddb3ed",
        "Apache-2.0",
        "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    ),
    PTS: (
        "bbeale",
        "d43fc119a223b3bba301c66c640bf689996b2754",
        "MIT",
        "393823e918d25427c33d52d2b25d35133388e88760fba15622929e303480c52c",
    ),
}
# Weighted totals keep the full-history adjust=True normalization without storing the tape.
EWM = """
def ew(key,x,k):
    a,b=self.memo.get(key,(0,0))
    a,b=a*(1-k),b*(1-k)
    if x is not None:
        a+=x
        b+=1
    self.memo[key]=(a,b)
    return a/b if b else None
"""
DMI = """
prev=d.close[-1] if n>1 else c
up=h-d.high[-1] if n>1 else 0
down=d.low[-1]-l if n>1 else 0
pos=up if up>max(0,down) else 0
neg=down if down>max(0,up) else 0
tr=max(h,prev)-min(l,prev)
"""
# First five rules return explicit buy/sell orders, not target scores.
ORDERS = {
    "momentum_volume_breakout": (
        "VolumeHigh",
        "放量收盘突破",
        "收盘突破此前 20 根最高收盘且成交量至少为前期均量 1.2 倍买入，跌破含当日的 5 日均线清仓。",
        """
if n<=20:
    return
enter=c>max(d.close.get(ago=-1,size=20)) and v>=sum(d.volume.get(ago=-1,size=20))/20*1.2
leave=c<sum(d.close.get(size=5))/5
""",
    ),
    "bollinger_breakout": (
        "UpperBand",
        "上轨突破中轨退出",
        "20 根含当日的总体标准差，收盘高于均值加两倍标准差买入，低于均值退出。",
        """
if n<20:
    return
xs=d.close.get(size=20)
mean=sum(xs)/20
enter=c>mean+2*(sum((x-mean)**2 for x in xs)/20)**.5
leave=c<mean
""",
    ),
    "macd_trend": (
        "SimpleDif",
        "简单均线差与信号线交叉",
        "12 和 26 根简单均线差与其 9 根均值比较。第 35 根记录初始关系，严格上穿买入，转为小于等于时退出。",
        """
if n<35:
    return
def average(width,ago):
    return sum(d.close.get(size=width,ago=-ago))/width
values=[average(12,i)-average(26,i) for i in range(9)]
above=values[0]>sum(values)/9
prior=self.memo.get('above',above)
self.memo['above']=above
enter=above and not prior
leave=not above and prior
""",
    ),
    "rsi_mean_reversion": (
        "SimpleStrength",
        "滚动涨跌幅强弱回归",
        "近 14 次价格变化的简单平均涨跌比，零损失取 100。强弱值不高于 30 买入，不低于 70 清仓。",
        """
if n<=14:
    return
xs=d.close.get(size=15)
changes=[xs[i+1]-xs[i] for i in range(14)]
u=sum(max(x,0) for x in changes)/14
loss=sum(max(-x,0) for x in changes)/14
r=100-100/(1+u/loss) if loss else 100
enter=r<=30
leave=r>=70
""",
    ),
    "etf_trend_allocation": (
        "DelayedTrend",
        "延迟趋势定期决策",
        "原 ETF 规则独立应用于单股。每第 20 根以昨日收盘与更早的 60 根均值比较，大于等于买入，否则清仓，保留一日延迟。",
        """
if n%20 or n<=61:
    return
enter=d.close[-1]>=sum(d.close.get(size=60,ago=-2))/60
leave=not enter
""",
    ),
}
DIRECTIONS = {
    "ichimoku": (
        "CloudCross",
        "云带双重确认",
        "9 与 26 根通道中值交叉，要求价格在云带外且云带方向一致。云带两线均引用 26 根之前的值。",
        """
if n<78:
    return
def mid(width,offset):
    return (max(d.high.get(size=width,ago=-offset))+min(d.low.get(size=width,ago=-offset)))/2
a=(mid(9,26)+mid(26,26))/2
b=mid(52,26)
gap=mid(9,0)-mid(26,0)
prior=mid(9,1)-mid(26,1)
enter=gap>0 and prior<=0 and c>a>b
leave=gap<0 and prior>=0 and c<a<b
""",
    ),
    "seasonal": (
        "Seasonal",
        "跨年季节方向",
        "按日线月份，11 至次年 3 月多，5 至 9 月空，4 和 10 月无新指令。原默认不启用星期过滤。",
        """
month=d.datetime.date(0).month
enter=month in (11,12,1,2,3)
leave=5<=month<=9
""",
    ),
    "volatility": (
        "VolRank",
        "历史波动率分位",
        "20 根简单收益率样本标准差年化，在最近 120 个波动率中按平均秩排名，低于 20% 多，高于 80% 空。",
        """
if n<=20:
    return
prices=d.close.get(size=21)
changes=[prices[i+1]/prices[i]-1 for i in range(20)]
mean=sum(changes)/20
hv=(sum((x-mean)**2 for x in changes)/19*252)**.5
self.window=(self.window+[hv])[-120:]
if len(self.window)<120:
    return
rank=sum(x<hv for x in self.window)+(1+sum(x==hv for x in self.window))/2
enter=rank<24
leave=rank>96
""",
    ),
    "technical-basic": (
        "TrendVolume",
        "趋势与超跌双路径量能确认",
        "12/26 EMA 加 ADX 趋势或 20 根布林带加 14 根强弱反转，OBV 对 20 根均值确认并排除相反极端。",
        EWM
        + DMI
        + """
for key,k in [('fast',2/13),('slow',2/27)]:
    self.memo[key]=self.memo.get(key,c)*(1-k)+c*k
a=ew('pos',pos,1/14)
b=ew('neg',neg,1/14)
width=ew('width',tr,1/14)
dx=100*abs(a-b)/(a+b) if n>=14 and width and a+b else None
adx=ew('adx',dx,1/14)
self.memo['valid']=self.memo.get('valid',0)+int(dx is not None)
strong=self.memo['valid']>=14 and adx>25
u=ew('u',max(c-prev,0) if n>1 else None,1/14)
loss=ew('loss',max(prev-c,0) if n>1 else None,1/14)
self.memo['obv']=self.memo.get('obv',0)+(v if c>prev else -v if c<prev else 0)
obv=self.memo['obv']
self.window=(self.window+[obv])[-20:]
if n<20:
    return
prices=d.close.get(size=20)
mean=sum(prices)/20
band=2*(sum((x-mean)**2 for x in prices)/19)**.5
r=100*u/(u+loss) if u+loss else 50
cheap=c<mean-band and r<30
rich=c>mean+band and r>70
enter=((strong and self.memo['fast']>self.memo['slow']) or cheap) and obv>sum(self.window)/20 and not rich
leave=((strong and self.memo['fast']<self.memo['slow']) or rich) and obv<sum(self.window)/20 and not cheap
""",
    ),
    "candlestick": (
        "CandleVote",
        "十三种蜡烛形态投票",
        "锤形、射击之星、吞没、孕线、刺透、乌云、晨昏星及三连线按原始符号合计。十字和纺锤中性，倒锤与射击之星可抵消。",
        """
o=d.open[0]
body=abs(c-o)
bottom=min(o,c)
top=max(o,c)
lower=bottom-l
upper=h-top
score=int(body>0 and lower>=2*body and upper<body and h>l)
inverted=body>0 and upper>=2*body and lower<body
score+=int(inverted)
if n>=2:
    a,b=d.open[-1],d.close[-1]
    score+=int(a>b and c>o and c>=a and o<=b)-int(a<b and c<o and c<=a and o>=b)
    if abs(a-b)>body and top<=max(a,b) and bottom>=min(a,b):
        score+=1 if a>b else -1
    score+=int(a>b and c>o and o<d.low[-1] and c>(a+b)/2)
    score-=int(a<b and c<o and o>d.high[-1] and c<(a+b)/2)
if n>=3:
    x,y=d.open[-2],d.close[-2]
    score-=int(inverted and b>y)
    span=d.high[-1]-d.low[-1]
    if span and abs(a-b)/span<.3:
        score+=int(y<x and d.high[-1]<d.low[-2] and c>o and c>(x+y)/2)
        score-=int(y>x and d.low[-1]>d.high[-2] and c<o and c<(x+y)/2)
    score+=int(x<y and a<b and o<c and y<b<c and x<=a<=y and a<=o<=b)
    score-=int(x>y and a>b and o>c and y>b>c and x>=a>=y and a>=o>=b)
enter=score>0
leave=score<0
""",
    ),
}
RECOVERY = """
self.window=(self.window+[value])[-10:]
if len(self.window)<10:
    return
prior=self.window[-2]
if None in (value,prior,self.window[-3],self.window[0]):
    return
enter=value>10 and prior<=10 and self.window[-3]>self.window[0]
leave=value<90 and prior>=90 and self.window[-3]<self.window[0]
"""
SIGNALS = {
    "macd": (
        "DivergingMacd",
        "零轴外的反向动量",
        "调整权重的 12/26 期 MACD 为负且低于信号线，但两期前的六期差为正时买入，镜像退出。",
        EWM
        + """
macd=ew('fast',c,2/13)-ew('slow',c,2/27)
signal=ew('signal',macd,2/10)
self.window=(self.window+[macd])[-9:]
if n<9:
    return
enter=macd<0 and macd<signal and self.window[-3]>self.window[0]
leave=macd>0 and macd>signal and self.window[-3]<self.window[0]
""",
    ),
    "obv": (
        "ObvDivergence",
        "量价背离",
        "收盘五期上涨而 OBV 五期下降时买入，反向退出。平收按 Finta 的向量赋值使用前一根的原始带符号量。",
        """
if n<2:
    return
raw=v if c>=d.close[-1] else -v
flow=self.memo.get('raw') if c==d.close[-1] else raw
self.memo['raw']=raw
total=self.memo.get('total',0)+(flow or 0)
self.memo['total']=total
self.window=(self.window+[total if flow is not None else None])[-6:]
if len(self.window)<6 or flow is None or self.window[0] is None:
    return
enter=c>d.close[-5] and total<self.window[0]
leave=c<d.close[-5] and total>self.window[0]
""",
    ),
    "rsi": (
        "StrengthRecovery",
        "极端强弱回穿与前置趋势",
        "14 期指数加权 RSI 上穿 10 且两期前的七期差为正买入，下穿 90 且前置差为负退出。",
        EWM
        + """
if n<2:
    return
diff=c-d.close[-1]
a=ew('gain',max(diff,0),1/14)
b=ew('loss',max(-diff,0),1/14)
value=100-100/(1+a/b) if b else 100 if a else None
"""
        + RECOVERY,
    ),
    "mfi": (
        "FlowRecovery",
        "资金流回穿与前置趋势",
        "以 14 根典型价和成交量计算 MFI，上穿 10 且两期前的七期差为正买入，下穿 90 且前置差为负退出。",
        """
price=(h+l+c)/3
old=self.memo.get('price',price)
self.memo['price']=price
xs=self.memo.get('xs',[])+[price*v if price>old else -price*v if price<old else 0]
xs=xs[-14:]
self.memo['xs']=xs
if n<14:
    return
a=sum(max(x,0) for x in xs)
b=sum(max(-x,0) for x in xs)
value=100-100/(1+a/b) if b else 100 if a else None
"""
        + RECOVERY,
    ),
    "vzo": (
        "VolumeZone",
        "成交量区间与方向强度",
        "VZO 和价格的前置七期趋势同时确认，结合 60 期 EMA 和 ADX 或 DI。按源码买入用 ADX 大于 20，卖出用小于 20。",
        EWM
        + DMI
        + """
ema=ew('ema',c,2/61)
vol=ew('vol',v,2/15)
flow=ew('flow',v if c>prev else -v if c<prev else 0,2/15)
zone=100*flow/vol if vol else None
self.window=(self.window+[zone])[-10:]
ranges=(self.memo.get('ranges',[])+[tr])[-14:]
self.memo['ranges']=ranges
if n<14:
    return
atr=sum(ranges)/14
a=ew('a',pos/atr if atr else None,1/14)
b=ew('b',neg/atr if atr else None,1/14)
adx=ew('adx',100*abs(a-b)/(a+b) if a is not None and a+b else None,1/14)
if adx is None or None in (zone,self.window[-3],self.window[0]):
    return
enter=zone> -40 and self.window[-3]>self.window[0] and (adx>20 or a>b) and c>ema and d.close[-2]>d.close[-9]
leave=zone<40 and self.window[-3]<self.window[0] and (adx<20 or b>a) and c<ema and d.close[-2]<d.close[-9]
""",
    ),
}
COMMON = " 单股日线收盘计算，下一开盘按工作台费率执行。未模拟上游账户、滑点及交易所限制。"
CREDIT = "Licensed under Apache License 2.0 (see docs/licenses/Apache-2.0.txt).\nhttps://www.apache.org/licenses/LICENSE-2.0\nModified daily adaptation for Single Stock Lab. Provided AS IS, without warranties."


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect(root, project):
    owner, revision, license_id, license_hash = SOURCES[project]
    repo = f"https://github.com/{owner}/{project}"

    def read(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", revision + ":" + path]
        )

    if sha(root) != revision or digest(read("LICENSE")) != license_hash:
        raise ValueError("Unexpected source or license")
    rules = SIGNALS if project == PTS else {**ORDERS, **DIRECTIONS}
    rows = []
    for key, (name, title, mapping, step) in rules.items():
        files = {"LICENSE": license_hash}
        size = 1
        if key in ORDERS:
            path = f"egs/examples/strategy_examples/{key}_strategy.py"
            engine = "src/engine/backtest/engines.py"
            files[engine] = digest(read(engine))
            note = " 保留原 100 股买单、不重复加仓、数量为零的卖单清仓。"
            size = 100
        elif key in DIRECTIONS:
            path = f"egs_skill/vibe_trading_skills/{key}/example_signal_engine.py"
            note = " 仅移植原方向信号。平台将正负方向映射为目标多空各一股，观望不下单。未模拟融券限制及借券成本。"
        else:
            path = f"py_trade_signal/{key}.py"
            note = " 仅使用单数据 buy/sell 条件。平台以一股做多和清仓，历史不足时不交易。"
        cls = ("AQT_" if project == AI else "PTS_") + name
        row = entry(
            repo,
            revision,
            path,
            cls,
            project + " · " + title,
            license_id,
            mapping + note + COMMON,
            project,
        )
        notice = read("LICENSE").decode().strip() if project == PTS else CREDIT
        orders = (
            """
side=1 if enter else -1 if leave else 0
if side and self.position.size!=side:
    self.order_target_size(target=side)
"""
            if key in DIRECTIONS
            else f"""
if enter and not self.position:
    self.buy(size={size})
elif leave and self.position:
    self.close()
"""
        )
        code = f"""# SPDX-License-Identifier: {license_id}
# Source: {row["sourceUrl"]}
# Author: {owner} and contributors. Modified for daily bars in Single Stock Lab.
{indent(notice, "# ")}
import backtrader as bt

class {cls}(bt.Strategy):
    def __init__(self):
        self.memo={{}}
        self.window=[]

    def next(self):
        n=len(self)
        d=self.data
        c,h,l,v=d.close[0],d.high[0],d.low[0],d.volume[0]
{indent((step + orders).strip(), "        ")}
"""
        row.update(
            author=owner,
            sourceFiles=files,
            code=code,
            sourceSha256=digest(read(path)),
            fingerprint=digest((step + orders).encode()),
        )
        rows.append(row)
    return {"entries": rows}


def importer(project):
    owner, commit, _, _ = SOURCES[project]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{project}",
        COMMIT=commit,
        collect=lambda root: collect(root, project),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ai", type=Path)
    parser.add_argument("pts", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    rows = collect(a.ai, AI)["entries"] + collect(a.pts, PTS)["entries"]
    a.output.write_text(json.dumps({"entries": rows}, ensure_ascii=False), encoding="utf8")
