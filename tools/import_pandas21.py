"""Pin and port daily pandas position functions without executing upstream Python."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_daily_bt import read
from import_daily_systems import signal
from import_user_rules import digest, entry

PROJECTS = {
    "samLeung24": (
        "alpaca-market-data-terminal",
        "decf24cc717288eade686f13155ba4bcb54b8976",
        "5015b060f77c80de6b32aac4e092b4d4e34d08e3876682a3b46e7be7931359cd",
        "Terminal",
    )
}
MACD = """
if not i:
    s.fast=s.slow_price=c
    s.line=0
s.fast=2/13*c+11/13*s.fast
s.slow_price=2/27*c+25/27*s.slow_price
macd=s.fast-s.slow_price
s.line=0.2*macd+0.8*s.line
ma=sum(C[-200:])/200 if i>=199 else float('nan')
"""
BANDS = """
if i<19:
    return 0
delta=[a-b for a,b in zip(C[-14:], C[-15:-1])]
gain=sum(max(0,x) for x in delta)
loss=sum(max(0,-x) for x in delta)
rsi=100*gain/(gain+loss) if gain+loss else 50
mid=sum(C[-20:])/20
width=2*(sum((x-mid)**2 for x in C[-20:])/19)**0.5
"""
RULES = {
    "macd_sma_trend": (
        "trend",
        "长均线上方动量",
        "MACD 高于信号且收盘在200日线上买入，任一反向退出。",
        MACD
        + """
enter=macd>s.line and c>ma
leave=macd<s.line or c<ma""",
    ),
    "rsi_bollinger_mean_reversion": (
        "mean_reversion",
        "双极值反转",
        "简单滚动RSI14低于30且跌破20日两倍样本标准差下轨进入，高于70且越上轨退出。",
        BANDS
        + """
enter=rsi<30 and c<mid-width
leave=rsi>70 and c>mid+width""",
    ),
    "custom_multifactor": (
        "custom",
        "中等动量突破",
        "收盘在200日线上、EMA20高于SMA50、MACD多头、RSI在50至70且突破上轨。跌破EMA20或中轨、MACD转弱或RSI低于45离场。",
        MACD
        + """
s.ema=c if not i else 2/21*c+19/21*s.ema
"""
        + BANDS
        + """
enter=c>ma and s.ema>sum(C[-50:])/50 and macd>s.line and 50<rsi<70 and c>mid+width
leave=c<s.ema or macd<s.line or rsi<45 or c<mid""",
    ),
}


def records(owner, root):
    repo, commit, mit, framework = PROJECTS[owner]

    def blob(path):
        return read(root, commit, path)

    if (
        subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        != commit
        or digest(blob("LICENSE")) != mit
    ):
        raise ValueError("Wrong source revision or license")
    path = "src/strategies.py"
    raw = blob(path)
    files = {p: digest(blob(p)) for p in ("LICENSE", "src/indicators.py", "src/backtester.py")}
    for name, (col, title, note, step) in RULES.items():
        key = framework + "_" + col
        row = entry(
            "https://github.com/" + owner + "/" + repo,
            commit,
            path,
            key,
            framework + " · " + title,
            "MIT",
            note
            + " 原版0/1收盘权重，工作台日线用现金除收盘价取整，次日开盘按平台费率成交，拒单后目标仍为1会重试，不复现原收益。",
            framework,
        )
        logic = signal(name, step)
        notice = indent(blob("LICENSE").decode().strip(), "# ")
        row.update(
            author=owner,
            sourceSha256=digest(raw),
            sourceFiles=files,
            fingerprint=digest(logic.encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Modified for StockLab: generate_{name}_signals, daily streaming, next-open integer orders
{notice}

{logic}
class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()

    def next(self):
        c=self.data.close[0]
        w=self.rule.step(None,0,0,0,c,0)
        if w and not self.position:
            qty=int(self.broker.getcash()/c)
            if qty:
                self.buy(size=qty)
        elif not w and self.position:
            self.close()
""",
        )
        yield (
            {
                "owner": owner,
                "revision": commit,
                "name": name,
                "path": path,
                "sha256": digest(raw),
                "reason": "reviewed",
                "id": row["id"],
            },
            row,
            logic,
        )


def importer(owner):
    repo, commit, *_ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=commit,
        collect=lambda root: {"entries": [row for _, row, _ in records(owner, root) if row]},
    )


def collect(roots):
    items = [x for owner in PROJECTS for x in records(owner, roots[owner])]
    rows = [row for _, row, _ in items if row]
    if {r["name"] for r, row, _ in items if row} != set(RULES) or len(rows) != len(RULES):
        raise ValueError("Missing or duplicate rule")
    recs = [x[0] for x in items]
    return {"entries": rows}, {"records": recs, "counts": Counter(r["reason"] for r in recs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for owner in PROJECTS:
        parser.add_argument(owner, type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    data, queue = collect(vars(args))
    args.output.write_text(json.dumps(data, ensure_ascii=False))
    args.inventory.write_text(json.dumps(queue, indent=2))
