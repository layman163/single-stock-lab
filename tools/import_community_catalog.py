#!/usr/bin/env python3
"""Port selected single-instrument signals from verified open-source repositories.

Freqtrade logic runs on a prefix of arrived OHLCV bars, never on future rows.
LEAN examples are explicit ports of the cited daily decisions. All entries go
through Single Stock Lab's existing sandbox before being offered as runnable.
"""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from import_backtrader_catalog import ROOT, DEFAULT, validate

FT = "https://github.com/freqtrade/freqtrade-strategies"
LEAN = "https://github.com/QuantConnect/Lean"
TECH = "https://github.com/freqtrade/technical"
CANDIDATES = {
    "berlinguyinca/ADXMomentum.py": "ADX / DI / MOM 动量",
    "berlinguyinca/AdxSmas.py": "ADX 过滤均线交叉",
    "berlinguyinca/ASDTSRockwellTrading.py": "Rockwell MACD 动量",
    "berlinguyinca/AwesomeMacd.py": "耀眼振荡器 + MACD",
    "berlinguyinca/BbandRsi.py": "布林带 + RSI 均值回归",
    "berlinguyinca/BinHV27.py": "ADX、EMA 与方向指标",
    "berlinguyinca/ClucMay72018.py": "EMA、布林带与成交量",
    "berlinguyinca/CMCWinner.py": "CCI + CMO + MFI",
    "berlinguyinca/CombinedBinHAndCluc.py": "BinHV 与 Cluc 联合",
    "berlinguyinca/CofiBitStrategy.py": "高低 EMA + 随机指标",
    "berlinguyinca/EMASkipPump.py": "EMA 趋势与暴涨过滤",
    "berlinguyinca/Low_BB.py": "低位布林带 + MACD",
    "berlinguyinca/MACDStrategy_crossed.py": "MACD 交叉与 CCI",
    "berlinguyinca/Quickie.py": "多指标快速反转",
    "berlinguyinca/Scalp.py": "随机指标与 EMA 区间",
    "berlinguyinca/Simple.py": "RSI、MACD 与布林带",
    "berlinguyinca/SmoothOperator.py": "平滑多指标条件",
    "berlinguyinca/SmoothScalp.py": "平滑随机指标与资金流",
    "berlinguyinca/TDSequentialStrategy.py": "TD 序列计数",
    "hlhb.py": "HLHB EMA、RSI 与 ADX",
    "Strategy001.py": "Heikin-Ashi + EMA",
    "Strategy002.py": "Fisher RSI 与蜡烛形态",
    "Strategy003.py": "多指标趋势反转",
    "Strategy004.py": "CCI、ADX 与随机指标",
    "Strategy005.py": "Fisher RSI / DI",
    "Bandtastic.py": "布林带多级条件",
    "PowerTower.py": "PowerTower 价格变化",
    "SwingHighToSky.py": "CCI / RSI 回摆",
    "UniversalMACD.py": "Universal MACD",
    "PatternRecognition.py": "蜡烛形态识别",
    "MultiMa.py": "多重 TEMA",
    "Supertrend.py": "多组超级趋势",
    "Diamond.py": "可选价格交叉",
    "AlmgrenChrissStrategy.py": "Almgren-Chriss 信号",
}
NOTE = ("原策略面向加密货币；仅迁移单标的 OHLCV 历史信号与可识别参数，"
        "按股票日线前缀计算、收盘判断、次日开盘成交。默认目标仓位 90%；"
        "原固定止损改为收盘价判断，不迁移分钟级 ROI、跟踪止损、交易所、"
        "杠杆、实盘或超参数优化流程，不代表原市场/周期回测等价。")
LEAN_NOTE = ("将原 LEAN 决策移植到 Backtrader 单股日线；默认目标仓位 95% 留作"
             "费率和开盘波动缓冲，次日开盘成交。指标初始化、撮合、资金及数据口径"
             "与 LEAN 原引擎可能不同。")

