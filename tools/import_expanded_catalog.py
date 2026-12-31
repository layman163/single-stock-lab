#!/usr/bin/env python3
"""Expand the catalog from pinned open-source strategy implementations.

Upstream code is never imported into the generator. Explicit ports preserve the
source decisions; adaptations and omitted execution semantics are recorded per
entry. The only execution is via the existing isolated strategy worker.
"""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from import_backtrader_catalog import ROOT, validate
from import_community_catalog import FT, TECH, LEAN, check_license, entry, ft_port, sha

JESSE = "https://github.com/jesse-ai/example-strategies"
JIND = "https://github.com/jesse-ai/jesse"
PYA = "https://github.com/gbeced/pyalgotrade"
QT = "https://github.com/je-suis-tm/quant-trading"
CBT = "https://github.com/jasgin/backtrader-backtests"
CN = "https://github.com/codfish-zz/cn-trader"
COMMUNITY = "https://github.com/davidzr/freqtrade-strategies"
HK = "https://github.com/fasiondog/hikyuu"

# Different indicator logic, not repeated versions of the same strategy.
OFFICIAL_FT = {
    "mabStra.py": "三组均线比率区间",
    "TrendRiderStrategy.py": "EMA / ADX / ATR 趋势骑手",
    "Heracles.py": "Keltner 宽度与 Donchian 位置",
    "berlinguyinca/AverageStrategy.py": "可调快慢 EMA 交叉",
    "berlinguyinca/BinHV45.py": "布林带距离与蜡烛下影反转",
    "berlinguyinca/MACDStrategy.py": "MACD 状态与 CCI 阈值",
    "berlinguyinca/TechnicalExampleStrategy.py": "Chaikin 资金流零线反转",
}
COMMUNITY_FT = {
    "ActionZone": "价格动作区间 / EMA",
    "AlligatorStrat": "鳄鱼线 / MACD",
    "Chandem": "Chande 动量 / 布林带",
    "Chispei": "SMA 与动量",
    "Ichimoku": "一目均衡云",
    "Ichimoku_SenkouSpanCross": "一目云先行线交叉",
    "JustROCR": "长周期价格变化率 ROCR",
    "KAMACCIRSI": "KAMA / CCI / RSI",
    "MFI": "资金流量 MFI",
    "Momentumv2": "动量 / MACD / ATR",
    "PrawnstarOBV": "OBV 与 OBV 均线",
    "StochRSITEMA": "随机指标 / RSI / TEMA",
    "SuperTrendPure": "纯 SuperTrend 交叉",
    "TemaMaster": "TEMA / CMO / 标准差",
    "WaveTrendStra": "WaveTrend 振荡器",
    "heikin": "Heikin-Ashi 平滑开收盘交叉",
    "quantumfirst": "SAR / MACD / 随机指标",
    "FastSupertrend": "快超趋势多组过滤",
    "keltnerchannel": "Keltner 通道",
    "VWAP": "VWAP 与 RSI 回撤",
    "Cci": "CCI 与重采样均线",
}

# GPL-3.0 native technical indicators, plus Apache-2.0 vendored QTPyLib helpers.
CMF_HELPER = """
# Adapted from technical/indicators/volume_indicators.py (see pinned source).
def cmf(dataframe, period=21):
    mfm = ((dataframe['close']-dataframe['low'])-(dataframe['high']-dataframe['close']))/(dataframe['high']-dataframe['low']).replace(0,np.nan)
    return (mfm*dataframe['volume']).rolling(period).sum()/dataframe['volume'].rolling(period).sum()
"""
ICHIMOKU_HELPER = """
# Adapted from technical/indicators/indicators.py; no future Chikou field.
def ichimoku(dataframe, conversion_line_period=9, base_line_periods=26, laggin_span=52, displacement=26):
    def middle(n):
        return (dataframe['high'].rolling(n).max()+dataframe['low'].rolling(n).min())/2
    t,k=middle(conversion_line_period),middle(base_line_periods)
    a,b=(t+k)/2,middle(laggin_span)
    sa,sb=a.shift(displacement-1),b.shift(displacement-1)
    return dict(tenkan_sen=t,kijun_sen=k,senkou_span_a=sa,senkou_span_b=sb,leading_senkou_span_a=a,leading_senkou_span_b=b,cloud_green=sa>sb,cloud_red=sb>sa)
"""

KELTNER_HELPER = """
def _keltner(bars, window=14, atrs=2):
    typical=(bars['high']+bars['low']+bars['close'])/3
    tr=pd.concat([bars['high']-bars['low'],abs(bars['high']-bars['close'].shift(1)),abs(bars['low']-bars['close'].shift(1))],axis=1).max(axis=1)
    m=typical.rolling(window).mean()
    a=tr.rolling(window).mean()*atrs
    return pd.DataFrame(dict(upper=m+a,mid=m,lower=m-a),index=bars.index)
"""
VWAP_HELPER = """
def _rolling_vwap(bars,window=200,min_periods=None):
    n=window if min_periods is None else min_periods
    v=bars['volume']; typical=(bars['high']+bars['low']+bars['close'])/3
    return ((v*typical).rolling(window,min_periods=n).sum()/v.rolling(window,min_periods=n).sum()).replace([np.inf,-np.inf],float('nan')).ffill()
class pta:
    @staticmethod
    def cti(close,length=20):
        # CTI is Pearson correlation of the price window with its time index.
        return close.rolling(length).apply(lambda v:np.corrcoef(v,np.arange(length))[0,1],raw=True)
"""

PORT_NOTE = ("原始公开策略的单标的日线移植；只读取已到达的 K 线，"
             "收盘产生信号，下一根开盘按平台规则模拟成交。仓位/手续费使用平台口径；"
             "不连接交易所、券商，也不代表原运行环境的收益。")
PORTS = []

def port(repo, path, name, title, code, note="", author="", framework=None):
    PORTS.append((repo,path,name,title,code,note,author,framework))

# Jesse official example-strategies. Preserve distinct entry/exit and note
# nonportable order types, leverage, and cash sizing where applicable.
port(JESSE,"Donchian/__init__.py","Jesse_Donchian","Donchian 突破 + SMA200",'''
class Jesse_Donchian(bt.Strategy):
    params=dict(period=20,trend=200,weight=0.95)
    def __init__(self):
        self.hi=bt.ind.Highest(self.data.high(-1),period=self.p.period)
        self.lo=bt.ind.Lowest(self.data.low(-1),period=self.p.period)
        self.ma=bt.ind.SMA(period=self.p.trend)
    def next(self):
        if not self.position and self.data.close[0]>self.hi[0] and self.data.close[0]>self.ma[0]:
            self.order_target_percent(target=self.p.weight)
        elif self.position and self.data.close[0]<self.lo[0]:
            self.close()
''',"前一根及更早的 Donchian 通道；原作者 Gabriel Weich。", "Gabriel Weich","Jesse")

