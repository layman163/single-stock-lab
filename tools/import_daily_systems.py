"""Static inventory and deterministic single-stream adaptations. Never import either tree."""

import argparse
import ast
import json
import subprocess
from collections import Counter
from functools import lru_cache
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_user_rules import digest, entry, sha

PROJECTS = {
    "Essa-Shakeel": (
        "quant-100",
        "867232b637896097fc461e934878fdc563b70cf4",
        "866e43383549613d785d745141388838d8c610fbac3701e437a7311bc1eee00c",
        "Essa Shakeel",
        "MIT",
    ),
    "MiniBtMaster": (
        "minibt",
        "fa765e1c89568f8dba9747487265f73bd2c75dce",
        "27b94531a62c735402989953e6c3e7789f6bb66a048e6f988ee5d06df1588d40",
        "owen9527 and minibt contributors",
        "Apache-2.0",
    ),
}
SYSTEM = "minibt/tradingsymtem/tradingsystem.py"
BASE = "minibt/tradingsymtem/base.py"


def files(root, owner):
    _, rev, lic, _, _ = PROJECTS[owner]

    @lru_cache(None)
    def read(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", rev + ":" + path]
        )

    if sha(root) != rev or digest(read("LICENSE")) != lic:
        raise ValueError("Unexpected revision/license")
    if (
        owner == "MiniBtMaster"
        and digest(read("NOTICE"))
        != "f668419fd6ccb0e94c2f1940d30f62178e386e435b0904d1ebe2197b1958e1f2"
    ):
        raise ValueError("Unexpected NOTICE")
    return read


def paths(root):
    rev = PROJECTS["Essa-Shakeel"][1]
    names = subprocess.check_output(
        ["git", "-C", str(root), "ls-tree", "-r", "--name-only", rev, "strategies"], text=True
    )
    return {
        int(p[12:15]): p
        for p in names.splitlines()
        if p.startswith("strategies/s") and p[12:15].isdigit()
    }


RSI = """if i:
    diff=c-C[-2]
    gain=max(0,diff)
    loss=max(0,-diff)
    s.gain=(s.gain+gain)/2 if i>1 else gain
    s.loss=(s.loss+loss)/2 if i>1 else loss
r=100*s.gain/(s.gain+s.loss) if i>=2 and s.gain+s.loss else float('nan')
"""
WEEK = """week=day.isocalendar()[:2]
change=i and week!=s.week
s.week=week
"""


def atr(n):
    return f"""if i:
    tr=max(h,C[-2])-min(l,C[-2])
    s.atr=((1-1/{n})*s.atr+tr/{n}) if i>1 else tr
"""