# Small, causal subset adapted from the Apache-2.0 QTPyLib fork. Preserve its
# sample-standard-deviation and min_periods conventions; no other vendor code
# or exchange integrations are loaded.
HELPERS = """
import backtrader as bt
import numpy as np
import numpy
import pandas as pd
import pandas
from pandas import DataFrame, Series
from talib import abstract as ta
import talib
from functools import reduce
import math
import datetime

class _Parameter:
    def __init__(self, value):
        self.value = value
        # A normal backtest evaluates the selected parameter, not hyperopt grids.
        self.range = [value]

class qtpylib:
    @staticmethod
    def typical_price(bars):
        return (bars['high'] + bars['low'] + bars['close']) / 3.0

    @staticmethod
    def bollinger_bands(series, window=20, stds=2):
        series = pd.Series(series)
        mean = series.rolling(window=window, min_periods=1).mean()
        std = series.rolling(window=window, min_periods=1).std()
        return pd.DataFrame({'upper':mean+std*stds,'mid':mean,'lower':mean-std*stds},index=series.index)

    @staticmethod
    def crossed(s1, s2, direction=None):
        s1 = pd.Series(s1)
        s2 = pd.Series(s2,index=s1.index) if np.isscalar(s2) or isinstance(s2,np.ndarray) else s2
        above=(s1>s2)&(s1.shift(1)<=s2.shift(1))
        below=(s1<s2)&(s1.shift(1)>=s2.shift(1))
        return above|below if direction is None else above if direction=='above' else below

    @staticmethod
    def crossed_above(s1,s2):
        return qtpylib.crossed(s1,s2,'above')

    @staticmethod
    def crossed_below(s1,s2):
        return qtpylib.crossed(s1,s2,'below')

    @staticmethod
    def awesome_oscillator(df, weighted=False, fast=5, slow=34):
        mid = (df['high'] + df['low'])/2
        if weighted:
            return mid.ewm(fast).mean()-mid.ewm(slow).mean()
        return mid.rolling(fast).mean()-mid.rolling(slow).mean()

    @staticmethod
    def heikinashi(bars):
        ha_close=(bars['open']+bars['high']+bars['low']+bars['close'])/4
        out=np.empty(len(bars),dtype=float)
        out[0]=(bars['open'].iloc[0]+bars['close'].iloc[0])/2
        for i in range(1,len(out)):
            out[i]=(out[i-1]+ha_close.iloc[i-1])/2
        ha_open=pd.Series(out,index=bars.index)
        return pd.DataFrame({'open':ha_open,'close':ha_close,
            'high':pd.concat([bars['high'],ha_open,ha_close],axis=1).max(axis=1),
            'low':pd.concat([bars['low'],ha_open,ha_close],axis=1).min(axis=1)},index=bars.index)
"""

def sha(repo):
    v=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    if not re.fullmatch("[a-f0-9]{40}",v):
        raise ValueError("Invalid commit")
    return v


def check_license(repo, expected):
    choices=[repo/"LICENSE",repo/"LICENSE.txt",repo/"COPYING"]
    if not any(v.is_file() and expected.lower() in v.read_text(encoding="utf-8").lower() for v in choices):
        raise ValueError(f"License not found for {repo.name}")


def entry(repo, commit, rel, name, title, license, note, framework):
    return dict(id=hashlib.sha256(f"{repo}:{rel}:{name}".encode()).hexdigest()[:16],
                title=title, entry=name, path=rel, sourceUrl=f"{repo}/blob/{commit}/{rel}",
                framework=framework, license=license,note=note,status="pending",reason="")


def value(node, constants):
    try:
        return ast.literal_eval(node)
    except (TypeError,ValueError):
        if isinstance(node,ast.Name) and node.id in constants:
            return constants[node.id]
        if isinstance(node,ast.Subscript):
            return value(node.value,constants)[value(node.slice,constants)]
        raise


def attrs(node):
    return {x.attr for x in ast.walk(node) if isinstance(x,ast.Attribute)
            and isinstance(x.value,ast.Name) and x.value.id=="self"}