port(JESSE,"IFR2/__init__.py","Jesse_IFR2","RSI2 + Hilbert 趋势 + 一目云",'''
import talib
import numpy as np
class Jesse_IFR2(bt.Strategy):
    params=dict(rsi=2,threshold=10,conversion=20,base=30,span=120,displacement=60,weight=0.95)
    def __init__(self):
        self.r=bt.ind.RSI(period=self.p.rsi,safediv=True)
        self.window=[]
    def next(self):
        self.window.append(float(self.data.close[0]))
        n=max(self.p.conversion,self.p.base,self.p.span)+self.p.displacement
        if len(self.data)<n or len(self.window)<64:return
        d=self.p.displacement
        def mid(period):
            return (max(self.data.high.get(ago=-d,size=period))+min(self.data.low.get(ago=-d,size=period)))/2
        a=(mid(self.p.conversion)+mid(self.p.base))/2
        b=mid(self.p.span)
        mode=talib.HT_TRENDMODE(np.array(self.window,dtype=float))[-1]
        if not self.position and self.r[0]<self.p.threshold and mode==1 and self.data.close[0]>max(a,b):
            self.order_target_percent(target=self.p.weight)
        elif self.position and self.data.close[0]>max(self.data.high[-1],self.data.high[-2]):
            self.close()
''',"按历史位移的云线计算，使用足够的 120+60 根历史；Hilbert 初始化与 Jesse 可能有差别。","Gabriel Weich","Jesse")

port(JESSE,"KDJstrategy/__init__.py","Jesse_KDJ","KDJ J 线与 ATR 风险止损",'''
class Jesse_KDJ(bt.Strategy):
    params=dict(period=9,smoothk=3,smoothd=3,atr_period=14,risk=0.05,atr_mult=2,weight=0.95)
    def __init__(self):
        self.st=bt.ind.Stochastic(self.data,period=self.p.period,period_dfast=self.p.smoothk,period_dslow=self.p.smoothd,safediv=True)
        self.atr=bt.ind.ATR(period=self.p.atr_period)
        self.j=3*self.st.percK-2*self.st.percD
        self.stop_price=0
    def next(self):
        price=self.data.close[0]
        k,d,j=self.st.percK[0],self.st.percD[0],self.j[0]
        # The upstream Python expression is (K and D), rather than both comparisons.
        threshold=k and d
        if not self.position and j>threshold and self.atr[0]>0:
            dist=self.p.atr_mult*self.atr[0]
            qty=min(int(self.broker.getcash()*self.p.risk/dist),int(self.broker.getcash()*self.p.weight/price))
            if qty>0:
                self.stop_price=price-dist
                self.buy(size=qty)
        elif self.position and (price<=self.stop_price or (price>self.position.price and self.j[-1]>j) or j<threshold):
            self.close()
''',"保留原 Python (K and D) 表达式的真实语义；ATR 止损按收盘触发，风险仓位不超过现金。","matty5690","Jesse")

port(JESSE,"MACD_EMA/__init__.py","Jesse_MACDEMA","MACD + EMA100 双条件趋势",'''
class Jesse_MACDEMA(bt.Strategy):
    params=dict(ema=100,fast=12,slow=26,signal=9,weight=0.95)
    def __init__(self):
        self.m=bt.ind.MACD(period_me1=self.p.fast,period_me2=self.p.slow,period_signal=self.p.signal)
        self.e=bt.ind.EMA(period=self.p.ema)
    def next(self):
        if not self.position and self.data.close[0]>self.e[0] and self.m.macd[0]>self.m.signal[0]:
            self.order_target_percent(target=self.p.weight)
        elif self.position and self.data.close[0]<self.e[0] and self.m.macd[0]<self.m.signal[0]:
            self.close()
''',"保留源码条件状态，而非注释中的单次交叉描述。","Connor McDonald","Jesse")

port(JESSE,"RSI2/__init__.py","Jesse_RSI2","Connors RSI2 多空均值回归",'''
class Jesse_RSI2(bt.Strategy):
    params=dict(fast=5,slow=200,rsi=2,oversold=10,overbought=90,weight=0.90,short=True)
    def __init__(self):
        self.f=bt.ind.SMA(period=self.p.fast)
        self.s=bt.ind.SMA(period=self.p.slow)
        self.r=bt.ind.RSI(period=self.p.rsi,safediv=True)
    def next(self):
        c=self.data.close[0]
        if not self.position:
            if c>self.s[0] and self.r[0]<=self.p.oversold:
                self.order_target_percent(target=self.p.weight)
            elif self.p.short and c<self.s[0] and self.r[0]>=self.p.overbought:
                self.order_target_percent(target=-self.p.weight)
        elif (self.position.size>0 and c>self.f[0]) or (self.position.size<0 and c<self.f[0]):
            self.close()
''',"仅模拟多空，short 参数可关闭空头；原作者 FengkieJ。","FengkieJ","Jesse")

port(JESSE,"SimpleBollinger/__init__.py","Jesse_BollingerCloud","HL2 布林突破 + 一目云",'''
class Jesse_BollingerCloud(bt.Strategy):
    params=dict(period=20,deviation=2,conversion=9,base=26,span=52,displacement=26,weight=0.95)
    def __init__(self):
        self.bb=bt.ind.BollingerBands((self.data.high+self.data.low)/2,period=self.p.period,devfactor=self.p.deviation)
    def next(self):
        d=self.p.displacement
        if len(self.data)<max(self.p.conversion,self.p.base,self.p.span)+d:return
        def mid(period):
            return (max(self.data.high.get(ago=-d,size=period))+min(self.data.low.get(ago=-d,size=period)))/2
        a=(mid(self.p.conversion)+mid(self.p.base))/2
        b=mid(self.p.span)
        c=self.data.close[0]
        if not self.position and c>self.bb.top[0] and c>max(a,b):
            self.order_target_percent(target=self.p.weight)
        elif self.position and c<self.bb.mid[0]:
            self.close()
''',"云线仅使用过去计算结果，不使用 Chikou 未来位移。","Gabriel Weich","Jesse")