QR = {
    5: (
        "年线双侧缓冲",
        "收盘突破 SMA200 的 101% 入，跌破 99% 出。",
        "enter=c>1.01*ma\nleave=c<0.99*ma",
    ),
    31: (
        "趋势内极短超卖",
        "站上 SMA200 且 RSI2 低于10入，站上 SMA5 出。",
        RSI
        + """enter=c>ma and r<10
leave=i>=4 and c>sum(C[-5:])/5""",
    ),
    32: (
        "两日强弱累计",
        "站上 SMA200 且两日 RSI2 之和低于35入，RSI2 高于65出。",
        RSI
        + """enter=c>ma and r+s.prev<35
leave=r>65
s.prev=r""",
    ),
    33: (
        "日内收盘位置",
        "收盘在振幅下两成入、上两成出，平盘位置取中点。",
        """ibs=(c-l)/(h-l) if h>l else 0.5
enter=ibs<.2
leave=ibs>.8""",
    ),
    35: (
        "上升趋势三连跌",
        "年线上三连跌入，收涨出。",
        "enter=c>ma and C[-4]>C[-3]>C[-2]>c\nleave=i and c>C[-2]",
    ),
    64: (
        "每周首日下跌反转",
        "每周首个观测日收跌则持有一根。",
        WEEK + "return int(bool(change and c<C[-2]))",
    ),
    80: (
        "双向收盘通道",
        "收盘突破前20日极值开同向，反穿前10日极值平该方向。",
        """if i>=20:
    s.up=(s.up or c>max(C[-21:-1])) and c>=min(C[-11:-1])
    s.down=(s.down or c<min(C[-21:-1])) and c<=max(C[-11:-1])
return (s.up-s.down)/9""",
    ),
    83: (
        "波幅通道上破",
        "上破 EMA20 加两倍 Wilder ATR20 入，跌破中线出。",
        atr(20)
        + """s.mid=c if not i else (19*s.mid+2*c)/21
enter=i>=20 and c>s.mid+2*s.atr
leave=i>=19 and c<s.mid""",
    ),
    84: (
        "收盘吊灯退出",
        "突破前50日最高收盘入，收盘低于持有期最高价减3倍 ATR22 出。",
        atr(22)
        + """enter=i>=50 and c>max(C[-51:-1])
s.peak=max(s.peak,h) if s.active else h
leave=i>=50 and c<s.peak-3*s.atr""",
    ),
    85: (
        "窄幅顺势五日",
        "振幅为近7日最小且收盘高于 SMA200 和当日中点，含触发日在内五日权重为一。",
        """if c>ma and c>(h+l)/2 and h-l==min(a-b for a,b in zip(H[-7:],L[-7:])):
    s.until=i+5
return int(i<s.until)""",
    ),
    86: (
        "平滑区间位置配重",
        "160日收盘偏离区间中点除以全距，EMA40 两倍截断至正负一。",
        """if i>=159:
    hi=max(C[-160:])
    lo=min(C[-160:])
    s.decay*=39/41
    if hi>lo:
        x=(c-(hi+lo)/2)/(hi-lo)
        s.f=x if not s.valid else (s.f*s.decay+2*x/41)/(s.decay+2/41)
        s.valid+=1
        s.decay=1
return min(1,max(-1,2*s.f))/9 if s.valid>=40 else 0""",
    ),
    87: (
        "前周区间突破",
        "收盘超过上一观测周最高入，跌破其最低出。",
        WEEK
        + """if change:
    s.top,s.bottom=s.hi,s.lo
s.hi=h if change or not i else max(h,s.hi)
s.lo=l if change or not i else min(l,s.lo)
enter=c>s.top
leave=c<s.bottom""",
    ),
}
BAND = """if i<19:
    return 0
avg=sum(C[-20:])/20
sd=(sum((x-avg)**2 for x in C[-20:])/20)**.5
"""
CANDLE = """if not i:
    return 0
rising=i>=8 and c>sum(C[-9:])/9
"""
MR = {
    "engulfing_signal": (
        "顺势吞没",
        "实体吞没反色前烛，按收盘高于 SMA9 做多，否则做空。",
        CANDLE
        + """return 1 if rising and c>o and C[-2]<O[-2]<=c and o<=C[-2] else -1 if not rising and c<o and C[-2]>O[-2]>=c and o>=C[-2] else 0""",
    ),
    "doji_reversal": (
        "小实体方向",
        "实体不超过振幅10%，阳线高于 SMA9 看多，阴线未高于均线看空。",
        CANDLE
        + """if abs(c-o)>.1*(h-l):
    return 0
return 1 if rising and c>o else -1 if not rising and c<o else 0""",
    ),
    "roc_cycle": ("变动率过零", "十日变动率转正或转负。", "gap=c-C[-11] if i>=10 else 0"),
    "cci_zero": (
        "收盘顺势过零",
        "按 vector-ta 收盘 CCI20 符号穿零。",
        "gap=c-sum(C[-20:])/20 if i>=19 else 0",
    ),
    "willr_reversal": (
        "威廉反转",
        "威廉14低于 -80 看多，高于 -20 看空。",
        """if i<13:
    return 0
hi=max(H[-14:])
lo=min(L[-14:])
w=-100*(hi-c)/(hi-lo) if hi>lo else 0
return 1 if w< -80 else -1 if w> -20 else 0""",
    ),
    "bbands_break": (
        "双向波带突破",
        "突破20日均值上下两倍总体标准差，顺势。",
        BAND + "return 1 if c>avg+2*sd else -1 if c<avg-2*sd else 0",
    ),
    "zscore_band": (
        "双向标准分反转",
        "20日总体标准分低于 -2 做多，高于2做空。",
        BAND + "return -1 if c>avg+2*sd else 1 if c<avg-2*sd else 0",
    ),
    "atr_rising": (
        "真实波幅方向",
        "ATR14 扩张看多，收缩看空。",
        """tr=max(h,C[-2])-min(l,C[-2]) if i else h-l
if i<14:
    s.atr+=tr/14
    return 0
old=s.atr
s.atr=(13*old+tr)/14
return 1 if s.atr>old else -1 if s.atr<old else 0""",
    ),
    "obv_trend": (
        "能量潮越线",
        "按涨跌累计成交量穿越其20日均线。",
        """if i:
    s.flow+=v if c>C[-2] else -v if c<C[-2] else 0
s.vols.append(s.flow)
gap=s.flow-sum(s.vols[-20:])/20 if i>=19 else 0""",
    ),
    "mfi_reversal": (
        "资金流反转",
        "典型价资金流指数14低于20看多，高于80看空。",
        """x=(h+l+c)/3
s.vols.append(0 if not i or x==s.prev else v*x if x>s.prev else -v*x)
s.prev=x
if i<14:
    return 0
pos=sum(max(y,0) for y in s.vols[-14:])
total=sum(abs(y) for y in s.vols[-14:])
return 1 if pos<.2*total else -1 if pos>.8*total else 0""",
    ),
    "dpo_turn": (
        "去趋势转向",
        "前11根收盘相对当前 SMA20 的差值穿零。",
        "gap=C[-12]-sum(C[-20:])/20 if i>=19 else 0",
    ),
    "aroon_trend": (
        "阿隆双线",
        "按原 lines=(1,0) 比较25日阿隆下线穿越上线，上穿多、下穿空。",
        """gap=0
if i>=25:
    gap=H[:-27:-1].index(max(H[-26:]))-L[:-27:-1].index(min(L[-26:]))""",
    ),
    "stoch_cross": (
        "随机双线交叉",
        "14日随机值平滑3日，再取3日均值，两线相交。",
        """if i<13:
    return 0
hi=max(H[-14:])
lo=min(L[-14:])
s.vols.append(100*(c-lo)/(hi-lo) if hi>lo else 0)
s.slow.append(sum(s.vols[-3:])/3)
gap=s.slow[-1]-sum(s.slow[-3:])/3 if i>=17 else 0""",
    ),
}