def clean_method(node):
    # Only plain class methods are accepted; discard framework-only type annotations.
    node.returns=None
    node.type_comment=None
    for arg in node.args.posonlyargs+node.args.args+node.args.kwonlyargs:
        arg.annotation=None
    if node.args.vararg:
        node.args.vararg.annotation=None
    if node.args.kwarg:
        node.args.kwarg.annotation=None
    if any(not isinstance(d, ast.Name) or d.id not in ("staticmethod","classmethod") for d in node.decorator_list):
        raise ValueError("依赖框架专用装饰器。")
    return node


BINHV27_SIGNALS = """
    def signals(self):
        # TA-Lib runs on the exact prefix. Keep its original seed, precision
        # and zero-filled warmup. Only the last three rows feed comparisons.
        h,l,c = (np.asarray(line.get(size=len(self)),dtype=float)
                 for line in (self.data.high,self.data.low,self.data.close))
        clean = np.nan_to_num
        fast = clean(talib.SMA(c,120))[-3:]
        slow = clean(talib.SMA(c,240))[-3:]
        trend = fast - slow
        up = fast[-1] > slow[-1] and trend[-1] > c[-1]/300
        rising = trend[-1] > trend[-2]
        confirmed = rising and trend[-2] > trend[-3]
        continuing = slow[-1] > slow[-2] > slow[-3]
        slowing = fast[-1]-fast[-2] < fast[-2]-fast[-3]
        rsi = clean(talib.RSI(c,5))
        strength = clean(talib.EMA(rsi,5))[-1]
        adx = clean(talib.ADX(h,l,c))[-1]
        minus = clean(talib.MINUS_DI(h,l,c))
        minus_avg = clean(talib.EMA(minus,25))[-1]
        plus = clean(talib.PLUS_DI(h,l,c))[-1]
        low = clean(talib.EMA(c,60))[-1]
        high = clean(talib.EMA(c,120))[-1]
        price = c[-1]
        enter = (slow[-1] > 0 and price < high and price < low
                 and minus[-1] > minus_avg and rsi[-1] >= rsi[-2] and (
            (not rising and not continuing and adx > 25 and not up and strength <= 20)
            or (not rising and continuing and adx > 30 and not up and strength <= 20)
            or (not continuing and adx > 35 and up and strength <= 20)
            or (continuing and adx > 30 and up and strength <= 25)))
        exit_ = (
            (not confirmed and not continuing and (price > low or price > high) and high > 0 and not up)
            or (not confirmed and not continuing and price > high and high > 0
                and (strength >= 75 or price > slow[-1]) and not up)
            or (not confirmed and price > high and high > 0 and adx > 30 and strength >= 80 and up)
            or (confirmed and not continuing and slowing and strength >= 75 and slow[-1] > 0)
            or (confirmed and minus[-1] < plus and price > low and slow[-1] > 0))
        return enter, exit_

    def next(self):
        # Before bar 240 slow is zero, so an entry is impossible.
        if len(self)<240 or self._order: return
        enter, exit_ = self.signals()
"""


TD_STEP = """    def __init__(self):
        self._order = None
        self._buy = self._sell = 0
        self._eighth_low = False

    def notify_order(self, order):
        if not order.alive(): self._order = None

    def signals(self):
        if len(self) < 5:
            return False, False
        close, low, high = self.data.close, self.data.low, self.data.high
        self._buy = self._buy + 1 if close[0] < close[-4] else 0
        self._sell = self._sell + 1 if close[0] > close[-4] else 0
        n = self._buy
        if n == 8:
            self._eighth_low = low[0] < low[-2] or low[0] < low[-1]
        # At nine the original mixed-type .loc row is a pre-write snapshot.
        # Its False flag OR the previous row therefore selects only bar eight.
        enter = n == 9 and self._eighth_low
        if n > 9:
            enter = low[0] < low[6-n] or low[0] < low[7-n]
        exit_ = self._sell > 8 or (self._sell == 8 and
                (high[0] > high[-2] or high[0] > high[-1]))
        return enter, exit_

    def next(self):
        enter, exit_ = self.signals()
        if len(self)<30 or self._order: return
"""