port(JESSE,"SMACrossover/__init__.py","Jesse_SMACrossover","SMA50 / SMA200 多空状态",'''
class Jesse_SMACrossover(bt.Strategy):
    params=dict(fast=50,slow=200,weight=0.90,short=True)
    def __init__(self):
        self.f=bt.ind.SMA(period=self.p.fast)
        self.s=bt.ind.SMA(period=self.p.slow)
    def next(self):
        if not self.position:
            if self.f[0]>self.s[0]:self.order_target_percent(target=self.p.weight)
            elif self.p.short and self.f[0]<self.s[0]:self.order_target_percent(target=-self.p.weight)
        elif (self.position.size>0 and self.f[0]<self.s[0]) or (self.position.size<0 and self.f[0]>self.s[0]):
            self.close()
''',"按原策略平仓后再等待下一根信号；可禁用空头。","FengkieJ","Jesse")

port(JESSE,"TradingView_RSI/__init__.py","Jesse_RSITrend","RSI 35 入场 / 75 与 10 退出",'''
class Jesse_RSITrend(bt.Strategy):
    params=dict(period=5,entry=35,exit=75,emergency=10,stop_loss=0.05,take_profit=0.10,weight=0.95)
    def __init__(self):
        self.r=bt.ind.RSI(period=self.p.period,safediv=True)
    def next(self):
        c=self.data.close[0]
        if not self.position and self.r[-1]<=self.p.entry<self.r[0]:
            self.order_target_percent(target=self.p.weight)
        elif self.position and ((self.r[-1]>=self.p.exit>self.r[0]) or (self.r[-1]>=self.p.emergency>self.r[0]) or c<=self.position.price*(1-self.p.stop_loss) or c>=self.position.price*(1+self.p.take_profit)):
            self.close()
''',"保留 Jesse 示例里的 RSI 实际默认周期 5；去除 3 倍杠杆，止盈止损用收盘判断。","jesse-ai contributors","Jesse")

port(JESSE,"MAGen/__init__.py","Jesse_MAGen","线性回归均线 + ADX + ATR 风险",'''
import talib
import numpy as np
class Jesse_MAGen(bt.Strategy):
    params=dict(fast=5,slow=20,adx_period=8,adx_entry=13,adx_exit=15,atr_period=32,stop_mult=2,profit_mult=5,risk=0.03,weight=0.95,short=True)
    def __init__(self):
        self.adx=bt.ind.ADX(period=self.p.adx_period)
        self.atr=bt.ind.ATR(period=self.p.atr_period)
        self.stop_price=self.profit_price=0
    def next(self):
        n=max(self.p.fast,self.p.slow)+1
        if len(self.data)<n:return
        hist=np.array(self.data.close.get(size=n))
        f=talib.LINEARREG(hist,timeperiod=self.p.fast)
        s=talib.LINEARREG(hist,timeperiod=self.p.slow)
        c=hist[-1]
        a=self.atr[0]
        if self.position:
            if self.position.size>0 and (c<=self.stop_price or c>=self.profit_price or (f[-1]<s[-1] and self.adx[0]<self.p.adx_exit)):self.close()
            elif self.position.size<0 and (c>=self.stop_price or c<=self.profit_price or (f[-1]>s[-1] and self.adx[0]<self.p.adx_exit)):self.close()
        elif self.adx[0]>self.p.adx_entry and a>0:
            direction=1 if f[-2]<=s[-2] and f[-1]>s[-1] else -1 if f[-2]>=s[-2] and f[-1]<s[-1] and self.p.short else 0
            qty=min(int(self.broker.getcash()*self.p.risk/(a*self.p.stop_mult)),int(self.broker.getcash()*self.p.weight/c))
            if direction and qty>0:
                self.stop_price=c-direction*a*self.p.stop_mult
                self.profit_price=c+direction*a*self.p.profit_mult
                if direction>0:self.buy(size=qty)
                else:self.sell(size=qty)
''',"Jesse MA 类型 11 是 LINEARREG；固定原默认价格类型 close，ATR 风险和止盈止损改收盘判断。","jesse-ai contributors","Jesse")

port(JESSE,"TurtleRules/__init__.py","Jesse_TurtleS1","海龟 S1 突破 / ATR / 加仓",'''
class Jesse_TurtleS1(bt.Strategy):
    params=dict(entry=20,exit=10,atr_period=20,risk=0.01,stop_mult=2,pyramid=0.5,max_units=4,weight=0.90)
    def __init__(self):
        self.h=bt.ind.Highest(self.data.high(-1),period=self.p.entry)
        self.l=bt.ind.Lowest(self.data.low(-1),period=self.p.exit)
        self.a=bt.ind.ATR(period=self.p.atr_period)
        self.units=0
        self.last=0
        self.stop_price=0
    def next(self):
        c=self.data.close[0]
        a=self.a[0]
        if a<=0:return
        if self.position and (self.data.low[0]<=self.l[0] or c<=self.stop_price):
            self.close()
            self.units=0
            return
        enter=not self.position and self.data.high[0]>=self.h[0]
        pyramid=self.position and self.units<self.p.max_units and c>=self.last+self.p.pyramid*a
        if enter or pyramid:
            cash=self.broker.getcash()
            qty=min(int(self.broker.getvalue()*self.p.risk/a),int(cash*self.p.weight/c))
            if qty>0:
                self.buy(size=qty)
                self.units+=1
                self.last=c
                self.stop_price=c-self.p.stop_mult*a
''',"单标的做多研究版：用前期通道排除当前 K 线，最多 4 单位、每 0.5 ATR 加仓和 2 ATR 收盘止损；未移植多空账户及盈利交易跳过规则，不等同完整海龟交易系统。","FengkieJ","Jesse")

# PyAlgoTrade event-driven equity examples.
port(PYA,"samples/bbands.py","PyAlgo_BBands","布林 40 日下轨买入 / 上轨卖出",'''
class PyAlgo_BBands(bt.Strategy):
    params=dict(period=40,deviation=2,weight=0.95)
    def __init__(self):
        self.bb=bt.ind.BollingerBands(period=self.p.period,devfactor=self.p.deviation)
    def next(self):
        if not self.position and self.data.close[0]<self.bb.bot[0]:self.order_target_percent(target=self.p.weight)
        elif self.position and self.data.close[0]>self.bb.top[0]:self.close()
''',"原示例资金全仓；移植保留手续费缓冲。", "Gabriel Martin Becedillas Ruiz","PyAlgoTrade")

