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


STATEFUL = {
    "基于SMA指标的短中期趋势跟踪策略Short-Mid-Term-Trend-Following-Strategy-Based-on-SMA-Indicators.md": (
        "TimedFast",
        "2009年2月起SMA3上穿50开多，下穿40或价格下穿50退出",
    ),
    "三重移动平均线交叉系统Triple-Moving-Average-Crossover-System.md": (
        "TripleSlope",
        "SMA9高于18且SMA4上行做多，反向条件仅在有多仓时反手",
    ),
    "反转低点反弹策略Low-Point-Rebound-Strategy.md": (
        "FiveLow",
        "收盘破前五日低位做多，RSI2高于50或信号已满五根退出",
    ),
    "八日扩展运行策略Eight-Day-Extended-Run-Strategy.md": (
        "EightRun",
        "单侧持续超过八根后逆向穿越SMA5入场，距该信号超过十根退出",
    ),
    "RSI双叉反转策略RSI-Dual-Cross-Reversal-Strategy.md": (
        "DualRSI",
        "RSI5与11严格交叉，前根RSI6超卖或超买过滤反手",
    ),
    "基于SMA的多空策略SMA-Based-Dual-Thrust-Strategy.md": (
        "HighLowDate",
        "2015年6月起突破高低均线反手，两侧均按高价均线偏移1%平仓",
    ),
    "基于123点位反转的动态持仓期策略-Dynamic-Holding-Period-Strategy-Based-on-123-Point-Reversal-Pattern.md": (
        "Reversal123",
        "五根高低点形态做多，距最近信号七根或回到SMA200退出",
    ),
    "基于支撑阻力突破的趋势追踪策略Trend-Following-Strategy-Based-on-Pivot-Point-Breakout.md": (
        "ConfirmedPivot",
        "左右各十根确认高低枢轴，收盘突破上一根已知枢轴开多或退出",
    ),
    "布林带超买超卖策略-Bollinger-Band-Overbought-Oversold-Strategy.md": (
        "PercentB",
        "SMA200上方且连续三根布林百分比低于0.2做多，高于0.8平仓",
    ),
    "多层级超买超卖震荡买入策略-Multi-Level-Oversold-Oscillator-Buy-Strategy.md": (
        "StochLayers",
        "双随机低位且随机RSI金叉分批买入，随机RSI平滑值达99清仓",
    ),
    "低吸多头追踪止盈止损策略Buying-dips-with-take-profit-and-stop-loss.md": (
        "DipBracket",
        "跌破前七根最低价开多，按买入前15根真实波幅均值固定两倍止损与一倍止盈",
    ),
    "双均线价格通道交易策略Dual-Moving-Average-Price-Channel-Trading-Strategy.md": (
        "GChannel",
        "递推收缩上下轨，比较两侧穿越距今根数，EMA20反向过滤多空",
    ),
    "EMA-SMA-均线交叉-动量指标-EMA-SMA-Moving-Average-Crossover-Momentum-Indicator.md": (
        "DualExit",
        "EMA9上穿SMA30开多，下穿SMA30或SMA50退出",
    ),
    "基于ATR通道突破的量化交易策略An-ATR-Channel-Breakout-Quantitative-Trading-Strategy.md": (
        "AtrChannel",
        "突破SMA150上下四倍ATR30反手，回穿中线退出",
    ),
    "自动支撑-阻力策略Auto-S-R-Breakout-Strategy.md": (
        "QuickPivot",
        "以收盘枢轴确认五根前支撑阻力，收盘上穿支撑做多或下穿阻力做空",
    ),
    "EMA均线收盘策略EMA-Close-Strategy.md": ("EmaSide", "收盘及EMA8、13、21同侧于EMA55时多空反手"),
    "基于相对强弱指数RSI和滑动平均SMA的波动率标准差DEV交易策略-Standard-Deviation-DEV-Trading-Strategy-Based-on-Relative-Strength-Index-RSI-and-Simple-Moving-Average-SMA.md": (
        "DeviationExit",
        "RSI极值配合标准差外轨回穿开仓，内轨反穿或RSI反向极值退出",
    ),
}


def collect(root: Path):
    require(sha(root) == COMMIT, "Unexpected FMZ revision")
    rows = []
    for path, (name, note) in (REVIEWED | STATEFUL).items():
        raw = subprocess.check_output(["git", "-C", str(root), "show", COMMIT + ":" + path])
        blocks = [
            x
            for x in raw.decode().split(chr(96) * 3)[1::2]
            if "strategy.entry(" in x and "Mozilla Public License 2.0" in x and "©" in x
        ]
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
        rows.append(render(source, row, stateful=path in STATEFUL))
    return {"entries": rows}