# The original programs are retained for audit probes, never published as variants.
NEAR = {31, "cci_zero", "stoch_cross"}


# The pinned vector-ta backend uses separate DI (13 changes) and ADX
# (14 changes) seeds. The common positive TR divisor cancels in comparisons.
EXTENDED = {
    "adx_trend": (
        "方向强度过滤反手",
        "ADX14 超过20才按正负DI的相对大小设定多空，强度回落保持。",
        """if not i:
    s.plus=s.minus=s.p=s.m=s.strength=0
    return 0
u=h-H[-2]
d=L[-2]-l
pos=u if u>max(d,0) else 0
neg=d if d>max(u,0) else 0
decay=1-1/14
s.plus=s.plus*(decay if i>=14 else 1)+pos
s.minus=s.minus*(decay if i>=14 else 1)+neg
s.p=s.p*(decay if i>14 else 1)+pos
s.m=s.m*(decay if i>14 else 1)+neg
if i<14:
    return 0
dx=100*abs(s.p-s.m)/(s.p+s.m) if s.p+s.m else 0
s.strength=s.strength*(decay if i>27 else 1)+dx/14
if i<27 or s.strength<=20:
    return 0
return 1 if s.plus>s.minus else -1 if s.plus<s.minus else 0""",
    ),
    "trix_signal": (
        "三重对数动量穿均线",
        "对数收盘的三重十日指数平滑差分穿越自身十日均线，按原代码使用length而非signal。",
        """import math
if not i:
    s.stages=[0,0,0]
x=math.log(c)
for k in range(3):
    age=i-9*k
    old=s.stages[k]
    s.stages[k]=old+x/10 if age<10 else old+(x-old)*2/11
    if age<9:
        return 0
    x=s.stages[k]
if i<28:
    return 0
s.vols.append((x-old)*10000)
gap=s.vols[-1]-sum(s.vols[-10:])/10 if i>=37 else 0""",
    ),
    "kama_trend": (
        "考夫曼穿越反手",
        "十日效率比调节平滑速度，收盘上穿做多，下穿做空，触线后重新判断穿越。",
        """if i<10:
    return 0
if i==10:
    s.avg=c
    return 0
distance=sum(abs(x-y) for x,y in zip(C[-10:],C[-11:-1]))
eff=abs(c-C[-11])/distance if distance else 0
s.avg+=(c-s.avg)*(2/31+eff*(2/3-2/31))**2
gap=c-s.avg""",
    ),
    "supertrend_follow": (
        "超级趋势线斜率",
        "十期ATR三倍递推通道，趋势线数值抬升做多、回落做空，持平不动。不是按趋势颜色交易。",
        """tr=max(h,C[-2])-min(l,C[-2]) if i else h-l
s.atr=s.atr+tr/10 if i<10 else s.atr+(tr-s.atr)/10
if i<9:
    return 0
upper=(h+l)/2+3*s.atr
lower=(h+l)/2-3*s.atr
if i==9:
    s.top,s.bottom=upper,lower
    s.upper=c<=upper
    s.prev=upper if s.upper else lower
    return 0
s.top=min(s.top,upper) if C[-2]<=s.top else upper
s.bottom=max(s.bottom,lower) if C[-2]>=s.bottom else lower
s.upper=c<=s.top if s.upper else c<s.bottom
line=s.top if s.upper else s.bottom
change=line-s.prev
s.prev=line
return 1 if change>0 else -1 if change<0 else 0""",
    ),
    "keltner_break": (
        "肯特纳收盘双向突破",
        "收盘超出EMA20上下两倍ATR20的通道即持有相应方向，回到通道内保持。",
        """tr=max(h,C[-2])-min(l,C[-2]) if i else h-l
s.atr=s.atr+tr/20 if i<20 else s.atr+(tr-s.atr)/20
if i<19:
    return 0
s.avg=sum(C)/20 if i==19 else s.avg+(c-s.avg)*2/21
return 1 if c>s.avg+2*s.atr else -1 if c<s.avg-2*s.atr else 0""",
    ),
}
MR.update(EXTENDED)
VECTOR_NOTICE = """VectorTA
Copyright (c) 2024-2026 VectorAlpha

This product includes software developed by VectorAlpha as the VectorTA project.
Project homepage: https://vectoralpha.dev/projects/ta
Repository: https://github.com/VectorAlpha-dev/VectorTA

Licensed under the Apache License, Version 2.0.
Daily Python adaptation of vector-ta v0.2.8 (bc3d292bdd8cdd00b44443a0a31a95f4826ac409)."""