port(PYA,"samples/rsi2.py","PyAlgo_RSI2","RSI2 + SMA 趋势 / 交叉退出",'''
class PyAlgo_RSI2(bt.Strategy):
    params=dict(entry=200,exit=5,rsi=2,oversold=10,overbought=90,weight=0.90,short=True)
    def __init__(self):
        self.e=bt.ind.SMA(period=self.p.entry)
        self.x=bt.ind.SMA(period=self.p.exit)
        self.r=bt.ind.RSI(period=self.p.rsi,safediv=True)
        self.cross=bt.ind.CrossOver(self.data.close,self.x)
    def next(self):
        c=self.data.close[0]
        if not self.position:
            if c>self.e[0] and self.r[0]<=self.p.oversold:self.order_target_percent(target=self.p.weight)
            elif self.p.short and c<self.e[0] and self.r[0]>=self.p.overbought:self.order_target_percent(target=-self.p.weight)
        elif (self.position.size>0 and self.cross[0]>0) or (self.position.size<0 and self.cross[0]<0):self.close()
''',"不同于 Jesse RSI2 状态退出，原 PyAlgoTrade 使用收盘穿越 SMA5 的事件。","Gabriel Martin Becedillas Ruiz","PyAlgoTrade")

port(PYA,"samples/vwap_momentum.py","PyAlgo_VWAP","VWAP 偏离 1% 分批增减仓",'''
class PyAlgo_VWAP(bt.Strategy):
    params=dict(period=5,threshold=0.01,lot=100,max_notional=1000000)
    def __init__(self):
        self.pv=bt.ind.SumN(((self.data.high+self.data.low+self.data.close)/3)*self.data.volume,period=self.p.period)
        self.v=bt.ind.SumN(self.data.volume,period=self.p.period)
    def next(self):
        if self.v[0]<=0:return
        c=self.data.close[0]
        vwap=self.pv[0]/self.v[0]
        if c>vwap*(1+self.p.threshold) and self.position.size*c<self.p.max_notional:
            qty=min(self.p.lot,int(self.broker.getcash()*0.95/c))
            if qty>0:self.buy(size=qty)
        elif c<vwap*(1-self.p.threshold) and self.position.size>0:
            self.sell(size=min(self.p.lot,self.position.size))
''',"保留原每次 100 股、名义仓位上限；按现金约束，日线成交量加权典型价口径。","Gabriel Martin Becedillas Ruiz","PyAlgoTrade")

port(PYA,"samples/sma_crossover.py","PyAlgo_PriceSMA","收盘穿越 SMA163",'''
class PyAlgo_PriceSMA(bt.Strategy):
    params=dict(period=163,weight=0.95)
    def __init__(self):
        self.m=bt.ind.SMA(period=self.p.period)
        self.cross=bt.ind.CrossOver(self.data.close,self.m)
    def next(self):
        if not self.position and self.cross[0]>0:self.order_target_percent(target=self.p.weight)
        elif self.position and self.cross[0]<0:self.close()
''',"原 sma_crossover_sample 的周期 163。","Gabriel Martin Becedillas Ruiz","PyAlgoTrade")

# Popular independent quant-trading project (Apache-2.0). These are ports
# of actual source decisions, not performance claims or downstream data.
port(QT,"MACD Oscillator backtest.py","QT_SMAOscillator","双 SMA 零轴振荡器",'''
class QT_SMAOscillator(bt.Strategy):
    params=dict(fast=12,slow=26,weight=0.95)
    def __init__(self):
        self.f=bt.ind.SMA(period=self.p.fast)
        self.s=bt.ind.SMA(period=self.p.slow)
    def next(self):
        if not self.position and self.f[0]>=self.s[0]:self.order_target_percent(target=self.p.weight)
        elif self.position and self.f[0]<self.s[0]:self.close()
''',"源码虽然命名 MACD，但实际以 SMA 差值为信号，不是标准 EMA-MACD。原例从交互输入周期；这里提供 12、26 默认。","je-suis-tm","quant-trading")

port(QT,"Awesome Oscillator backtest.py","QT_Awesome","Awesome 零轴 / 三根蜡烛碟形",'''
class QT_Awesome(bt.Strategy):
    params=dict(fast=5,slow=34,weight=0.95)
    def __init__(self):
        mid=(self.data.high+self.data.low)/2
        self.ao=bt.ind.SMA(mid,period=self.p.fast)-bt.ind.SMA(mid,period=self.p.slow)
    def next(self):
        if len(self.data)<self.p.slow+2:return
        a,b,c=self.ao[0],self.ao[-1],self.ao[-2]
        up=self.data.close[0]>self.data.open[0]
        p1=self.data.close[-1]>self.data.open[-1]
        p2=self.data.close[-2]>self.data.open[-2]
        buy=(not up and p1 and p2 and b>c and b<0 and a<0)
        sell=(up and not p1 and not p2 and b<c and b>0 and a>0)
        # Source subsequently uses the sign of the two moving-average difference.
        if a>0:buy,sell=True,False
        elif a<0:buy,sell=False,True
        if not self.position and buy:self.order_target_percent(target=self.p.weight)
        elif self.position and sell:self.close()
''',"遵循源码中碟形之后零轴条件的覆盖顺序。","je-suis-tm","quant-trading")

port(QT,"Heikin-Ashi backtest.py","QT_HeikinMarubozu","Heikin-Ashi 反向光头蜡烛加仓",'''
class QT_HeikinMarubozu(bt.Strategy):
    params=dict(max_units=3,unit_weight=0.28)
    def __init__(self):
        self.ha_open=None
        self.ha_close=None
        self.units=0
    def next(self):
        c=(self.data.open[0]+self.data.close[0]+self.data.high[0]+self.data.low[0])/4
        o=self.data.open[0] if self.ha_open is None else (self.ha_open+self.ha_close)/2
        high=max(o,c,self.data.high[0],self.data.low[0])
        low=min(o,c,self.data.high[0],self.data.low[0])
        po,pc=self.ha_open,self.ha_close
        self.ha_open,self.ha_close=o,c
        if po is None:return
        if o>c and o==high and abs(o-c)>abs(po-pc) and po>pc and self.units<self.p.max_units:
            target=min(0.95,(self.units+1)*self.p.unit_weight)
            self.order_target_percent(target=target)
            self.units+=1
        elif self.position and o<c and o==low and po<pc:
            self.close()
            self.units=0
''',"原源码的买入确实为反向蜡烛条件；按 3 个可调单位控制累计仓位。","je-suis-tm","quant-trading")

