"""Inventory pinned Pine sources and emit reviewed, pending daily signal ports."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from textwrap import indent

from import_community_catalog import entry, sha
from pine_subset import render

REPO = "https://github.com/theonetrade/pynecore-strategies"
COMMIT = "13f6388d7d95144bb828f8881bede77cf2008ea7"
MPL = re.compile(r"Mozilla Public License|MPL.?2.0", re.IGNORECASE)
EXTERNAL = re.compile(r"\bsecurity\s*\(|\brequest\.|lookahead|\bimport\s")
ORDER = re.compile(r"strategy\.(entry|order)\(")
NOTE = (
    "按 Pine 默认信号移植至单股日线，收盘判断、下一开盘目标仓位 ±90%（只做多时退出至零）。"
    "采用工作台费用与成交规则，不模拟 TradingView 盘中、绘图或资金设置。"
)
# Each pair contains initialization and per-close logic. No input script is executed.
PORTS = {
    "3wdQu7P3": (
        "AlphaTrend money-flow reversal",
        """
self.trends = []
self.ranges = []
self.flows = []
self.prev_price = None
""",
        """
d = self.data
price = (d.high[0]+d.low[0]+d.close[0])/3
if self.prev_price is not None:
    tr = max(d.high[0], d.close[-1])-min(d.low[0], d.close[-1])
    self.ranges = (self.ranges+[tr])[-14:]
    change = (price>self.prev_price)-(price<self.prev_price)
    self.flows = (self.flows+[price*d.volume[0]*change])[-14:]
self.prev_price = price
if len(self.ranges)<14:
    return
atr = sum(self.ranges)/14
last = self.trends[-1] if self.trends else 0
positive = sum(x for x in self.flows if x>0)
negative = -sum(x for x in self.flows if x<0)
if positive and positive >= negative:
    current = max(last, d.low[0]-atr)
else:
    current = min(last, d.high[0]+atr)
self.trends = (self.trends+[current])[-4:]
if len(self.trends)==4:
    a,b,c,d = self.trends
    if d>b and c<=a:
        self.target(1)
    elif d<b and c>=a:
        self.target(-1)
""",
    ),
    "AHxkEMXm": (
        "Seven-bar dip with fixed ATR bracket",
        """
self.ranges = []
self.bracket = False
""",
        """
d = self.data
if len(self) < 2:
    return
if self.position and not self.bracket:
    distance = 2*sum(self.ranges)/10
    stop = self.close(price=self.position.price-distance, exectype=bt.Order.Stop)
    self.close(price=self.position.price+distance, exectype=bt.Order.Limit, oco=stop)
    self.bracket = True
tr = max(d.high[0],d.close[-1])-min(d.low[0],d.close[-1])
self.ranges = (self.ranges+[tr])[-10:]
if not self.position and len(self.ranges)==10 and d.close[0]<min(d.low.get(ago=-1,size=7)):
    self.bracket = False
    self.target(1)
""",
    ),
    "FgwP9BhA": (
        "State-aware moving average switch",
        """
c = self.data.close
rma = bt.ind.SmoothedMovingAverage
self.pairs = {
    (False,False): (bt.ind.EMA(c,period=15),bt.ind.HullMovingAverage(c,period=24)),
    (False,True): (bt.ind.SMA(c,period=19),rma(c,period=45)),
    (True,False): (rma(c,period=16),bt.ind.HullMovingAverage(c,period=59)),
    (True,True): (rma(c,period=12),rma(c,period=36))}
self.base = None
self.previous = None
""",
        """
price = self.data.close[0]
before = price if self.base is None else self.base
self.base = before+2*(price-before)/21
fast, slow = self.pairs[(self.base>before, price>self.base)]
diff = fast[0]-slow[0]
if self.previous is not None:
    if diff>0 and self.previous<=0:
        self.target(1)
    elif diff<0 and self.previous>=0:
        self.target(0)
self.previous = diff
""",
    ),
    "6GeSAYfE": (
        "Cross-event support and resistance",
        """
