"""Inventory pinned Pine sources and emit reviewed, pending daily signal ports."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from textwrap import indent

from import_community_catalog import entry, sha

REPO = "https://github.com/theonetrade/pynecore-strategies"
COMMIT = "13f6388d7d95144bb828f8881bede77cf2008ea7"
MPL = re.compile(r"Mozilla Public License|MPL.?2.0", re.I)
EXTERNAL = re.compile(r"\bsecurity\s*\(|\brequest\.|lookahead|\bimport\s")
ORDER = re.compile(r"strategy\.(entry|order)\(")
NOTE = (
    "按 Pine 默认信号移植至单股日线，收盘判断、下一开盘目标仓位 ±90%（只做多时退出至零）。"
    "采用工作台费用与成交规则，不模拟 TradingView 盘中、绘图或资金设置。"
)
# Each pair contains initialization and per-close logic. No input script is executed.
PORTS = {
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
        if key not in PORTS:
            continue
        title, init, step = PORTS[key]
        name = "Pine_" + key
        row = entry(REPO, COMMIT, rel, name, title, "MPL-2.0", NOTE, "Pine")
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
            self.order_target_percent(target=0.90 * direction)

    def prenext(self):
        self.next()

    def next(self):
{indent(step.strip(), "        ")}
"""
        row.update(code=code, fingerprint=hashlib.sha256((init + step).encode()).hexdigest())
        rows.append(row)
    if len(rows) != len(PORTS):
        raise ValueError("Expected all reviewed ports")
    return dict(entries=rows, summary=dict(files=len(files), mpl=licensed, candidates=candidates))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = collect(args.source)
    print(data["summary"])
    args.output.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