port(QT,"Parabolic SAR backtest.py","QT_PSAR","递推 PSAR 多头/空仓",'''
class QT_PSAR(bt.Strategy):
    params=dict(initial=0.02,step=0.02,maximum=0.2,weight=0.95)
    def __init__(self):
        self.trend=0
        self.sar=self.ep=0
        self.af=self.p.initial
    def next(self):
        if len(self.data)<2:return
        if len(self.data)==2:
            self.trend=1 if self.data.close[0]>self.data.close[-1] else -1
            self.sar=self.data.high[-1] if self.trend>0 else self.data.low[-1]
            self.ep=self.data.high[0] if self.trend>0 else self.data.low[0]
            real=self.sar
        else:
            t=self.sar+self.af*(self.ep-self.sar)
            if self.trend<0:
                sar=max(t,self.data.high[-1],self.data.high[-2])
                trend=1 if sar<self.data.high[0] else self.trend-1
            else:
                sar=min(t,self.data.low[-1],self.data.low[-2])
                trend=-1 if sar>self.data.low[0] else self.trend+1
            ep=(self.data.low[0] if trend==-1 else min(self.data.low[0],self.ep)) if trend<0 else (self.data.high[0] if trend==1 else max(self.data.high[0],self.ep))
            real=self.ep if abs(trend)==1 else sar
            self.af=self.p.initial if abs(trend)==1 else (self.af if ep==self.ep else min(self.p.maximum,self.af+self.p.step))
            self.sar,self.ep,self.trend=sar,ep,trend
        if not self.position and real<self.data.close[0]:self.order_target_percent(target=self.p.weight)
        elif self.position and real>=self.data.close[0]:self.close()
''',"直接移植源文件的递推和初始加速因子，而非替换成泛化的 PSAR 示例。","je-suis-tm","quant-trading")

port(QT,"RSI Pattern Recognition backtest.py","QT_RSIZones","RSI 区间多空/空仓",'''
class QT_RSIZones(bt.Strategy):
    params=dict(period=14,low=30,high=70,weight=0.90,short=True)
    def __init__(self):
        self.gain=self.loss=None
    def next(self):
        if len(self.data)<2:return
        d=self.data.close[0]-self.data.close[-1]
        u,v=max(0,d),max(0,-d)
        n=self.p.period
        self.gain=u if self.gain is None else (self.gain*(n-1)+u)/n
        self.loss=v if self.loss is None else (self.loss*(n-1)+v)/n
        if len(self.data)<=n:return
        r=100*self.gain/(self.gain+self.loss) if self.gain+self.loss>0 else 50
        target=self.p.weight if r<self.p.low else -self.p.weight if self.p.short and r>self.p.high else 0
        sign=1 if self.position.size>0 else -1 if self.position.size<0 else 0
        dest=1 if target>0 else -1 if target<0 else 0
        if sign!=dest:self.order_target_percent(target=target)
''',"只移植原文件中无未来数据的 RSI 区间基线 signal_generation；未移植使用未来形态搜索的 pattern_recognition。","je-suis-tm","quant-trading")

port(QT,"Shooting Star backtest.py","QT_ShootingStar","确认射击之星 + 持有期限",'''
class QT_ShootingStar(bt.Strategy):
    params=dict(wick=0.2,body=0.5,stop=0.05,holding=7,weight=0.9,min_history=10)
    def __init__(self):
        self.total=0
        self.entry_bar=0
    def next(self):
        self.total+=self.data.open[0]-self.data.close[0]
        if len(self.data)<self.p.min_history:return
        if self.position:
            if abs(self.data.close[0]/self.position.price-1)>self.p.stop or len(self.data)-self.entry_bar>=self.p.holding:
                self.close()
            return
        # Original tests the NEXT candle. Wait until that confirming bar arrives,
        # and use only the mean available at that time, never the full sample mean.
        o,c,h,l=self.data.open[-1],self.data.close[-1],self.data.high[-1],self.data.low[-1]
        b=o-c
        if b>=0 and c-l<self.p.wick*abs(b) and abs(b)<abs(self.total/len(self.data))*self.p.body and h-o>=2*b and c>=self.data.close[-2]>=self.data.close[-3] and self.data.high[0]<=h and self.data.close[0]<=c:
            self.order_target_percent(target=-self.p.weight)
            self.entry_bar=len(self.data)+1
''',"因原例使用 shift(-1) 与全样本均值，明确改为次日确认后才产生信号、扩展历史均值；这是无未来数据的修正版，不声称复现原收益。","je-suis-tm","quant-trading")

port(QT,"Dual Thrust backtest.py","QT_DualThrustDaily","Dual Thrust 日线开盘区间突破",'''
class QT_DualThrustDaily(bt.Strategy):
    params=dict(period=5,upper=0.5,lower=0.5,weight=0.90,short=True)
    def __init__(self):
        h=bt.ind.Highest(self.data.high(-1),period=self.p.period)
        l=bt.ind.Lowest(self.data.low(-1),period=self.p.period)
        hc=bt.ind.Highest(self.data.close(-1),period=self.p.period)
        lc=bt.ind.Lowest(self.data.close(-1),period=self.p.period)
        self.r=bt.Max(h-lc,hc-l)
    def next(self):
        c,o=self.data.close[0],self.data.open[0]
        if c>o+self.p.upper*self.r[0] and self.position.size<=0:self.order_target_percent(target=self.p.weight)
        elif c<o-self.p.lower*self.r[0] and self.position.size>=0:self.order_target_percent(target=-self.p.weight if self.p.short else 0)
''',"日线变种：原脚本为伦敦盘中且当日平仓，本移植使用前 5 根已完成日线与当前开盘阈值、收盘确认，并持仓至反向信号。非原盘中策略等价。","je-suis-tm","quant-trading")

# Community Backtrader implementations, stripped of filesystem/logging.
port(CBT,"BollBand and ADX/BB_ADX.py","Community_BBADX","ADX 低趋势区布林回归 + 止损",'''
class Community_BBADX(bt.Strategy):
    params=dict(period=20,dev=2,adx_period=14,adx_max=40,weight=0.9,short=True)
    def __init__(self):
        self.adx=bt.ind.ADX(period=self.p.adx_period)
        self.bb=bt.ind.BollingerBands(period=self.p.period,devfactor=self.p.dev)
        self.stop_price=0
    def next(self):
        c,prev=self.data.close[0],self.data.close[-1]
        if not self.position and self.adx[0]<self.p.adx_max:
            if prev<self.bb.bot[-1] and c>=self.bb.bot[0]:
                self.stop_price=self.bb.bot[0]
                self.order_target_percent(target=self.p.weight)
            elif self.p.short and prev>self.bb.top[-1] and c<=self.bb.top[0]:
                self.stop_price=self.bb.top[0]
                self.order_target_percent(target=-self.p.weight)
        elif self.position.size>0 and (c<=self.stop_price or (prev<self.bb.mid[-1] and c>=self.bb.mid[0])):
            self.close()
        elif self.position.size<0 and (c>=self.stop_price or (prev>self.bb.mid[-1] and c<=self.bb.mid[0])):
            self.close()
''',"原 stop 订单改为收盘触发避免未成交止损遗留，移除优化 CSV 写入。","Jason Gin","Backtrader 社区")

