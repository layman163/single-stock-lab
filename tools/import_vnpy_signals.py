"""Prepare reviewed single-series vn.py daily ports without loading upstream code."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from textwrap import indent

from import_community_catalog import entry, sha

REPO = "https://github.com/vnpy/vnpy_ctastrategy"
COMMIT = "da83e29f765fafd919ebb84f66c04614586d0d61"
TURTLE = """
        size = self.position.size
        if not size:
            self.up,self.down = max(high[-20:]),min(low[-20:])
            self.atr = talib.ATR(high,low,close,20)[-1]
        for direction in (1,-1):
            if size*direction < 0:
                continue
            base = self.up if direction>0 else self.down
            submit = self.buy if direction>0 else self.sell
            for unit in range(abs(int(size)),4):
                level = base + direction * unit * self.atr * .5
                self.pending.append(submit(size=1,price=level,exectype=bt.Order.Stop))
        if size:
            stop = (max(self.last_buy-2*self.atr,min(low[-10:])) if size>0
                    else min(self.last_sell+2*self.atr,max(high[-10:])))
            self.pending.append(self.close(price=stop,exectype=bt.Order.Stop))

    def notify_order(self,order):
        if order.status==order.Completed:
            if order.isbuy():
                self.last_buy = order.executed.price
            else:
                self.last_sell = order.executed.price
"""

PORTS = {
    "turtle_signal": ("TurtleSignalStrategy", TURTLE),
    "atr_rsi": (
        "AtrRsiStrategy",
        """
atr = talib.ATR(high,low,close,22)
rsi = talib.RSI(close,5)[-1]
if atr[-1] > atr[-10:].mean():
    if rsi > 66:
        self.pending.append(self.buy(price=close[-1]+5, exectype=bt.Order.Limit, size=1))
    elif rsi < 34:
        self.pending.append(self.sell(price=close[-1]-5, exectype=bt.Order.Limit, size=1))
""",
    ),
    "boll_channel": (
        "BollChannelStrategy",
        """
upper, _, lower = talib.BBANDS(close,18,3.4,3.4)
cci = talib.CCI(high,low,close,10)[-1]
if cci > 0:
    self.pending.append(self.buy(price=upper[-1], exectype=bt.Order.Stop, size=1))
elif cci < 0:
    self.pending.append(self.sell(price=lower[-1], exectype=bt.Order.Stop, size=1))
""",
    ),
    "king_keltner": (
        "KingKeltnerStrategy",
        """
mid = talib.SMA(close,11)[-1]
width = talib.ATR(high,low,close,11)[-1] * 1.6
buy = self.buy(price=mid+width, exectype=bt.Order.Stop, size=1)
sell = self.sell(price=mid-width, exectype=bt.Order.Stop, size=1, oco=buy)
self.pending.extend([buy,sell])
""",
    ),
}


def collect(root):
    if sha(root) != COMMIT:
        raise ValueError("Unexpected vn.py revision")
    license_text = subprocess.check_output(
        ["git", "-C", str(root), "show", COMMIT + ":LICENSE"]
    ).decode()
    if "The MIT License" not in license_text:
        raise ValueError("Missing license")
    notice = "\n".join(("# " + line).rstrip() for line in license_text.splitlines())
    rows = []
    for stem, (cls, logic) in PORTS.items():
        rel = f"vnpy_ctastrategy/strategies/{stem}_strategy.py"
        source = subprocess.check_output(
            ["git", "-C", str(root), "show", COMMIT + ":" + rel]
        ).decode()
        if "class " + cls + "(" not in source:
            raise ValueError(rel)
        name = "VN_" + cls
        row = entry(
            REPO,
            COMMIT,
            rel,
            name,
            "vn.py · " + cls,
            "MIT",
            "按原始信号移植为单股日线，使用最近 100 根日线、每次一股、逐日撤单重挂。"
            "按 Backtrader 成交规则及工作台费用计算，非原框架逐笔撮合。",
            "vn.py",
        )
        stop = "self.top * 0.992 if long else self.bottom * 1.008"
        if stem == "boll_channel":
            stop = "(self.top if long else self.bottom) - (1 if long else -1) * 5.2 * talib.ATR(high, low, close, 30)[-1]"
        code = f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Daily Backtrader adaptation. Original author: 用Python的交易员
{notice}
import backtrader as bt
import numpy as np
import talib

class {name}(bt.Strategy):
    def __init__(self):
        self.pending = []

    def next(self):
        if len(self) < 100:
            return
        for order in self.pending:
            if order.alive():
                self.cancel(order)
        self.pending = []
        high, low, close = (np.array(line.get(size=100)) for line in
                            (self.data.high, self.data.low, self.data.close))
        if not self.position:
            self.top, self.bottom = high[-1], low[-1]
{indent(logic.strip(), "            ")}
        else:
            long = self.position.size > 0
            self.top = max(self.top, high[-1])
            self.bottom = min(self.bottom, low[-1])
            stop = {stop}
            self.pending.append(self.close(price=stop, exectype=bt.Order.Stop))
"""
        if stem == "turtle_signal":
            code = code.split("        if not self.position:")[0] + TURTLE
            row["sourceSha256"] = hashlib.sha256(source.encode()).hexdigest()
            row["note"] += (
                " 空仓更新20根通道与ATR。双向每半个ATR分四级加仓，按最近成交价两倍ATR与10根反侧通道取较紧止损。同日多单触发顺序由Backtrader决定。"
            )
        row.update(code=code, fingerprint=hashlib.sha256(logic.encode()).hexdigest())
        rows.append(row)
    return dict(entries=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(collect(args.source), ensure_ascii=False), encoding="utf8")