self.mean = bt.ind.SMA(self.data.close, period=10)
self.levels = []
self.previous = None
""",
        """
c = self.data.close
if len(self) <= 10:
    return
if (c[0] > self.mean[0] and c[-1] <= self.mean[-1]) or (
    c[0] < self.mean[0] and c[-1] >= self.mean[-1]):
    self.levels.append((max(self.data.high.get(size=10)), min(self.data.low.get(size=10))))
    self.levels = self.levels[-2:]
if len(self.levels) < 2:
    return
r, s = self.levels[0]
if self.previous:
    if c[0] > r and c[-1] <= self.previous[0]:
        self.target(1)
    elif c[0] < s and c[-1] >= self.previous[1]:
        self.target(-1)
self.previous = (r, s)
""",
    ),
    "4S9Yz3DB": (
        "Uhl adaptive variance",
        """
self.cma = self.cts = None
""",
        """
price = self.data.close[0]
if self.cma is None:
    self.cma = self.cts = price
if len(self) < 100:
    return
prices = self.data.close.get(size=100)
mean = sum(prices) / 100
variance = sum((x - mean)**2 for x in prices) / 100
before = self.cts - self.cma
a, b = (mean - self.cma)**2, (price - self.cts)**2
if variance < a:
    self.cma += (1 - variance / a) * (mean - self.cma)
if variance < b:
    self.cts += (1 - variance / b) * (price - self.cts)
if self.cts > self.cma and before <= 0:
    self.target(1)
elif self.cts < self.cma and before >= 0:
    self.target(-1)
""",
    ),
    "NsD6sRKu": (
        "Rolling ATR stop crossover",
        """
self.atr = None
self.ranges = []
self.stops = []
self.previous = None
""",
        """
h, l, c = self.data.high[0], self.data.low[0], self.data.close
tr = h-l if len(self)==1 else max(h,c[-1])-min(l,c[-1])
if self.atr is None:
    self.ranges.append(tr)
    if len(self.ranges) < 5:
        return
    self.atr = sum(self.ranges) / 5
else:
    self.atr = (4*self.atr + tr)/5
self.stops = (self.stops + [h-2.5*self.atr])[-10:]
stop = c[0] if len(self)<16 else max(self.stops)
if self.previous is not None:
    if c[0] > stop and c[-1] <= self.previous:
        self.target(1)
    elif c[0] < stop and c[-1] >= self.previous:
        self.target(-1)
self.previous = stop
""",
    ),
    "ZINSYeR8": (
        "RSI versus smoothed RSI",
        """
self.rsi = bt.ind.RSI_Safe(self.data.close, period=50)
self.mean = bt.ind.SMA(self.rsi, period=25)
""",
        """
if len(self) <= 75:
    return
if self.rsi[0] > self.mean[0] and self.rsi[-1] <= self.mean[-1]:
    self.target(1)
elif self.rsi[0] < self.mean[0] and self.rsi[-1] >= self.mean[-1]:
    self.target(0)
""",
    ),
    "AbRhwDeX": (
        "Triple DEMA on OHLC4, low and close",
        """
self.emas = {}
""",
        """
d = self.data
typical = (d.open[0]+d.high[0]+d.low[0]+d.close[0])/4
values = []
for n, x in ((8, typical), (20, d.low[0]), (63, d.close[0])):
    a, b = self.emas.get(n, (x, x))
    a += 2*(x-a)/(n+1)
    b += 2*(a-b)/(n+1)
    self.emas[n] = (a,b)
    values.append(2*a-b)
fast, mid, slow = values
if fast > max(mid,slow):
    self.target(1)
elif fast < min(mid,slow):
    self.target(-1)
""",
    ),
    "7GmXKfig": (
        "MACD, RSI and relative volume vote",
        """
self.rsi = bt.ind.RSI_Safe(self.data.close, period=14)
self.volume = bt.ind.SMA(self.data.volume, period=14)
self.fast = self.slow = self.signal = None
self.previous = None
""",
        """
c = self.data.close[0]
if self.fast is None:
    self.fast = self.slow = c
    self.signal = 0