port(CBT,"StochasticSR/Stochastic_SR_Backtest.py","Community_StochasticSR","随机指标 + Donchian 支撑阻力止损",'''
class Community_StochasticSR(bt.Strategy):
    params=dict(period=14,k=3,d=3,upper=80,lower=20,profit_long=70,profit_short=30,stop_pct=0.02,weight=0.90,short=True)
    def __init__(self):
        self.st=bt.ind.Stochastic(period=self.p.period,period_dfast=self.p.k,period_dslow=self.p.d,safediv=True)
        self.h=bt.ind.Highest(self.data.high,period=self.p.period)
        self.l=bt.ind.Lowest(self.data.low,period=self.p.period)
        self.stop_level=0
    def next(self):
        c=self.data.close[0]
        d0,d1=self.st.percD[0],self.st.percD[-1]
        if not self.position:
            if d1<=self.p.lower<=d0:
                self.stop_level=max(self.l[0],c*(1-self.p.stop_pct))
                self.order_target_percent(target=self.p.weight)
            elif self.p.short and d1>=self.p.upper>=d0:
                self.stop_level=min(self.h[0],c*(1+self.p.stop_pct))
                self.order_target_percent(target=-self.p.weight)
        elif self.position.size>0 and (c<=self.stop_level or d0>=self.p.profit_long):self.close()
        elif self.position.size<0 and (c>=self.stop_level or d0<=self.p.profit_short):self.close()
''',"原外汇固定 pips 改为可调价格百分比风险，收盘触发；移除日志文件及 OCO 外部配置。","Jason Gin","Backtrader 社区")

port(CN,"cn_trader/stock/strategy/ene.py","CN_ENEVolume","A 股 ENE 轨道 + 20 日量能新高",'''
class CN_ENEVolume(bt.Strategy):
    params=dict(volume_period=20,ema_period=20,smooth=3,high_rate=1.2,weight=0.95)
    def __init__(self):
        e=bt.ind.EMA(period=self.p.ema_period)
        self.mid=bt.ind.EMA(e,period=self.p.smooth)
        self.top=bt.ind.EMA(self.mid*self.p.high_rate,period=self.p.smooth)
        self.vmax=bt.ind.Highest(self.data.volume,period=self.p.volume_period)
    def next(self):
        c=self.data.close[0]
        if not self.position and c>self.mid[0] and self.data.volume[0]==self.vmax[0]:
            self.order_target_percent(target=self.p.weight)
        elif self.position and c>self.top[0]:self.close()
''',"同时移植原 ENE 指标公式（cn_trader/stock/indicator/ene.py），交易按平台下一开盘口径。","Copyright 2020-present BigFish","cn-trader")

# Hikyuu's open-source stock research signals. A signal component is not a
# complete portfolio; each exposed port adds only the platform position policy.
port(HK,"hikyuu/examples/Turtle_SG.py","HK_TurtleClose","海龟收盘价通道信号",'''
class HK_TurtleClose(bt.Strategy):
    params=dict(period=20,weight=0.95)
    def __init__(self):
        self.h=bt.ind.Highest(self.data.close(-1),period=self.p.period)
        self.l=bt.ind.Lowest(self.data.close(-1),period=self.p.period)
    def next(self):
        c=self.data.close[0]
        if not self.position and c>=self.h[0]:self.order_target_percent(target=self.p.weight)
        elif self.position and c<=self.l[0]:self.close()
''',"源 TurtleSignal 用历史收盘价而非最高/最低价，保持该区别；增加平台目标仓位。","fasiondog","Hikyuu")

port(HK,"hikyuu_cpp/hikyuu/trade_sys/signal/imp/CrossGoldSignal.cpp","HK_CrossGold","金叉/死叉与双线同向斜率",'''
class HK_CrossGold(bt.Strategy):
    params=dict(fast=10,slow=30,weight=0.95)
    def __init__(self):
        self.f=bt.ind.SMA(period=self.p.fast)
        self.s=bt.ind.SMA(period=self.p.slow)
    def next(self):
        f,s,pf,ps=self.f[0],self.s[0],self.f[-1],self.s[-1]
        if not self.position and pf<ps and f>s and f>pf and s>ps:self.order_target_percent(target=self.p.weight)
        elif self.position and pf>ps and f<s and f<pf and s<ps:self.close()
''',"源 SG_CrossGold 接收任意两指标；此处作为可运行实例选择 10/30 SMA。","Hikyuu contributors","Hikyuu")

port(HK,"hikyuu_cpp/hikyuu/trade_sys/signal/imp/SingleSignal.cpp","HK_Single","均线三周期斜率波动过滤",'''
class HK_Single(bt.Strategy):
    params=dict(period=20,filter_n=20,filter_p=0.1,weight=0.95)
    def __init__(self):
        self.i=bt.ind.SMA(period=self.p.period)
        self.dev=bt.ind.StandardDeviation(self.i-self.i(-1),period=self.p.filter_n)
    def next(self):
        x=self.i[0]
        d,d2,d3=x-self.i[-1],x-self.i[-2],x-self.i[-3]
        f=self.dev[0]*self.p.filter_p
        if not self.position and d>0 and max(d,d2,d3)>f:self.order_target_percent(target=self.p.weight)
        elif self.position and d<0 and min(d,d2,d3)<-f:self.close()
''',"源 SG_Single 支持任意指标；选用 SMA20，标准差按 Backtrader 实现；使用源码 filter_n=20, filter_p=0.1。","Hikyuu contributors","Hikyuu")