def incremental_td(code):
    # Guard the reference signals, parameters and order code as one reviewed unit.
    original = code.split("class _SourceSignals:")[1]
    if hashlib.sha256(original.encode()).hexdigest() != "1a5e5d6f7d5cabf217027dee809564c107fd13ad2f72508cd21a719fd74254c7":
        raise ValueError("TD source changed, review incremental adapter")
    return (code[:code.index("class _Parameter:")]
            + code[code.index("class FT_TDSequentialStrategy("):code.index("    def __init__(self):",code.index("class FT_TDSequentialStrategy("))]
            + TD_STEP + code[code.index("        if self.position and (exit_"):])


def optimize_port(name, code):
    """Reduce redundant calculations without using any future candles."""
    if name == "FT_BinHV27":
        original = code[code.index("class _SourceSignals:"):]
        if hashlib.sha256(original.encode()).hexdigest() != "b2125c5fb0fafa26d0339d4b964a14dcdb58947013ff75231b69735952bd18e2":
            raise ValueError("BinHV27 source changed, review scalar adapter")
        return (code[:code.index("class _Parameter:")]
                + code[code.index("class FT_BinHV27("):code.index("        self._bars = []")]
                + "        self._order = None\n"
                + original[original.index("    def notify_order"):original.index("    def next(self):")]
                + BINHV27_SIGNALS
                + original[original.index("        if self.position and (exit_"):])
    if name == "FT_TDSequentialStrategy":
        old = "        for index, row in dataframe.iterrows():"
        new = ("        # Other rows never enter the original condition branches.\n"
               "        for index in dataframe.index[(dataframe['seq_buy'] >= 8) | (dataframe['seq_sell'] >= 8)]:\n"
               "            row = dataframe.loc[index]")
        if old not in code:
            raise ValueError("TD port changed; review sparse iteration optimization")
        return incremental_td(code.replace(old, new, 1))
    if name == "FT_StochRSITEMA":
        old = "for rsip in range(self.rsiStart, self.rsiEnd + 1):"
        new = "for rsip in (self.buy_params['rsi-period'],):"
        old2 = "for temap in range(self.temaStart, self.temaEnd + 1):"
        new2 = "for temap in (self.sell_params['tema-period'],):"
        if old not in code or old2 not in code:
            raise ValueError("StochRSITEMA port changed; review selected periods")
        code = code.replace(old,new,1).replace(old2,new2,1)
    if name == "FT_VWAP":
        old = "return close.rolling(length).apply(lambda v:np.corrcoef(v,np.arange(length))[0,1],raw=True)"
        new = ("# All windows are trailing; vectorized Pearson correlation with the time index.\n"
               "        x = pd.Series(np.arange(len(close),dtype=float),index=close.index)\n"
               "        return close.rolling(length).corr(x).replace([np.inf,-np.inf],float('nan'))")
        if old not in code:
            raise ValueError("VWAP port changed; review correlation optimization")
        code = code.replace(old,new,1)
    return code