self.fast += 2*(c-self.fast)/13
self.slow += 2*(c-self.slow)/27
macd = self.fast-self.slow
self.signal += (macd-self.signal)/5
delta = macd-self.signal
if len(self) < 15 or not self.volume[0]:
    self.previous = None
    return
vol = self.data.volume[0]/self.volume[0]
if self.previous:
    m, v = self.previous
    if sum((self.rsi[-1] <= 30 < self.rsi[0], m <= 0 < delta, v <= 2 < vol)) >= 2:
        self.target(1)
    elif sum((self.rsi[-1] >= 70 > self.rsi[0], m >= 0 > delta, v >= 5 > vol)) >= 2:
        self.target(0)
self.previous = (delta,vol)
""",
    ),
}


# Reviewed Pine scripts. Each tuple declares the source title, sizing,
# source-to-adapter rule mapping, initialization, and one closed bar.
ROUND2 = {
    "B7MQqWes": (
        "EWO RSI exhaustion filter",
        None,
        "记忆RSI低于30的超卖状态。上穿40且满足资金流、量能、EWO上升与突破或超卖条件做多。下穿60且资金流转弱、EWO下降并放量时做空。信号严格交替。",
        """
self.oversold = False
self.rsi = bt.ind.RSI_Safe(self.data.close,period=14)
self.last_signal = 0
self.previous = None
""",
        """
if len(self)<15:
    return
d = self.data
rsi = self.rsi[0]
if rsi<30:
    self.oversold = True
if len(self)<34:
    return
mid = [(d.high[-i]+d.low[-i])/2 for i in range(34)]
ewo = sum(mid[:5])/5-sum(mid)/34
before,self.previous = self.previous,ewo
if before is None or d.volume[0]<=0.8*sum(d.volume.get(size=20))/20:
    return
typical = [(d.high[-i]+d.low[-i]+d.close[-i])/3 for i in range(15)]
pos = sum(typical[i]*d.volume[-i] for i in range(14) if typical[i]>typical[i+1])
neg = sum(typical[i]*d.volume[-i] for i in range(14) if typical[i]<typical[i+1])
if pos+neg==0:
    return
mfi = 100*pos/(pos+neg)
breakout = d.close[0]>max(d.high.get(ago=-1,size=10))
if self.rsi[-1]<=40<rsi and mfi>30 and ewo>before and (breakout or self.oversold):
    self.oversold = False
    if self.last_signal!=1:
        self.target(1)
        self.last_signal = 1
elif self.rsi[-1]>=60>rsi and mfi<70 and ewo<before and self.last_signal!=-1:
    self.target(-1)
    self.last_signal = -1
""",
    ),
    "1SMJivyk": (
        "High and low channel reversal",
        None,
        "收盘越过此前20根最高价或最低价时翻转并维持方向，默认禁用反向交易开关。",
        "self.side = 0",
        """
if len(self)<2:
    return
d = self.data
size = min(20,len(self)-1)
if d.close[0]>max(d.high.get(ago=-1,size=size)):
    self.side = 1
elif d.close[0]<min(d.low.get(ago=-1,size=size)):
    self.side = -1
if self.side:
    self.target(self.side)
""",
    ),
    "Pm1WAtyI": (
        "Coinrule dip below trend",
        0.30,
        "2020年起收盘低于100根均线且14根RSI低于35时做多，RSI高于65时退出。",
        """
self.rsi = bt.ind.RSI_Safe(self.data.close,period=14)
self.mean = bt.ind.SMA(self.data.close,period=100)
""",
        """
if not '2020-01-01'<=self.data.datetime.date(0).isoformat()<='2112-01-01':
    return
if len(self)>=100 and self.rsi[0]<35 and self.data.close[0]<self.mean[0]:
    self.target(1)
elif len(self)>=15 and self.rsi[0]>65:
    self.target(0)
""",
    ),
    "DwdC6FT4": (
        "Pivot-weighted SuperTrend",
        None,
        "两根后确认枢轴，按2比1更新中心，以10根ATR三倍形成跟踪轨。穿越上一根轨道翻转，默认不开启半仓退出。",
        """
