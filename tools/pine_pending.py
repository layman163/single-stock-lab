"""Hand-reviewed daily orders for two exact MPL blobs. No upstream execution."""

import hashlib

from pine_subset import require

PENDING = {
    "移动平均趋势跟踪策略Moving-Average-Trend-Tracking-Strategy.md": (
        "DirectionalStop",
        "六日正向DI上穿做多一股，持仓确认后以前一日高点的97%单向提高止损。低于止损时次日开盘退出，未触及时挂真实止损单",
    ),
    "基于MFI指标的金融资产超卖区域退出及信号平均系统-Financial-Asset-MFI-Based-Oversold-Zone-Exit-and-Signal-Averaging-System.md": (
        "MFIRecoveryLimit",
        "资金流指数脱离超卖后按收盘价的99.9%限价买一股，含信号日计五根撤单。确认持仓后以最近信号限价为基准挂±1%互斥单，跳空按开盘优先，区间内双触先止损",
    ),
}
PIN = {
    "DirectionalStop": (
        "beeacca9092ab772b79a15d573ef318d224b95c5712f17c12230b489634612a4",
        "jrregencia",
    ),
    "MFIRecoveryLimit": (
        "9f6fb6c48e01c42719e94892fcc81ecc87d890ba49516012d545c320d04f863b",
        "traderhub",
    ),
}

# SPDX-License-Identifier: MPL-2.0
# This source code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
# 1.0 - 240202 @caddjax
# © jrregencia
DIRECTIONAL = """import backtrader as bt

class Adapter(bt.Strategy):
    def __init__(self):
        self.posdm = self.negdm = self.level = 0
        self.last = None
        self.guard = None

    def next(self):
        if len(self)<2:
            return
        d=self.data
        up=d.high[0]-d.high[-1]
        down=d.low[-1]-d.low[0]
        # Both DIs have the same positive Wilder true-range divisor.
        # Store the numerators scaled by six, seeding with six deltas.
        decay=1 if len(self)<=7 else 5/6
        self.posdm=self.posdm*decay+(up if up>down and up>0 else 0)
        self.negdm=self.negdm*decay+(down if down>up and down>0 else 0)
        if len(self)<7:
            return
        positive=self.posdm>self.negdm
        if not self.position:
            self.level=0
            if positive and self.last is False:
                self.buy(size=1)
        else:
            level=max(self.level,d.high[-1]*0.97)
            if level>self.level:
                if self.guard and self.guard.alive():
                    self.cancel(self.guard)
                self.level=level
                if level>=d.close[0]:
                    self.guard=self.sell(size=1)
                else:
                    self.guard=self.sell(size=1,exectype=bt.Order.Stop,price=level)
        self.last=positive
"""

# This Pine Script™ code is subject to the terms of the Mozilla Public License 2.0 at https://mozilla.org/MPL/2.0/
# © traderhub
RECOVERY = """import backtrader as bt

class Adapter(bt.Strategy):
    def __init__(self):
        self.oversold=False
        self.pending=self.guard=self.anchor=self.placed=self.protected=None

    def next(self):
        d=self.data
        if len(self)<15:
            return
        pos=neg=0
        for i in range(-13,1):
            flow=d.volume[i]*d.close[i]
            if d.close[i]>d.close[i-1]:
                pos+=flow
            elif d.close[i]<d.close[i-1]:
                neg+=flow
        if pos+neg:
            mfi=100*pos/(pos+neg)
            if mfi<20:
                self.oversold=True
            if self.oversold and mfi>20:
                self.oversold=False
                self.anchor=d.close[0]*0.999
                self.placed=len(self)
                if not self.position:
                    if self.pending and self.pending.alive():
                        self.cancel(self.pending)
                    self.pending=self.buy(size=1,exectype=bt.Order.Limit,price=self.anchor)
        if not self.position:
            self.protected=None
            if self.placed is not None and len(self)-self.placed+1>=5:
                if self.pending and self.pending.alive():
                    self.cancel(self.pending)
                self.placed=None
        elif self.protected!=self.anchor:
            if self.guard and self.guard.alive():
                self.cancel(self.guard)
            self.protected=self.anchor
            loss=self.anchor*0.99
            if loss>=d.close[0]:
                self.guard=self.sell(size=1)
            else:
                self.guard=self.sell(size=1,exectype=bt.Order.Stop,price=loss)
                self.sell(size=1,exectype=bt.Order.Limit,price=self.anchor*1.01,oco=self.guard)
"""


def pending(source, row):
    name = PENDING[row["path"]][0]
    sha, author = PIN[name]
    require(row["sourceSha256"] == sha and "// © " + author in source, "Unknown order source")
    notices = [
        l[2:].strip()
        for l in source.splitlines()
        if l.startswith("//") and any(x in l for x in ("Mozilla Public License", "©", "@caddjax"))
    ]
    require("https://mozilla.org/MPL/2.0/" in notices[0], "Missing MPL")
    header = [
        "SPDX-License-Identifier: MPL-2.0",
        *notices,
        "Source: " + row["sourceUrl"],
        "Modified for StockLab daily execution. See docs/licenses/MPL-2.0.txt.",
    ]
    code = DIRECTIONAL if name == "DirectionalStop" else RECOVERY
    row.update(
        code="".join("# " + line + "\n" for line in header) + code.replace("Adapter", row["entry"]),
        fingerprint=hashlib.sha256(code.encode()).hexdigest(),
    )
    row["note"] += "日线收盘更新订单，下一交易日起撮合，使用工作台费用。"
    return row