def ft_port(root, rel, title, commit, tech_commit, repo=FT, path_prefix="user_data/strategies", extra_helpers="", framework="Freqtrade"):
    path=root/path_prefix/rel
    actual=path_prefix+"/"+rel
    clsname=path.stem
    name="FT_"+clsname
    row=entry(repo,commit,actual,name,"Freqtrade · "+title,"GPL-3.0-only",NOTE,framework)
    try:
        source=path.read_text(encoding="utf-8-sig")
        tree=ast.parse(source)
        candidates=[c for c in tree.body if isinstance(c,ast.ClassDef)
                    and any("IStrategy" in ast.unparse(b) for b in c.bases)]
        if len(candidates)!=1:
            raise ValueError("非单一 IStrategy 类。")
        cls=candidates[0]
        methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
        e="populate_entry_trend" if "populate_entry_trend" in methods else "populate_buy_trend"
        x="populate_exit_trend" if "populate_exit_trend" in methods else "populate_sell_trend"
        roots={"populate_indicators",e,x}
        if not roots<=methods.keys():
            raise ValueError("缺少完整指标/入场/退出函数。")
        chosen=set();todo=set(roots)
        while todo:
            n=todo.pop()
            if n in chosen:continue
            chosen.add(n)
            todo.update((attrs(methods[n])&methods.keys())-chosen)
        used=set().union(*(attrs(methods[n]) for n in chosen))-chosen
        if used&{"dp","config","wallets","custom_info","positions","informative_pairs","timeframe"}:
            raise ValueError("依赖额外行情、交易所状态或框架数据提供者。")
        selected=[clean_method(n) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in chosen]
        # Retain module-level helper functions actually referenced by the signal methods.
        # Never retain a launcher, downloads or unrelated top-level statements.
        helper_defs = {n.name:n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n is not cls}
        helper_names=set()
        loads={n.id for m in selected for n in ast.walk(m) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
        pending=loads & helper_defs.keys()
        while pending:
            n=pending.pop()
            if n in helper_names:continue
            helper_names.add(n)
            pending.update(({x.id for x in ast.walk(helper_defs[n]) if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load)} & helper_defs.keys())-helper_names)
        helpers_src="\n\n".join(ast.unparse(clean_method(n) if isinstance(n,ast.FunctionDef) else n) for n in tree.body
                                   if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in helper_names)
        selected_src=helpers_src+"\n"+"\n".join(ast.unparse(n) for n in selected)
        if re.search(r"\.shift\(\s*-\d|center\s*=\s*True|merge_informative|\.resample\(",selected_src):
            raise ValueError("含未来移位或非单日线数据依赖，不迁移。")
        constants={};params={}
        for a in cls.body:
            if isinstance(a,ast.Assign):
                names=[n.id for n in a.targets if isinstance(n,ast.Name)]
                v=a.value
            elif isinstance(a,ast.AnnAssign) and isinstance(a.target,ast.Name):
                names=[a.target.id];v=a.value
            else:continue
            if v is None:continue
            for attr in names:
                if isinstance(v,ast.Call) and (ast.unparse(v.func).endswith("Parameter")):
                    try:
                        d=next(k.value for k in v.keywords if k.arg=="default")
                        default=value(d,constants)
                        if type(default) in (int,float,str,bool):
                            params[attr]=default
                    except (StopIteration,ValueError,TypeError,KeyError):pass
                else:
                    try:constants[attr]=value(v,constants)
                    except (ValueError,TypeError,KeyError,IndexError):pass
        missing=used-(params.keys()|constants.keys())
        if missing:raise ValueError("依赖未迁移的类属性："+", ".join(sorted(missing)))
        p={k:v for k,v in params.items() if k in used}
        stop=constants.get("stoploss",0)
        stop=abs(float(stop)) if isinstance(stop,(int,float)) and -1<=stop<0 else 0
        warm=constants.get("startup_candle_count",0)
        warm=max(2,min(int(warm),1000)) if isinstance(warm,int) else 2
        lines=[f"    {k} = {v!r}" for k,v in constants.items() if k in used]
        init=["    def __init__(self, params):"]+[f"        self.{k} = _Parameter(params[{k!r}])" for k in p]
        if not p:init.append("        pass")
        logic="class _SourceSignals:\n"+"\n".join(lines+init)+"\n"
        logic+="\n".join("\n".join("    "+l for l in ast.unparse(m).splitlines()) for m in selected)+"\n"
        ps={"weight":0.90,"stop_loss":stop,**p}
        code = (
            "# SPDX-License-Identifier: GPL-3.0-only\n"
            f"# Freqtrade strategy source: {row['sourceUrl']}\n"
            "# Upstream GPL-3.0; original authors retained in the cited source.\n"
            "# QTPyLib subset: Copyright 2016-2018 Ran Aroussi; modified by freqtrade/technical contributors.\n"
            f"# Apache-2.0: {TECH}/blob/{tech_commit}/technical/vendor/qtpylib/indicators.py\n"
            "# Port: causal single-stock daily signal adapter. Not an exchange/ROI/trailing simulator.\n"
            + HELPERS + "\n" + (extra_helpers + "\n" if extra_helpers else "") + helpers_src + "\n" + logic + "\n"
            + f"class {name}(bt.Strategy):\n"
            + f"    params = {ps!r}\n"
            + "    def __init__(self):\n"
            + "        self._bars = []\n"
            + "        self._order = None\n"
            + f"        self._logic = _SourceSignals({{k: getattr(self.p,k) for k in {list(p)!r}}})\n"
            + "    def notify_order(self, order):\n"
            + "        if not order.alive(): self._order = None\n"
            + "    def next(self):\n"
            + "        # Only arrived bars are read; no dataframe contains a future candle.\n"
            + "        self._bars.append((self.data.datetime.date(0),float(self.data.open[0]),float(self.data.high[0]),float(self.data.low[0]),float(self.data.close[0]),float(self.data.volume[0])))\n"
            + f"        if len(self._bars)<{warm} or self._order: return\n"
            + "        frame = pd.DataFrame(self._bars,columns=['date','open','high','low','close','volume'])\n"
            + "        frame['date'] = pd.to_datetime(frame['date'])\n"
            + "        frame = self._logic.populate_indicators(frame,{'pair': self.data._name})\n"
            + f"        frame = self._logic.{e}(frame,{{'pair': self.data._name}})\n"
            + f"        frame = self._logic.{x}(frame,{{'pair': self.data._name}})\n"
            + "        row = frame.iloc[-1]\n"
            + "        enter = row.get('enter_long',row.get('buy',0)) == 1\n"
            + "        exit_ = row.get('exit_long',row.get('sell',0)) == 1\n"
            + "        if self.position and (exit_ or (0 < self.p.stop_loss < 1 and self.data.close[0] <= self.position.price*(1-self.p.stop_loss))):\n"
            + "            self._order=self.close()\n"
            + "        elif not self.position and enter and not exit_:\n"
            + "            self._order=self.order_target_percent(target=max(0,min(1,self.p.weight)))\n"
        )
        header = "\n".join("# "+line.strip("# ") for line in source.splitlines()[:60] if re.search(r"copyright|author:",line,re.I))
        row["code"]=optimize_port(name,(header+"\n" if header else "")+code)
        row["sourceClass"]=cls.name
        return row
    except (ValueError,KeyError,TypeError,SyntaxError,IndexError) as exc:
        row["status"]="excluded";row["reason"]=str(exc)[:300];return row