self.center = self.lower = self.upper = self.atr = None
self.ranges = []
self.side = 1
""",
        """
d = self.data
h,l,c = d.high,d.low,d.close
tr = h[0]-l[0] if len(self)==1 else max(h[0],c[-1])-min(l[0],c[-1])
if len(self)>=5:
    point = None
    if h[-2]>=max(h[-4],h[-3]) and h[-2]>max(h[-1],h[0]):
        point = h[-2]
    elif l[-2]<=min(l[-4],l[-3]) and l[-2]<min(l[-1],l[0]):
        point = l[-2]
    if point is not None:
        self.center = point if self.center is None else (2*self.center+point)/3
if self.atr is None:
    self.ranges.append(tr)
    if len(self)<10:
        return
    self.atr = sum(self.ranges)/10
else:
    self.atr += (tr-self.atr)/10
if self.center is None:
    return
lo,hi = self.center-3*self.atr,self.center+3*self.atr
if self.lower is not None:
    side = 1 if c[0]>self.upper else -1 if c[0]<self.lower else self.side
    if side!=self.side:
        self.target(side)
        self.side = side
    if c[-1]>self.lower:
        lo = max(lo,self.lower)
    if c[-1]<self.upper:
        hi = min(hi,self.upper)
self.lower,self.upper = lo,hi
""",
    ),
    "VO6DY8s1": (
        "MACD ReLoaded adaptive VAR",
        None,
        "三条自适应均线分别用各自输入的9根动量绝对比缩放，12与26根的差减去9根触发线，过零翻转。",
        """
self.previous = {}
self.changes = {}
self.values = {}
self.hist = None
""",
        """
def adaptive(period,price):
    change = price-self.previous.get(period,price)
    self.previous[period] = price
    window = (self.changes.get(period,[])+[change])[-9:]
    self.changes[period] = window
    total = sum(abs(x) for x in window)
    factor = abs(sum(window))/total if total and len(window)==9 else 0
    alpha = 2*factor/(period+1)
    self.values[period] = alpha*price+(1-alpha)*self.values.get(period,0)
    return self.values[period]
price = self.data.close[0]
spread = adaptive(12,price)-adaptive(26,price)
hist = spread-adaptive(9,spread)
if self.hist is not None:
    if hist>0 and self.hist<=0:
        self.target(1)
    elif hist<0 and self.hist>=0:
        self.target(-1)
self.hist = hist
""",
    ),
    "6TnqZSoe": (
        "Turtle System",
        None,
        "突破前55根高低点反向开仓，持仓中由前20根的反侧极值平仓。",
        "pass",
        """
d = self.data
if len(self) < 2:
    return
def prior(line, n):
    return line.get(ago=-1, size=min(n,len(self)-1))
if d.close[0] > max(prior(d.high,55)):
    self.target(1)
elif d.close[0] < min(prior(d.low,55)):
    self.target(-1)
elif self.position.size > 0 and d.low[0] < min(prior(d.low,20)):
    self.target(0)
elif self.position.size < 0 and d.high[0] > max(prior(d.high,20)):
    self.target(0)
""",
    ),
    "Mwu4JMaQ": (
        "Fractal breakout",
        None,
        "收盘确认两根之前的高低分形，允许左侧平台，突破倒数第二个已确认分形时反向。",
        """
self.events = {1: [], -1: []}
self.previous = {}
""",
        """
if len(self) < 5:
    return
for sign,line in ((1,self.data.high),(-1,self.data.low)):
    pivot = sign*line[-2]
    right = max(sign*line[0],sign*line[-1]) < pivot
    if right and any(sign*line[-j] < pivot and sign*line[-j-1] < pivot
                     and all(sign*line[-k] <= pivot for k in range(3,j))
                     for j in range(3,min(8,len(self)-1))):
        self.events[sign] = (self.events[sign]+[pivot])[-2:]
    if len(self.events[sign]) == 2:
        level = self.events[sign][0]
        if (sign in self.previous and sign*self.data.close[-1] <= self.previous[sign]
                and sign*self.data.close[0] > level):
            self.target(sign)
        self.previous[sign] = level