def signal(key, step):
    if key in (5, 31, 32, 35, 85):
        step = "ma=sum(C[-200:])/200 if i>=199 else float('nan')\n" + step
    if "enter=" in step:
        step += "\ns.active=(s.active or enter) and not leave\nreturn int(s.active)"
    if "gap=" in step:
        step += """
side=1 if gap>0 else -1 if gap<0 else 0
signal=side if side!=s.side else 0
s.side=side
return signal"""
    return f"""class DailySignal:
    def __init__(s):
        s.C,s.H,s.L,s.O,s.vols,s.slow=[],[],[],[],[],[]
        s.active=s.up=s.down=False
        s.side=s.until=s.flow=s.atr=s.valid=s.decay=0
        s.top=s.bottom=s.prev=float('nan')

    def step(s,day,o,h,l,c,v):
        C,H,L,O=s.C,s.H,s.L,s.O
        i=len(C)
        C.append(c)
        H.append(h)
        L.append(l)
        O.append(o)
{indent(step, "        ")}
"""


def inventory(root, owner, read):
    if owner == "MiniBtMaster":
        table = ast.literal_eval(
            next(
                a.value
                for a in ast.parse(read(SYSTEM)).body
                if isinstance(a, ast.AnnAssign) and a.target.id == "SYSTEMS"
            )
        )
        for recipes in table.values():
            for key, s in recipes.items():
                shape = json.dumps(
                    {k: v for k, v in s.items() if k not in ("title", "params")}, sort_keys=True
                )
                if key in MR:
                    reason = "port"
                elif key in ("donchian_break", "vwap_cross", "donchian_sr"):
                    reason = "inactive"
                elif key in (
                    "roc_momentum",
                    "zscore_reversal",
                    "bbands_sr",
                    "ma_cross",
                    "ema_trend",
                    "macd_cross",
                    "rsi_reversal",
                    "apo_momentum",
                ):
                    reason = "duplicate_or_common"
                else:
                    reason = "backend_review"
                yield key, SYSTEM, shape, reason
    else:
        for key, path in sorted(paths(root).items()):
            tree = next(
                x
                for x in ast.parse(read(path)).body
                if isinstance(x, ast.FunctionDef) and x.name == "signal"
            )
            for x in ast.walk(tree):
                if isinstance(x, ast.Constant) and isinstance(x.value, (float, int)):
                    x.value = 0
            if key in QR:
                reason = "port"
            elif key in (3, 7, 34, 79, 82):
                reason = "duplicate_or_common"
            elif key in (1, 61, 62, 63, 65, 66, 69, 97):
                reason = "calendar_review"
            elif key in (8, 41, 44, 81, 89, 98, 100):
                reason = "weight_or_blend_review"
            else:
                reason = "portfolio_or_external"
            yield key, path, ast.dump(tree), reason