port(HK,"hikyuu_cpp/hikyuu/trade_sys/signal/imp/SingleSignal2.cpp","HK_Single2","指标波动阈值与历史极值",'''
class HK_Single2(bt.Strategy):
    params=dict(period=20,filter_n=20,filter_p=0.1,weight=0.95)
    def __init__(self):
        self.i=bt.ind.SMA(period=self.p.period)
        self.dev=bt.ind.StandardDeviation(self.i-self.i(-1),period=self.p.filter_n)(-1)
        self.low=bt.ind.Lowest(self.i(-1),period=self.p.filter_n)
        self.high=bt.ind.Highest(self.i(-1),period=self.p.filter_n)
    def next(self):
        f=self.dev[0]*self.p.filter_p
        buy=self.i[0]-self.low[0]>f
        sell=self.high[0]-self.i[0]>f
        if not self.position and buy:self.order_target_percent(target=self.p.weight)
        elif self.position and not buy and sell:self.close()
''',"保留源 SG_Single2 的买信号优先级与上一根标准差；指标实例为 SMA20。","Hikyuu contributors","Hikyuu")

port(HK,"hikyuu_cpp/hikyuu/trade_sys/signal/imp/BandSignal.cpp","HK_BandRSI","RSI 双阈值趋势区间",'''
class HK_BandRSI(bt.Strategy):
    params=dict(period=14,lower=40,upper=60,weight=0.95)
    def __init__(self):
        self.r=bt.ind.RSI(period=self.p.period,safediv=True)
    def next(self):
        if not self.position and self.r[0]>self.p.upper:self.order_target_percent(target=self.p.weight)
        elif self.position and self.r[0]<self.p.lower:self.close()
''',"源 SG_Band 任意指标高于上限买、低于下限卖；选 RSI14 40/60 作为可运行实例。","Hikyuu contributors","Hikyuu")

port(LEAN,"Algorithm.Python/RegressionChannelAlgorithm.py","Lean_RegressionChannel","线性回归通道反转",'''
import talib
import numpy as np
class Lean_RegressionChannel(bt.Strategy):
    params=dict(period=30,width=2,weight=0.9,short=True)
    def next(self):
        if len(self.data)<self.p.period:return
        x=np.array(self.data.close.get(size=self.p.period),dtype=float)
        center=talib.LINEARREG(x,timeperiod=self.p.period)[-1]
        dev=np.std(x)
        c=x[-1]
        if self.position.size<=0 and c<center-self.p.width*dev:self.order_target_percent(target=self.p.weight)
        elif self.position.size>=0 and c>center+self.p.width*dev:self.order_target_percent(target=-self.p.weight if self.p.short else 0)
''',"源分钟观察配日线回归通道，改成日线观察；LEAN RegressionChannel.cs 使用价格标准差而非残差标准差。","Copyright 2014 QuantConnect Corporation","LEAN")

port(LEAN,"Algorithm.Python/RollingWindowAlgorithm.py","Lean_RollingSlope","滚动 SMA5 斜率一次买入",'''
class Lean_RollingSlope(bt.Strategy):
    params=dict(period=5,lag=4,weight=0.95)
    def __init__(self):
        self.m=bt.ind.SMA(period=self.p.period)
    def next(self):
        if len(self.data)<self.p.period+self.p.lag:return
        if not self.position and self.m[0]>self.m[-self.p.lag]:self.order_target_percent(target=self.p.weight)
''',"原教学示例只入场，未定义卖出规则，保留该行为。","Copyright 2014 QuantConnect Corporation","LEAN")

# Sources which require a different market/data/execution model stay visible
# as references, rather than masquerading as runnable single-stock strategies.
EXCLUDED = [
    (JESSE,"DUAL_THRUST/__init__.py","Jesse_DualThrust","Dual Thrust 多周期","依赖锚定时间框架及原交易所止损，需独立多周期适配。","Jesse"),
    (QT,"Bollinger Bands Pattern Recognition backtest.py","QT_BBPattern","布林带多点形态识别","原算法向后搜索形态完成点；暂不迁移含未来数据的信号。","quant-trading"),
    (QT,"London Breakout backtest.py","QT_LondonBreakout","伦敦时段突破","需要外汇分钟级时区与日内会话，不等价于单标的日线。","quant-trading"),
    (QT,"Pair trading backtest.py","QT_Pairs","配对交易","依赖两份同步行情与组合持仓。","quant-trading"),
    (QT,"Options Straddle backtest.py","QT_Options","期权跨式组合","需要期权定价、合约及组合撮合。","quant-trading"),
    (QT,"VIX Calculator.py","QT_VIX","VIX 计算","需要期权链，且不是独立单标的策略。","quant-trading"),
    (PYA,"samples/market_timing.py","PyAlgo_MarketTiming","多资产相对强度择时","多资产分类排名及定期调仓需要组合引擎。","PyAlgoTrade"),
    (PYA,"samples/statarb_erniechan.py","PyAlgo_StatArb","Ernie Chan 统计套利","需要双标的价差与对冲交易。","PyAlgoTrade"),
]