""",
    ),
    "YotdMm0M": (
        "Keltner stochastic MACD",
        None,
        "低价均线与通道内收盘价过滤，结合10根随机指标及低价MACD柱的方向，多空反转。",
        """
self.ema = {}
self.ranges = []
self.atr = None
""",
        """
d = self.data
low,high,c = d.low[0],d.high[0],d.close[0]
def ema(n,x):
    prev = self.ema.get(n,x)
    self.ema[n] = prev+2*(x-prev)/(n+1)
    return self.ema[n]
trend = ema(200,low)
macd = ema(4,low)-ema(34,low)
hist = macd-ema(5,macd)
tr = high-low if len(self)==1 else max(high,d.close[-1])-min(low,d.close[-1])
if self.atr is None:
    self.ranges.append(tr)
    if len(self.ranges)==14:
        self.atr = sum(self.ranges)/14
else:
    self.atr += (tr-self.atr)/14
if len(self)<25:
    return
ma = sum(d.low.get(size=25))/25
mid = sum(d.low.get(size=10))/10
lo,hi = min(d.low.get(size=10)),max(d.high.get(size=10))
if hi==lo or abs(c-mid)>=2*self.atr:
    return
k = 100*(c-lo)/(hi-lo)
if c>ma and hist<0 and k<50 and c>trend:
    self.target(1)
elif c<ma and hist>0 and k>50 and c<trend:
    self.target(-1)
""",
    ),
    "cj3MJWNz": (
        "Dual ATR trailing crossover",
        None,
        "两条递归跟踪线按5根ATR的0.5倍与10根ATR的3倍更新，交叉时反向。",
        """
self.ranges = []
self.atr = {}
self.trails = {}
self.diff = None
""",
        """
d = self.data
h,l,c = d.high[0],d.low[0],d.close[0]
tr = h-l if len(self)==1 else max(h,d.close[-1])-min(l,d.close[-1])
self.ranges = (self.ranges+[tr])[-10:]
for n,m in ((5,.5),(10,3)):
    if len(self)<n:
        continue
    if n not in self.atr:
        self.atr[n] = sum(self.ranges)/n
    else:
        self.atr[n] += (tr-self.atr[n])/n
    distance = self.atr[n]*m
    old = self.trails.get(n,0)
    if c>old and d.close[-1]>old:
        self.trails[n] = max(old,c-distance)
    elif c<old and d.close[-1]<old:
        self.trails[n] = min(old,c+distance)
    else:
        self.trails[n] = c-distance if c>old else c+distance
if len(self)>=10:
    diff = self.trails[5]-self.trails[10]
    if self.diff is not None:
        if diff>0 and self.diff<=0:
            self.target(1)
        elif diff<0 and self.diff>=0:
            self.target(-1)
    self.diff = diff
""",
    ),
    "TKg40Ska": (
        "EMA slope trend follower",
        0.30,
        "130根EMA变化率的9与21根平滑线决定方向，200根EMA过滤入场，反向交叉退出。",
        """
self.base = self.trend = self.fast = self.slow = None
""",
        """
c = self.data.close[0]
if self.base is None:
    self.base = self.trend = c
    return
old = self.base
self.base += 2*(c-old)/131
self.trend += 2*(c-self.trend)/201
slope = (self.base-old)/self.base
if self.fast is None:
    self.fast = self.slow = slope
    return
before = self.fast-self.slow
self.fast += 2*(slope-self.fast)/10
self.slow += 2*(slope-self.slow)/22
if self.fast>self.slow and c>self.trend:
    self.target(1)
elif self.fast<self.slow and c<self.trend:
    self.target(-1)
elif ((self.position.size>0 and self.fast<self.slow and before>=0) or
      (self.position.size<0 and self.fast>self.slow and before<=0)):
    self.target(0)