LEAN_PORTS = {
    "DisplacedMovingAverageRibbon.py": ("延迟均线带排列", "Lean_DisplacedRibbon", """
class Lean_DisplacedRibbon(bt.Strategy):
    params = dict(period=15, count=6, offset=5, weight=0.95)
    def __init__(self):
        if not (1<=self.p.count<=20 and 1<=self.p.offset<=100): raise ValueError('无效均线带参数')
        m=bt.ind.SMA(self.data.close, period=self.p.period)
        self.ribbon=[m(-self.p.offset*(n+1)) for n in range(self.p.count)]
    def next(self):
        vals=[line[0] for line in self.ribbon]
        # Original values run newest-delayed to oldest-delayed.
        if not self.position and all(a>=b for a,b in zip(vals,vals[1:])):
            self.order_target_percent(target=self.p.weight)
        elif self.position and all(a<=b for a,b in zip(vals,vals[1:])):
            self.close()
"""),
    "MACDTrendAlgorithm.py": ("MACD 归一化差值阈值", "Lean_MACDTrend", """
class Lean_MACDTrend(bt.Strategy):
    params=dict(fast=12,slow=26,signal=9,tolerance=0.0025,weight=0.95)
    def __init__(self):
        self.macd=bt.ind.MACD(period_me1=self.p.fast,period_me2=self.p.slow,period_signal=self.p.signal)
        self.fast=bt.ind.EMA(period=self.p.fast)
    def next(self):
        if self.fast[0]==0: return
        delta=(self.macd.macd[0]-self.macd.signal[0])/self.fast[0]
        if not self.position and delta>self.p.tolerance:
            self.order_target_percent(target=self.p.weight)
        elif self.position and delta < -self.p.tolerance:
            self.close()
"""),
    "MovingAverageCrossAlgorithm.py": ("不对称容差 EMA 趋势", "Lean_EMACross", """
class Lean_EMACross(bt.Strategy):
    params=dict(fast=15,slow=30,tolerance=0.00015,weight=0.95)
    def __init__(self):
        self.fast=bt.ind.EMA(period=self.p.fast)
        self.slow=bt.ind.EMA(period=self.p.slow)
    def next(self):
        if not self.position and self.fast[0]>self.slow[0]*(1+self.p.tolerance):
            self.order_target_percent(target=self.p.weight)
        elif self.position and self.fast[0]<self.slow[0]:
            self.close()
"""),
}

