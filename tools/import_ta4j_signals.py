"""Prepare explicitly MIT-marked ta4j rules. Read immutable Git blobs only."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from textwrap import indent

from import_community_catalog import entry, sha

REPO = "https://github.com/ta4j/ta4j"
COMMIT = "12621a2e4e9b2f962ab4ebc4c0dde233068c0e1f"
PREFIX = "ta4j-examples/src/main/java/ta4jexamples/strategies/"
NOTICE = """MIT License
Attribution: ta4j contributors (see AUTHORS at the pinned revision).

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""

RULES = {
    "CCICorrectionStrategy": (
        "200根CCI高于100且5根CCI低于-100买入，反向条件平仓。前5根不交易，均值与平均绝对偏差使用已有窗口。",
        "self.prices = []",
        """
d = self.data
self.prices = (self.prices+[(d.high[0]+d.low[0]+d.close[0])/3])[-200:]
if len(self)<=5:
    return
def cci(xs):
    mean = sum(xs)/len(xs)
    deviation = sum(abs(x-mean) for x in xs)/len(xs)
    return (xs[-1]-mean)/(.015*deviation) if deviation else 0
slow,fast = cci(self.prices),cci(self.prices[-5:])
enter = slow>100 and fast< -100
leave = slow< -100 and fast>100
""",
    ),
    "ADXStrategy": (
        "ADX高于20时，正DI上穿负DI且收盘高于50根均线买入，下穿且低于均线平仓。按源码Wilder均值预热。",
        """
self.plus = self.minus = self.adx = None
self.previous = None
""",
        """
d = self.data
i = len(self)-1
if i<14:
    return
up,down = d.high[0]-d.high[-1], d.low[-1]-d.low[0]
p = up if up>max(0,down) else 0
m = down if down>max(0,up) else 0
if self.plus is None:
    self.plus,self.minus = p,m
else:
    self.plus += (p-self.plus)/14
    self.minus += (m-self.minus)/14
# The same positive ATR divides both DM values and cancels in DX and ordering.
total = self.plus+self.minus
delta = self.plus-self.minus
dx = 100*abs(delta)/total if total else 0
self.adx = dx if self.adx is None else self.adx+(dx-self.adx)/14
if i<15:
    return
prev = self.previous
if delta:
    self.previous = delta
if prev is None or self.adx<=20:
    return
xs = d.close.get(size=min(len(self),50))
avg = sum(xs)/len(xs)
enter = prev<0<delta and d.close[0]>avg
leave = prev>0>delta and d.close[0]<avg
""",
    ),
    "MovingMomentumStrategy": (
        "9根EMA高于26根EMA、14根随机指标K下穿20且MACD高于18根信号线买入。反向且K上穿80时退出。",
        """
self.fast = self.slow = self.signal = None
self.k20 = self.k80 = None
""",
        """
d = self.data
i = len(self)-1
c = d.close[0]
if i>=9:
    self.fast = c if self.fast is None else self.fast+2*(c-self.fast)/10
if i>=26:
    self.slow = c if self.slow is None else self.slow+2*(c-self.slow)/27
    macd = self.fast-self.slow
    self.signal = macd if self.signal is None else self.signal+2*(macd-self.signal)/19
if i<13:
    return
hi,lo = max(d.high.get(size=14)),min(d.low.get(size=14))
if hi==lo:
    self.k20 = self.k80 = None
    return
k = 100*(c-lo)/(hi-lo)
below = self.k20 is not None and self.k20>20>k
above = self.k80 is not None and self.k80<80<k
if k!=20:
    self.k20 = k
if k!=80:
    self.k80 = k
if self.signal is None:
    return
enter = self.fast>self.slow and below and macd>self.signal
leave = self.fast<self.slow and above and macd<self.signal
""",
    ),
}


def collect(root):
    if sha(root) != COMMIT:
        raise ValueError("Unexpected ta4j revision")

    def read(rel):
        return subprocess.check_output(
            ["git", "-C", str(root), "show", COMMIT + ":" + rel]
        ).decode()

    if "All source code is under the MIT license." not in read("pom.xml"):
        raise ValueError("Unexpected project license")
    rows = []
    for cls, (mapping, init, step) in RULES.items():
        path = PREFIX + cls + ".java"
        source = read(path)
        if (
            not source.startswith("/*\n * SPDX-License-Identifier: MIT\n */")
            or "copyright" in source.lower()
        ):
            raise ValueError(path)
        name = "TA4J_" + cls
        row = entry(
            REPO,
            COMMIT,
            path,
            name,
            "ta4j · " + cls,
            "MIT",
            mapping + " 单股日线，每笔一股，下一开盘按工作台费率成交。采用浮点计算。",
            "ta4j",
        )
        code = f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Python daily port of the original long-only rules.
{indent(NOTICE, "# ")}
import backtrader as bt

class {name}(bt.Strategy):
    def __init__(self):
{indent(init.strip(), "        ")}

    def next(self):
{indent(step.strip(), "        ")}
        if not self.position and enter:
            self.buy(size=1)
        elif self.position and leave:
            self.close()
"""
        row.update(
            code=code,
            sourceSha256=hashlib.sha256(source.encode()).hexdigest(),
            fingerprint=hashlib.sha256((init + step).encode()).hexdigest(),
        )
        rows.append(row)
    return dict(entries=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(collect(args.source), ensure_ascii=False), encoding="utf8")