""",
    ),
    "rm6K3yV6": (
        "Kaufman adaptive extremes",
        0.80,
        "按10根效率比、5与50根平滑常数递推KAMA。突破此前10个有效值的上限做多，下限平仓。",
        """
self.kama = None
self.recent = []
""",
        """
c = self.data.close
previous = self.kama
if previous is None:
    self.kama = c[0]
elif len(self)<11:
    self.kama = None
else:
    path = sum(abs(c[-i]-c[-i-1]) for i in range(10))
    if path:
        er = abs(c[0]-c[-10])/path
        sc = (er*(2/6-2/51)+2/51)**2
        self.kama = previous+sc*(c[0]-previous)
    else:
        self.kama = None
if self.kama is not None:
    if len(self.recent)==10:
        if self.kama>max(self.recent):
            self.target(1)
        elif self.kama<min(self.recent):
            self.target(0)
    self.recent = (self.recent+[self.kama])[-10:]
""",
    ),
    "jc2hs2qK": (
        "Price and volume breakout",
        0.70,
        "收盘价与成交量同时突破此前60根最高值且高于200根均线做多。最近五个收盘价均低于当前均线才退出。",
        "pass",
        """
if len(self)<200:
    return
d = self.data
mean = sum(d.close.get(size=200))/200
if (d.close[0]>max(d.high.get(ago=-1,size=60)) and
        d.volume[0]>max(d.volume.get(ago=-1,size=60)) and d.close[0]>mean):
    self.target(1)
elif max(d.close.get(size=5))<mean:
    self.target(0)
""",
    ),
    "P5Gu6F8k": (
        "SuperTrend reversal",
        None,
        "按中间价与3倍10根ATR递推上下轨，收盘穿越上一根有效轨道并翻转趋势后反向。保留原日期窗口。",
        """
self.ranges = []
self.atr = self.lower = self.upper = None
self.direction = 1
""",
        """
d = self.data
h,l,c = d.high[0],d.low[0],d.close[0]
tr = h-l if len(self)==1 else max(h,d.close[-1])-min(l,d.close[-1])
if self.atr is None:
    self.ranges.append(tr)
    if len(self)<10:
        return
    self.atr = sum(self.ranges)/10
else:
    self.atr += (tr-self.atr)/10
lo,hi = (h+l)/2-3*self.atr,(h+l)/2+3*self.atr
old_lo = lo if self.lower is None else self.lower
old_hi = hi if self.upper is None else self.upper
self.lower = max(lo,old_lo) if d.close[-1]>old_lo else lo
self.upper = min(hi,old_hi) if d.close[-1]<old_hi else hi
before = self.direction
if before==-1 and c>old_hi:
    self.direction = 1
elif before==1 and c<old_lo:
    self.direction = -1
if before!=self.direction and '2018-09-01'<=d.datetime.date(0).isoformat()<='9999-01-01':
    self.target(self.direction)
""",
    ),
    "MNBZqC72": (
        "CMO histogram rotation",
        0.80,
        "9根CMO的9根EMA越过±40且同侧柱缩短时反向，反侧阈值平仓。保留两个独立冷却计数。",
        """
self.signal = self.hist = None
self.buy_count = self.sell_count = 5
""",
        """
if len(self)<10:
    return
c = self.data.close
changes = [c[-i]-c[-i-1] for i in range(9)]
total = sum(abs(x) for x in changes)
if not total:
    self.hist = None
    return
cmo = 100*sum(changes)/total
if self.signal is None:
    self.signal = cmo
else:
    self.signal += (cmo-self.signal)/5
prev,self.hist = self.hist,cmo-self.signal
direction = None
if prev is not None and self.signal>40 and 0<self.hist<prev:
    if self.sell_count>=5:
        direction = -1
        self.sell_count,self.buy_count = 0,5
    else:
        self.sell_count += 1
elif prev is not None and self.signal<-40 and prev<self.hist<=0:
    if self.buy_count>=5:
        direction = 1
        self.buy_count,self.sell_count = 0,5
    else:
        self.buy_count += 1