def manual(root, commit, spec, license):
    repo,path,name,title,code,note,author,framework=spec
    if not (root/path).is_file():
        raise ValueError(f"Missing upstream source: {repo}/{path}")
    r=entry(repo,commit,path,name,framework+" · "+title,license,PORT_NOTE+" "+note,framework)
    r["code"]=(f"# SPDX-License-Identifier: {license}\n# Original source: {r['sourceUrl']}\n"
               f"# Upstream attribution: {author}.\n# Modified single-stock historical port; see docs/opensource-strategy-catalog.md.\n"
               "import backtrader as bt\n"+code.strip()+"\n")
    ast.parse(r["code"])
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("freqtrade","technical","community","jesse","jesse_indicators","pyalgo","quant","backtrader_community","cn","hikyuu","lean"):
        p.add_argument(arg,type=Path)
    p.add_argument("--bubblewrap",type=Path)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--only",nargs="+",help="Revalidate named expansion entries while retaining the other exact prior results.")
    p.add_argument("--catalog",type=Path,default=ROOT/"tools/web/static/opensource-strategies.json")
    a=p.parse_args()
    sources={
        COMMUNITY:(a.community,"GPL-3.0-only"), JESSE:(a.jesse,"MIT"),
        PYA:(a.pyalgo,"Apache-2.0"), QT:(a.quant,"Apache-2.0"), CBT:(a.backtrader_community,"MIT"),
        CN:(a.cn,"Apache-2.0"), HK:(a.hikyuu,"Apache-2.0"), LEAN:(a.lean,"Apache-2.0")
    }
    for r,lic in sources.values():
        check_license(r,"GNU GENERAL PUBLIC LICENSE" if lic=="GPL-3.0-only" else "MIT License" if lic=="MIT" else "Apache License")
    check_license(a.freqtrade,"GNU GENERAL PUBLIC LICENSE")
    commits={repo:sha(root) for repo,(root,lic) in sources.items()}
    ft,tech,jind=sha(a.freqtrade),sha(a.technical),sha(a.jesse_indicators)
    data=json.loads(a.catalog.read_text(encoding="utf-8"))
    pinned={s["repository"]:s["commit"] for s in data["sources"]}
    if pinned[FT]!=ft or pinned[TECH]!=tech or pinned[LEAN]!=commits[LEAN]:
        raise ValueError("Use the original pinned Freqtrade and technical sources")
    # A second invocation regenerates the expansion, not duplicate it.
    base=[r for r in data["entries"] if not r.get("expansion")]
    candidates=[]
    for rel,title in OFFICIAL_FT.items():
        helpers=CMF_HELPER if rel.endswith("TechnicalExampleStrategy.py") else ""
        row=ft_port(a.freqtrade,rel,title,ft,tech,extra_helpers=helpers)
        if helpers and row.get("code"):
            row["code"]="# Helper source: "+TECH+"/blob/"+tech+"/technical/indicators/volume_indicators.py\n"+row["code"]
        candidates.append(row)
    for name,title in COMMUNITY_FT.items():
        rel=f"{name}/{name}.py"
        source=(a.community/"strategies"/rel).read_text(encoding="utf-8-sig")
        if re.search(r"(?i)(all rights reserved|non.commercial|proprietary|not for redistribution)",source):
            row=entry(COMMUNITY,commits[COMMUNITY],"strategies/"+rel,"FT_"+name,title,"GPL-3.0-only",PORT_NOTE,"Freqtrade 社区")
            row.update(status="excluded",reason="源码可能存在额外许可限制，未复制代码。")
        elif "chikou_span" in re.sub(r"(?m)^\s*#.*$","",source):
            row=entry(COMMUNITY,commits[COMMUNITY],"strategies/"+rel,"FT_"+name,title,"GPL-3.0-only",PORT_NOTE,"Freqtrade 社区")
            row.update(status="excluded",reason="可能依赖一目均衡未来位移 Chikou，不移植。")
        else:
            h=ICHIMOKU_HELPER if name.startswith("Ichimoku") else KELTNER_HELPER if name=="keltnerchannel" else VWAP_HELPER if name=="VWAP" else ""
            row=ft_port(a.community,rel,title,commits[COMMUNITY],tech,repo=COMMUNITY,path_prefix="strategies",extra_helpers=h,framework="Freqtrade 社区")
            if h==ICHIMOKU_HELPER and row.get("code"):
                row["code"]="# Helper source: "+TECH+"/blob/"+tech+"/technical/indicators/indicators.py\n"+row["code"]
            if row.get("code") and name in {"SuperTrendPure","FastSupertrend"}:
                # New NumPy cannot promote a string and floating NaN in where().
                # Neither strategy trades on the missing trend-direction sentinel.
                # Remove only unused wall-clock benchmarking statements.
                row["code"]=row["code"].replace("np.NaN","None")
                row["code"]="\n".join(line for line in row["code"].splitlines() if line.strip() not in {"start_time = time.time()","end_time = time.time()"})+"\n"
                row["note"]+=" NumPy 2 的空趋势值用 None；移除计时诊断，不改成交判断。"
            if row.get("code") and name=="keltnerchannel":
                row["code"]=row["code"].replace("qtpylib.keltner_channel(","_keltner(")
            if row.get("code") and name=="VWAP":
                row["code"]=row["code"].replace("qtpylib.rolling_vwap(","_rolling_vwap(")
                row["note"]+=" CTI 使用尾部窗口与时间索引的 Pearson 相关，滚动 VWAP 使用原 QTPyLib 定义。"
            # Any public original author e-mail is available at the permanent
            # source link; preserve the name/handle, not a copied address.
            if row.get("code"):
                row["code"]=re.sub(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}","[see original source]",row["code"])
        candidates.append(row)
    for spec in PORTS:
        repo=spec[0]
        root,lic=sources[repo]
        candidates.append(manual(root,commits[repo],spec,lic))
    for repo,rel,name,title,reason,framework in EXCLUDED:
        root,lic=sources[repo]
        if not (root/rel).is_file():raise ValueError(f"Missing source {rel}")
        r=entry(repo,commits[repo],rel,name,framework+" · "+title,lic,PORT_NOTE,framework)
        r.update(status="excluded",reason=reason)
        candidates.append(r)
    import studio
    if a.bubblewrap:studio.BWRAP=a.bubblewrap.resolve()
    if not studio.available() or "--disable-userns" not in subprocess.check_output([str(studio.BWRAP),"--help"],text=True):
        raise SystemExit("No safe studio runtime; no unsandboxed fallback.")
    previous={r["id"]:r for r in data["entries"] if r.get("expansion")==2}
    if a.only:
        if any(pinned.get(repo)!=commit for repo,commit in commits.items()) or pinned.get(JIND)!=jind:
            raise ValueError("Pinned expansion sources changed; revalidate the complete expansion")
        wanted=set(a.only)
        if wanted-{r["entry"] for r in candidates}:raise ValueError("Unknown --only entry")
        if set(previous)!={r["id"] for r in candidates}:raise ValueError("Full expansion validation required first")
    selected=[r for r in candidates if not a.only or r["entry"] in wanted]
    rows=[]
    with ThreadPoolExecutor(max_workers=max(1,min(a.workers,4))) as pool:
        for i,r in enumerate(pool.map(validate,selected),1):
            r["expansion"]=2
            print(f"[{i}/{len(selected)}] {r['status']} {r['entry']} {r.get('fills','')} {r['reason'][:140]}",flush=True)
            rows.append(r)
    updated={r["id"]:r for r in rows}
    entries=base+[updated.get(r["id"]) or previous[r["id"]] for r in candidates]
    if len({r["id"] for r in entries})!=len(entries):raise RuntimeError("Duplicate strategy source ID")
    data["entries"]=entries
    data["sources"]=[s for s in data["sources"] if s["repository"] not in sources and s["repository"]!=JIND]
    data["sources"] += [dict(repository=repo,commit=commits[repo],license=lic) for repo,(root,lic) in sources.items()]
    data["sources"].append(dict(repository=JIND,commit=jind,license="Indicator default reference only"))
    for source in data["sources"]:
        if source["repository"]==TECH:source["license"]="GPL-3.0-only (native indicators); Apache-2.0 (vendored QTPyLib subset)"
    c=Counter(r["status"] for r in entries)
    data["summary"]=dict(total=len(entries),validated=c["validated"],noTrades=c["no_trades"],excluded=c["excluded"])
    a.catalog.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(data["summary"],flush=True)

if __name__=="__main__":main()