def lean_port(root, filename, title, name, code, commit):
    rel="Algorithm.Python/"+filename
    path=root/rel
    if not path.is_file() or "Licensed under the Apache License" not in path.read_text(encoding="utf-8"):
        raise ValueError(f"Unverified LEAN source: {rel}")
    row=entry(LEAN,commit,rel,name,"LEAN · "+title,"Apache-2.0",LEAN_NOTE,"LEAN")
    row["code"]=("# SPDX-License-Identifier: Apache-2.0\n# Copyright 2014 QuantConnect Corporation.\n"
                 f"# Original: {row['sourceUrl']}\n"
                 "# Modified port: use Backtrader daily bars, next-open fills and a cash buffer.\n"
                 "# License: https://www.apache.org/licenses/LICENSE-2.0\n"
                 "import backtrader as bt\n"+code.strip()+"\n")
    return row


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("freqtrade",type=Path);p.add_argument("lean",type=Path);p.add_argument("technical",type=Path)
    p.add_argument("--bubblewrap",type=Path);p.add_argument("--workers",type=int,default=2)
    p.add_argument("--catalog",type=Path,default=ROOT/"tools/web/static/opensource-strategies.json")
    a=p.parse_args()
    check_license(a.freqtrade,"GNU GENERAL PUBLIC LICENSE")
    check_license(a.lean,"Apache License")
    check_license(a.technical,"GNU GENERAL PUBLIC LICENSE") if any((a.technical/x).is_file() and "GNU GENERAL PUBLIC LICENSE" in (a.technical/x).read_text(encoding="utf-8") for x in ("LICENSE","COPYING")) else None
    ft,lean,tech=sha(a.freqtrade),sha(a.lean),sha(a.technical)
    # Verify the copied QTPyLib subset's own license in the pinned source.
    q=a.technical/"technical/vendor/qtpylib/indicators.py"
    if not q.is_file() or "Licensed under the Apache License" not in q.read_text(encoding="utf-8"):
        raise ValueError("Cannot verify QTPyLib component license")
    data=json.loads(a.catalog.read_text(encoding="utf-8"))
    base=[r for r in data["entries"] if r.get("framework","Backtrader")=="Backtrader"]
    for row in base:row["framework"]="Backtrader"
    candidates=[ft_port(a.freqtrade,rel,title,ft,tech) for rel,title in CANDIDATES.items()]
    candidates += [lean_port(a.lean,fn,title,name,code,lean) for fn,(title,name,code) in LEAN_PORTS.items()]
    import studio
    if a.bubblewrap:studio.BWRAP=a.bubblewrap.resolve()
    if not studio.available() or "--disable-userns" not in subprocess.check_output([str(studio.BWRAP),"--help"],text=True):
        raise SystemExit("No safe studio runtime; aborting without modifying catalog.")
    rows=[]
    with ThreadPoolExecutor(max_workers=max(1,min(a.workers,4))) as pool:
        for i,row in enumerate(pool.map(validate,candidates),1):
            print(f"[{i}/{len(candidates)}] {row['status']} {row['entry']} {row.get('fills','')} {row['reason'][:150]}",flush=True);rows.append(row)
    entries=base+rows
    if len({r["id"] for r in entries})!=len(entries):raise RuntimeError("Duplicate catalog IDs")
    counts=Counter(r["status"] for r in entries)
    data["entries"]=entries
    data["sources"]=[data["source"],dict(repository=FT,commit=ft,license="GPL-3.0-only"),
                     dict(repository=LEAN,commit=lean,license="Apache-2.0"),
                     dict(repository=TECH,commit=tech,license="Apache-2.0 (vendored QTPyLib subset)")]
    data["summary"]=dict(total=len(entries),validated=counts["validated"],noTrades=counts["no_trades"],excluded=counts["excluded"])
    a.catalog.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(data["summary"],ensure_ascii=False),flush=True)


if __name__=="__main__":main()