if self.signal>40 and self.position.size>0:
    self.buy_count = 5
    if direction is None:
        direction = 0
elif self.signal<-40 and self.position.size<0:
    self.sell_count = 5
    if direction is None:
        direction = 0
if self.signal<40:
    self.sell_count = 5
if self.signal>-40:
    self.buy_count = 5
if direction is not None:
    self.target(direction)
""",
    ),
}


SUBSET = {
    "fF9nC8iP": "上穿前20日最高价开多，下穿前20日最低价退出（默认选项1）",
    "UHsvM5JR": "上穿20期布林上轨做多，下穿下轨退出（1.5倍总体标准差）",
    "Ru7qOVtp": "RSI14上穿35开多，下穿75退出，紧急退出默认关闭",
}


def collect(root):
    if sha(root) != COMMIT:
        raise ValueError("Unexpected Pine revision")
    rows = []
    files = sorted((root / "assets/strategy").rglob("*.pine"))
    licensed = candidates = 0
    for path in files:
        rel = path.relative_to(root).as_posix()
        source = subprocess.check_output(
            ["git", "-C", str(root), "show", COMMIT + ":" + rel]
        ).decode()
        if not MPL.search(source):
            continue
        licensed += 1
        if EXTERNAL.search(source) or not ORDER.search(source):
            continue
        candidates += 1
        key = path.stem.split("_")[-1]
        if key in SUBSET:
            title = SUBSET[key]
            row = entry(REPO, COMMIT, rel, "Pine_" + key, title, "MPL-2.0", title + "。", "Pine")
            row["sourceSha256"] = hashlib.sha256(source.encode()).hexdigest()
            rows.append(render(source, row))
            continue
        if key not in PORTS and key not in ROUND2:
            continue
        note = NOTE
        order = "self.order_target_percent(target=0.90 * direction)"
        if key in ROUND2:
            if re.search(
                r"(?i)noncommercial|all rights reserved|CC[ -]BY|GPL[- ]|copyright", source
            ):
                raise ValueError("Mixed or restricted notice: " + rel)
            title, weight, mapping, init, step = ROUND2[key]
            if weight is None:
                order = "self.order_target_size(target=direction)"
                size = "每次目标一股"
            else:
                order = f"self.order_target_percent(target={weight} * direction)"
                size = f"目标仓位{weight:.0%}"
            note = mapping + size + "。日线收盘判断，下一开盘按工作台费率撮合，忽略原绘图及滑点。"
        else:
            title, init, step = PORTS[key]
        name = "Pine_" + key
        row = entry(REPO, COMMIT, rel, name, title, "MPL-2.0", note, "Pine")
        notice = "\n".join(
            "# " + s.strip("/ ")
            for s in source.splitlines()
            if MPL.search(s) or "©" in s or "Quoted by Author" in s
        )
        if "©" not in notice or "Mozilla Public License 2.0" not in notice:
            raise ValueError(rel)
        code = f"""# SPDX-License-Identifier: MPL-2.0
{notice}
# Source: {row["sourceUrl"]}
# Modified for StockLab daily Backtrader execution. See docs/licenses/MPL-2.0.txt.
import backtrader as bt

class {name}(bt.Strategy):
    def __init__(self):
{indent(init.strip(), "        ")}

    def target(self, direction):
        current = (self.position.size > 0) - (self.position.size < 0)
        if direction != current:
            {order}

    def prenext(self):
        self.next()

    def next(self):
{indent(step.strip(), "        ")}
"""
        row.update(code=code, fingerprint=hashlib.sha256((init + step).encode()).hexdigest())
        if key in ROUND2:
            row["sourceSha256"] = hashlib.sha256(source.encode()).hexdigest()
        rows.append(row)
    if len(rows) != len(PORTS) + len(ROUND2) + len(SUBSET):
        raise ValueError("Expected all reviewed ports")
    return {
        "entries": rows,
        "summary": {"files": len(files), "mpl": licensed, "candidates": candidates},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = collect(args.source)
    print(data["summary"])
    args.output.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