def collect(root, owner, scan=None):
    repo, rev, _, author, license = PROJECTS[owner]
    read = files(root, owner)
    mini = owner == "MiniBtMaster"
    extra = ("NOTICE", BASE, "pyproject.toml") if mini else ("strategies/lib.py", "engine.py")
    notice = indent(
        read("NOTICE" if mini else "LICENSE").decode().split("Third-party notices")[0].strip(), "# "
    )
    rows = []
    seen = set()
    for key, path, shape, reason in inventory(root, owner, read):
        source = digest(read(path))
        fp = digest(shape.encode())
        if key in NEAR:
            reason = "near_existing"
        if scan is not None:
            scan.append(
                {
                    "repo": repo,
                    "revision": rev,
                    "key": key,
                    "path": path,
                    "source": source,
                    "shape": fp,
                    "review": reason,
                }
            )
        if reason != "port":
            continue
        if fp in seen:
            raise ValueError("Review duplicate recipe")
        seen.add(fp)
        title, note, step = (MR if mini else QR)[key]
        name = "MiniBT_" + key if mini else f"Quant100_{key:03d}"
        if mini:
            note += f" 原配方 {key} 仅给多空信号，按 vector-ta 0.2.8 口径，平台目标正负一股，无信号保持。"
            sizing = "if w:\n    self.order_target_size(target=w)"
        else:
            if key in (80, 86):
                note += " 仅取九资产中独立一列，保留 1/9 系数，按本账户净值每日折整股，不复现组合。"
                sizing = "self.order_target_size(target=int(self.broker.getvalue()*w/c))"
            else:
                note += " 原0/1权重，按收盘现金全额折整股，满仓可能拒单，目标未变则重试。"
                sizing = """if w and not self.position:
    self.buy(size=int(self.broker.getcash()/c))
elif not w and self.position:
    self.close()"""
        row = entry(
            f"https://github.com/{owner}/{repo}",
            rev,
            path,
            name,
            repo + " · " + title,
            license,
            note + " 日线收盘判断，下一开盘按工作台费用执行，不复现原账户、现金利息或收益。",
            repo,
        )
        logic = signal(key, step)
        body = (
            logic
            + f"""
class {name}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        d=self.data
        c=d.close[0]
        w=self.rule.step(d.datetime.date(0),d.open[0],d.high[0],d.low[0],c,d.volume[0])
{indent(sizing, "        ")}
"""
        )
        credit = notice
        if key in EXTENDED:
            credit += "\n" + indent(VECTOR_NOTICE, "# ")
        row.update(
            author=author,
            sourceSha256=source,
            sourceFiles={p: digest(read(p)) for p in ("LICENSE", *extra)},
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: {license}
# Source: {row["sourceUrl"]}
# Author: {author}. Modified for Single Stock Lab: daily signal and next-open sizing.
{credit}
import backtrader as bt

{body}""",
        )
        rows.append(row)
    return {"entries": rows}


def importer(owner):
    repo, rev, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=rev,
        collect=lambda root: collect(root, owner),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs=2, type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    a = parser.parse_args()
    scan = []
    rows = [
        row
        for owner, root in zip(PROJECTS, a.roots)
        for row in collect(root, owner, scan)["entries"]
    ]
    print(len(scan), Counter(r["review"] for r in scan))
    a.inventory.write_text(json.dumps(scan, indent=2))
    a.output.write_text(json.dumps({"entries": rows}, ensure_ascii=False))
