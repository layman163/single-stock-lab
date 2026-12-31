"""Rebuild the reviewed round 13 adapters from locked Git blobs without importing upstream."""

import argparse
import ast
import hashlib
import json
import subprocess
from pathlib import Path
from textwrap import indent
from types import SimpleNamespace

from import_community_catalog import entry, sha

PROJECTS = {
    "faryhuo": (
        "backtrader",
        "57d7d8a08edc2732bc1ca92b5908a709194ac292",
        "c85f1a33478cef9d7a9d12ccae9ddf08d53f4a1cb10c1df38b65a5e9e7677370",
        "Fary Huo",
    ),
    "wshobson": (
        "maverick-mcp",
        "a6e17ace7cbbe30c3663623e47f6e710dc0425d3",
        "28d0000d8857280206c926237c256ae8fe190e121415f1f17991586b7fb7d9e7",
        "Seth Hobson",
    ),
    "Solano96": (
        "AI-Strategies-StockMarket",
        "092d4c2add39d5c34c628391d88b157fb04c61bb",
        "995a0c68b00ef4ae8638a193ba233d43ae5276309bc98bc0588aca8c961397b6",
        "Francisco Solano",
    ),
}
# Prior indicator values are unavailable on the indicator's first valid bar.
HUO = {
    "atr_trailing_stop": (
        "均线上方入场与收盘跟踪退出",
        "收盘高于 SMA50 买入，收盘减两倍 ATR14 的跟踪线只升不降。原规则按收盘跌破退出，不是盘中止损。",
        "",
    ),
    "donchian_breakout": (
        "高低价非对称通道",
        "收盘突破前 20 根最高价买入，低于前 10 根最低价退出。",
        "max(self.p.entry_period,self.p.exit_period)",
    ),
    "grid_trading": (
        "逐格记账的固定价格网格",
        "原 90 至 110 共十格，每格 11 股，越过多格逐笔申报。原策略按申报记录状态，拒单后可能与实际持仓不一致。区间外可能无交易。",
        "",
    ),
    "keltner_channel": (
        "触及下轨后回到指数均线",
        "EMA20 减两倍 ATR10 触发买入，回到中线或上轨退出。",
        "",
    ),
    "rsi_divergence": (
        "五日新低与强弱背离",
        "低价创新低、RSI14 大于前五根最小值且低于 30 买入。原退出分支包含 RSI 高于 70。",
        "self.p.rsi_period+self.p.lookback",
    ),
    "stochastic_strategy": (
        "低位慢速随机金叉与高位死叉",
        "慢速 K 严格上穿 D 且 K 低于 30 买入，严格下穿且 K 高于 70 退出。",
        "self.p.period_k+self.p.period_d+1",
    ),
    "triple_ma": (
        "三线顺排与短线先退",
        "10、20、50 根简单均线严格多头排列买入，快线低于中线退出。",
        "",
    ),
    "turtle_trading": (
        "风险预算与通道跟踪",
        "突破前 20 日高点后以权益 2% 除以两倍 ATR20 向下取整。收盘跌破已有跟踪线或前十日低点退出。只在收盘检查。",
        "max(self.p.entry_period,self.p.exit_period)",
    ),
    "volume_breakout": (
        "成交量与高低价通道",
        "收盘突破前 20 日高点且成交量大于含当日均量 1.5 倍买入，跌破前 20 日低点退出。",
        "self.p.price_period",
    ),
    "zscore_reversion": (
        "标准分数回到中线",
        "20 根总体标准差标准化后低于负二买入，大于零退出，零标准差按零处理。",
        "",
    ),
}
MAV = {
    "momentum": (
        "双向收益率门限",
        "20 日收益大于 5% 买入，低于负 5% 退出。",
        """
if len(self)<=20:
    return
change=c/d.close[-20]-1
enter=change>.05
leave=change<-.05
""",
    ),
    "volume_momentum": (
        "量能加速与缩量退出",
        "20 日收益大于 5% 且成交量超过 20 日均量 1.5 倍买入。跌幅超过 5% 或量低于均量八成退出。",
        """
if len(self)<=20:
    return
change=c/d.close[-20]-1
avg=sum(d.volume.get(size=20))/20
enter=change>.05 and d.volume[0]>1.5*avg
leave=change<-.05 or d.volume[0]<.8*avg
""",
    ),
    "mean_reversion": (
        "非对称相对偏离",
        "低于 SMA20 超过 2% 买入，高于均线超过 1% 退出。",
        """
if len(self)<20:
    return
avg=sum(d.close.get(size=20))/20
gap=(c-avg)/avg if avg else 0
enter=gap<-.02
leave=gap>.01
""",
    ),
    "breakout": (
        "收盘极值非对称通道",
        "严格突破此前 20 根最高收盘买入，严格低于此前 10 根最低收盘退出。",
        """
if len(self)<=20:
    return
enter=c>max(d.close.get(size=20,ago=-1))
leave=c<min(d.close.get(size=10,ago=-1))
""",
    ),
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def collect(root, owner):
    repo, rev, license_hash, author = PROJECTS[owner]

    def read(path):
        return subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", rev + ":" + path]
        )

    if sha(root) != rev or digest(read("LICENSE")) != license_hash:
        raise ValueError("Unexpected revision or license")
    notice = indent(read("LICENSE").decode().strip(), "# ")
    rows = []

    def add(path, name, title, note, body, extra=()):
        project = "Fary Huo" if owner == "faryhuo" else repo
        row = entry(
            f"https://github.com/{owner}/{repo}",
            rev,
            path,
            name,
            project + " · " + title,
            "MIT",
            note + " 单股票日线收盘判断，下一开盘按工作台费用撮合。未模拟原滑点或账户收益。",
            project,
        )
        row.update(
            author=author,
            sourceSha256=digest(read(path)),
            sourceFiles={p: digest(read(p)) for p in ("LICENSE", *extra)},
            fingerprint=digest(body.encode()),
            code=f"""# SPDX-License-Identifier: MIT
# Source: {row["sourceUrl"]}
# Author: {author}. Daily adaptation for Single Stock Lab.
{notice}
import backtrader as bt

{body.strip()}
""",
        )
        rows.append(row)

    if owner == "faryhuo":
        for key, (title, note, guard) in HUO.items():
            path = f"backend/resources/strategy/templates/{key}.py"
            tree = ast.parse(read(path))
            (cls,) = [
                c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "UserStrategy"
            ]
            cls.name = "Huo_" + key.title().replace("_", "")
            if guard:
                (method,) = [
                    n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "next"
                ]
                method.body[:0] = ast.parse(f"if len(self)<={guard}: return").body
            body = ast.unparse(cls).replace("d._name", "'single'")
            add(path, cls.name, title, note + " 保留原单数据分支，历史不足不交易。", body)
    elif owner == "wshobson":
        for key, (title, note, step) in MAV.items():
            path = "maverick/backtesting/strategies/signals.py"
            name = "Maverick_" + key.title().replace("_", "")
            body = f"""class {name}(bt.Strategy):
    def next(self):
        d=self.data
        c=d.close[0]
{indent(step.strip(), "        ")}
        if enter and not self.position:
            self.buy(size=1)
        elif leave and self.position:
            self.close()"""
            add(
                path,
                name,
                title,
                note + f" 仅移植 _{key}_signals 默认买卖条件，平台以一股做多与清仓执行。",
                body,
                ("maverick/backtesting/strategies/templates.py", "pyproject.toml"),
            )
    else:
        add(
            "src/strategies/moving_average_rsi/strategy_moving_average_rsi.py",
            "Solano_TrendStrength",
            "均线方向与强弱中线回穿",
            "SMA9 高于 SMA14 且 RSI14 从下方回到 50 或以上买入，均线不再多头且 RSI 从上方回到 50 或以下清仓。保留全现金扣双边费率的原申报数量，开盘跳空可拒单。",
            """
class Solano_TrendStrength(bt.Strategy):
    def __init__(self):
        self.fast=bt.indicators.SMA(self.data,period=9)
        self.slow=bt.indicators.SMA(self.data,period=14)
        self.r=bt.indicators.RSI(self.data,period=14)
    def next(self):
        if len(self)<16:
            return
        up=self.fast[0]>self.slow[0]
        if not self.position and up and self.r[-1]<50<=self.r[0]:
            fee=self.broker.getcommissioninfo(self.data).p.commission
            n=int(max(0,self.broker.getcash()/(self.data.close[0]*(1+2*fee))))
            self.buy(size=n)
        elif self.position and not up and self.r[-1]>50>=self.r[0]:
            self.close()
""",
            ("src/classes/maxRiskSizer.py", "src/strategies_execution/executions.py"),
        )
    return {"entries": rows}


def importer(owner):
    repo, rev, _, _ = PROJECTS[owner]
    return SimpleNamespace(
        REPO=f"https://github.com/{owner}/{repo}",
        COMMIT=rev,
        collect=lambda root: collect(root, owner),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in PROJECTS:
        parser.add_argument(k, type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    rows = [r for k in PROJECTS for r in collect(getattr(a, k), k)["entries"]]
    a.output.write_text(json.dumps({"entries": rows}, ensure_ascii=False), encoding="utf8")
