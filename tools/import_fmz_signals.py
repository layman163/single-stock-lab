"""Import only reviewed MPL Pine blocks, never the surrounding FMZ article."""

import hashlib
import re
import subprocess
from pathlib import Path

from import_community_catalog import entry, sha
from pine_subset import render, require

REPO = "https://github.com/fmzquant/strategies"
COMMIT = "7853bb2bf262c4567ac238d3552d97f0e50cb801"
REVIEWED = {
    "Sell-in-May-Buy-in-September-Strategy.md": ("Seasonal", "九月开多、五月平仓"),
    "三色交叉趋势追踪策略Three-Color-Cross-Trend-Tracking-Strategy.md": (
        "Strike",
        "三根同向K线后反向一根，再突破前高或前低反手",
    ),
    "MACD长线反转策略MACD-Long-Reversal-Strategy.md": (
        "Histogram",
        "EMA6与26之差减其SMA9，柱值连升两次开多，低于两根前平仓",
    ),
    "基于双重指标突破策略Dual-Indicators-Breakthrough-Strategy.md": (
        "PriorHigh",
        "RSI2低于15开多，收盘突破前高平仓",
    ),
    "Bollinger-Bands-EMA-9.md": ("BandEMA", "前收低于当前布林下轨开多，收盘回到EMA9以上平仓"),
    "趋势跟踪与均值回归双重优化交易系统Double-Seven-Strategy-Trend-Following-and-Mean-Reversion-Dual-Optimization-Trading-SystemDouble-Seven-Strategy.md": (
        "DoubleSeven",
        "高于200日均线且达七日收盘新低开多，七日收盘新高平仓",
    ),
    "双CCI滤波momentum爆发交易策略Dual-CCI-Filtered-Momentum-Explosion-Trading-Strategy.md": (
        "DualCCI",
        "EMA8穿越SMA26，以均线动量、双CCI和RSI48阈值过滤多空",
    ),
    "三重指标碰撞策略Triple-Indicator-Collision-Strategy.md": (
        "MacdRsi",
        "价格、MACD及RSI同在各自EMA20上方做多，反之做空",
    ),
    "基于EMA均线和RSI指标的量化交易策略EMA-and-RSI-Quantitative-Trading-Strategy.md": (
        "CrossExit",
        "EMA50与SMA100交叉反手，RSI超买平多、超卖平空",
    ),
    "基于RSI和EMA的趋势突破策略RSI-EMA-Trend-Breakout-Strategy.md": (
        "TripleCross",
        "EMA9和21交叉且价格及两线同侧于EMA55入场，RSI从极值回穿至中线前退出",
    ),
    "融合MACDRSI和RVOL的量化交易策略Quantitative-Trading-Strategy-Integrating-MACD-RSI-and-RVOL.md": (
        "TwoVotes",
        "RSI、MACD柱与相对量三个交叉中至少两个同时触发则反手",
    ),
    "Bollinger-Bands与RSI组合交易策略Bollinger-Bands-and-RSI-Combination-Trading-Strategy.md": (
        "BandReturn",
        "价格上穿下轨且RSI超卖做多，下穿上轨且超买做空",
    ),
    "多重均线趋势跟踪交易策略-Multi-EMA-Trend-Following-Trading-Strategy.md": (
        "Stack",
        "三EMA排列时价格穿越中线入场，中慢线反向交叉退出",
    ),
}


def collect(root: Path):
    require(sha(root) == COMMIT, "Unexpected FMZ revision")
    rows = []
    for path, (name, note) in REVIEWED.items():
        raw = subprocess.check_output(["git", "-C", str(root), "show", COMMIT + ":" + path])
        blocks = [x for x in raw.decode().split(chr(96) * 3)[1::2] if "strategy.entry(" in x]
        require(len(blocks) == 1, "Ambiguous source")
        header, sep, source = blocks[0].partition("*/")
        require(
            sep and header.strip().startswith("pinescript") and "/*backtest" in header,
            "Missing header",
        )
        period = re.search(r"period: (\w+)", header)[1]
        row = entry(
            REPO,
            COMMIT,
            path,
            "Pine_FMZ_" + name,
            note,
            "MPL-2.0",
            note + "。FMZ示例周期" + period + "，按日线逐根计算。",
            "Pine",
        )
        row["sourceSha256"] = hashlib.sha256(raw).hexdigest()
        rows.append(render(source, row))
    return {"entries": rows}
