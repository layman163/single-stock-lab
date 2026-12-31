"""Import only reviewed MPL Pine blocks, never the surrounding FMZ article."""

import hashlib
import re
import subprocess
from pathlib import Path

from import_community_catalog import entry, sha
from pine_pending import PENDING, pending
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


DAILY = {
    "多指标趋势动量交易策略基于布林带相对强弱与交易量的综合量化交易系统-Multi-Indicator-Trend-Momentum-Trading-Strategy-A-Comprehensive-Quantitative-Trading-System-Based-on-Bollinger-Bands-RSI-and-OBV.md": (
        "VolumeBasis",
        "收盘高于布林中线、RSI高于50且OBV均线走强买入，低于下轨退出",
    ),
    "平均最高最低波动交易策略Average-Highest-High-and-Lowest-Low-Swinger-Strategy.md": (
        "LaggedCloud",
        "同时比较快慢区间中点及滞后26根的两条云线，多空反手",
    ),
    "一个简单高效的MACD量化交易策略MACD-Crypto-Trading-Strategy.md": (
        "MixedMACD",
        "按默认开关用两条简单均线之差与指数信号线比较，柱值正负决定多空",
    ),
    "RSI金叉死叉策略RSI-Crossover-Strategy.md": (
        "RsiMemory",
        "RSI5的EMA20和EMA50交叉后持续保留最近方向",
    ),
    "基于ATREOM和VORTEX的长线趋势策略ATR-EOM-and-VORTEX-Based-Long-Trend-Strategy.md": (
        "VortexFlow",
        "ATR与平滑值、简易波动指标及双向涡旋均值同时确认后开平多仓",
    ),
    "均线交叉牛市支撑带策略-EMA-SMA-Crossover-Bull-Market-Support-Band-Strategy.md": (
        "ConfirmedMix",
        "EMA21与SMA20交叉以收盘涨跌确认入场，反向交叉直接平仓",
    ),
    "基于一目均衡表的比特币交易策略Bitcoin-Trading-Strategy-Based-on-Ichimoku-Cloud.md": (
        "CloudDates",
        "三组高低区间构成两组平均线交叉，2020与2025年元旦之间开平多仓",
    ),
    "DMI乘数均线交易策略DMI-Moving-Average-Trading-Strategy.md": (
        "ExtremeDI",
        "十一期正负方向指标一侧低于10另一侧高于40时逆向入场",
    ),
    "一目均衡动力指数策略Ichimoku-Oscillator-with-Stochastic-Momentum-Index-Strategy.md": (
        "CloudSMI",
        "中间价均线振荡值和双重平滑随机动量相对信号线共同决定方向",
    ),
    "基于均差平滑的趋势跟踪策略Trend-Following-Strategy-Based-on-Smoothed-Deviation.md": (
        "SmoothedCost",
        "五日区间中点减20日均价后平滑五期，按正负值反手",
    ),
    "指数平滑随机指标异动策略Exponential-Smoothed-Stochastic-Oscillator-Strategy.md": (
        "PowerStoch",
        "按指数变换14日随机值，上穿20或下穿80反手",
    ),
    "动量指标与恐慌指数交叉策略Momentum-and-Fear-Index-Crossover-Strategy.md": (
        "BearMomentum",
        "50日价差低于负五做空，价差上穿恐慌指标平仓，原日期变量未参与下单",
    ),
    "智能型指数均线交易策略优化系统-Intelligent-Exponential-Moving-Average-Trading-Strategy-Optimization-System.md": (
        "FastPullback",
        "顺EMA9与21趋势，价格穿越快线入场，反穿退出",
    ),
    "VWAP标准差回归均值交易策略-VWAP-Standard-Deviation-Mean-Reversion-Trading-Strategy.md": (
        "CumulativeFade",
        "从样本首根累计量价均线，向外突破标准差带逆向开仓，回归均线退出",
    ),
    "双均线交叉结合RSI动量优化交易策略-Dual-Moving-Average-Crossover-with-RSI-Momentum-Enhancement-Strategy.md": (
        "RsiCrossGuard",
        "双EMA交叉，RSI未超买才做多、未超卖才做空",
    ),
    "利用双均线反转策略Dual-Moving-Average-Reversal-Strategy.md": (
        "ThirdBody",
        "连续三根同向且实体占比达标时逆向入场，空头另需低于均线，以前高低点退出",
    ),
    "大趋势指标多头策略Major-Trend-Indicator-Long.md": (
        "RegressionTrend",
        "2001年6月18日起比较两层区间回归与短长收盘回归，条件失效平多",
    ),
    "趋势跟踪移动平均指标策略Moving-Average-Trend-Tracking-Strategy.md": (
        "Chaloke",
        "三日收盘新高决定均线用当期或前期价格，ATR调整后短中交叉开多，短长或价格跌破反手",
    ),
    "基于突破止损反转策略Breakout-Reversal-Strategy-with-Stop-Loss.md": (
        "BreakoutAge",
        "突破前百根最高收盘开多，距最后一次突破25根平仓，原日期输入未参与下单",
    ),
    "相对量指标策略The-Relative-Volume-Indicator-Strategy.md": (
        "RelativePop",
        "相对量超过1.5并伴随RSI突破入场，RSI回落或回升退出",
    ),
    "基于RSI均值回归的交易策略RSI-Average-Reversion-Trading-Strategy.md": (
        "SixRsi",
        "六种价格的RSI50均值穿越中线反手，触及两侧退出阈值平仓",
    ),
    "基于双均线交叉的趋势跟踪自适应策略-Adaptive-Trend-Following-Strategy-Based-on-Dual-EMA-Crossover-System.md": (
        "PriceConfirmed",
        "EMA10与20交叉且收盘同侧确认才反手",
    ),
    "布林带反转趋势策略Bollinger-Bands-Reversal-Trend-Strategy.md": (
        "TrendEnvelope",
        "整条波动带位于长均线同侧时上穿对应轨道入场，外轨或长期均线触发退出",
    ),
    "基于超趋势的5日10日20日均线交叉策略Strategy-Based-on-5-10-20-Day-EMA-Crossover-Using-Super-Trend-Confirmation.md": (
        "SuperStack",
        "三EMA排列与超级趋势方向共同确认反手",
    ),
    "基于随机指标交叉的交易策略Stochastics-Crossover-Trading-Strategy.md": (
        "SlowStoch",
        "随机值先后平滑21根，以快慢线相对位置反手，原日期过滤开关恒真",
    ),
    "多均线趋势交叉三重过滤交易策略-Triple-Moving-Average-Cross-Filter-Trading-System.md": (
        "TripleGate",
        "快慢SMA上穿且两线在长期SMA之上开多，反向且两线在长期线下退出",
    ),
    "动态跟踪型波浪趋势策略-Dynamic-Wave-Trend-Tracking-Strategy.md": (
        "WaveFilter",
        "双平滑波动指标从极端区回穿且趋势同向入场，反向回穿退出",
    ),
    "修正相对强弱指数趋势跟踪策略-Modified-Relative-Strength-Index-Trend-Following-Strategy.md": (
        "SmoothedRSI",
        "对EMA13计算RSI14，再与自身EMA5交叉反手",
    ),
    "EMA动态趋势追踪交易策略-EMA-Dynamic-Trend-Following-Trading-Strategy.md": (
        "AtrMidpoint",
        "前期区间中点EMA的ATR带与极值交叉，叠加平滑高点卖线反手",
    ),
    "基于斐波那契平均K线和移动平均线的量化交易策略Fibonacci-Average-Candle-with-Moving-Average-Strategy-for-Quantitative-Trading.md": (
        "FibCandles",
        "斐波那契间隔平均K线形态结合九条均线均值过滤开平多仓",
    ),
    "Supertrend结合RSI的量化交易策略Supertrend-Combined-with-RSI-Quantitative-Trading-Strategy.md": (
        "SuperRsi",
        "超级趋势转多入场，RSI超过72或趋势转空退出，默认禁用空头",
    ),
    "基于多重指标的趋势追踪策略Trend-Tracking-Strategy-Based-on-Multi-indicator.md": (
        "MultipleCross",
        "多均线同侧且收盘穿越布林轨和中线、短长RSI同步交叉反手，开盘穿越另一轨退出",
    ),
    "基于移动平均线和相对强弱指数的量化交易策略Force-Breakthrough-Strategy.md": (
        "ConnorsReentry",
        "长短EMA各侧配合RSI2从极端回穿入场，收盘重回短线另一侧退出",
    ),
    "双重动量挤压交易系统SMIUBS指标组合策略-Dual-Momentum-Squeeze-Trading-System-SMIUBS-Indicator-Combination-Strategy.md": (
        "SqueezeShort",
        "双平滑区间动量走弱且跌破14均线做空，按持仓均价上方2.5%止损和下方0.4%止盈",
    ),
    "基于动量均线反转策略Momentum-Moving-Average-Reversal-Strategy.md": (
        "MeanBracket",
        "价格高于SMA9且RSI低于40开多，按持仓均价下方1.5%止损与上方3%止盈，原日期函数恒真",
    ),
    "基于多重EMA和RSI的趋势追踪策略Multi-EMA-and-RSI-Trend-Following-Strategy.md": (
        "RsiFlag",
        "1990至2043年内两组EMA任一上穿且平滑价格RSI强势做多，按原收盘条件退出",
    ),
}


FUNCTIONS = {
    "超级三指标RSI-MACD-BB动量反转策略-Super-Triple-Indicator-RSI-MACD-BB-Momentum-Reversal-Strategy.md": (
        "MacdCover",
        "RSI超70、MACD弱于信号线且收盘高于布林中轨时做空，原脚本取元组首项，止损3%止盈6%",
    ),
    "三EMA叉加Stochastic-RSI策略3EMA-with-Stochastic-RSI-Strategy.md": (
        "FrozenAtr",
        "EMA8、14、50多头排列且随机RSI金叉做多，以成交前ATR14冻结三倍止损和两倍止盈",
    ),
    "移动平均线交叉指标与反转指标组合策略Moving-Average-Crossover-and-Reversal-Indicator-Combination-Strategy.md": (
        "RsiCciBias",
        "RSI14与其50期均线比较，配合CCI14正负反手，反向开仓与平旧仓合为净目标",
    ),
    "基于线性回归分析和均线指标的短线交易策略Linear-Regression-Channel-Strategy.md": (
        "HullDip",
        "站上HMA400且低于55期线性回归值的98%开多，高于回归值平仓，原日期门恒真",
    ),
    "多重动量线性回归交叉策略-Multi-Momentum-Linear-Regression-Crossover-Strategy.md": (
        "MomentumEma",
        "EMA5与20交叉且RSI14在50同侧时反手",
    ),
    "ADX-Average-Directional-Index-和交易量趋势动态跟踪策略-ADX-Average-Directional-Index-and-Volume-Dynamic-Trend-Tracking-Strategy.md": (
        "DirectionalVolume",
        "ADX21高于26且成交量超过20日均量1.8倍，按DI强弱反手，反向开平合并",
    ),
    "云端布林通道交叉双均线量化趋势策略-Cloud-Based-Bollinger-Bands-Double-Moving-Average-Quantitative-Trend-Strategy.md": (
        "CloudSpan",
        "9与26期区间中点的均值穿越52期区间中点时反手，不采用绘图偏移",
    ),
    "动态云层突破量化交易策略-Dynamic-Kumo-Breakout-Quantitative-Trading-Strategy.md": (
        "CloudVsCross",
        "收盘上穿当期云顶做多，SMA14下穿28做空，原云底退出变量未下单",
    ),
    "基于参数优化的趋势跟踪型量化策略Parameter-Optimized-Trend-Following-Quantitative-Strategy.md": (
        "RankSwing",
        "收盘相对此前十根的百分位上穿80或下穿20时反手，反向开平合并",
    ),
    "动态双重指数平滑均线交易策略Dynamic-Dual-Exponential-Moving-Average-Trading-Strategy.md": (
        "DoubleTsi",
        "价格变化和绝对变化依次做12与9期EMA，按两者比值与其12期EMA交叉开平多仓",
    ),
    "双线性回归趋势跟踪策略Bilinear-Regression-Trend-Following-Strategy.md": (
        "RegressionSpread",
        "2017年12月17日起13与55期回归差上穿零且收盘高于EMA200做多，下穿零平仓",
    ),
    "多指数移动平均与方向性趋势过滤交易系统-Multi-Exponential-Moving-Average-with-Directional-Trend-Filter-Trading-System.md": (
        "EmaGuard",
        "EMA5穿越8反手，价格回到EMA13另一侧退出，原ADX开关默认关闭",
    ),
    "ATR趋势追踪策略ATR-Trend-Following-Strategy.md": (
        "AtrRegime",
        "按EMA528分方向，收盘穿越EMA26不对称ATR外轨逆向入场，原日期门恒真，同趋势穿对侧轨退出",
    ),
    "双漩涡指标结合真实强度指标的趋势追踪策略Trend-Tracking-Strategy-Based-on-Dual-Vortex-Indicator-Combined-with-True-Strength-Index.md": (
        "TsiVortex",
        "TSI和漩涡指标同步交叉反手，下一根收盘发出平仓信号",
    ),
}


PERSISTENT = {
    "移动平均交叉量化策略Moving-Average-Crossover-Quantitative-Strategy.md": (
        "LatchCross",
        "SMA9上穿20后锁存，首根收阳且高于9日线开多并复位，下穿撤销信号，收盘低于9日线退出",
    ),
    "基于线性回归斜率的动态市场状态识别策略-Dynamic-Market-Regime-Identification-Strategy-Based-on-Linear-Regression-Slope.md": (
        "SlopeRegime",
        "20日收盘斜率越过正负0.1做多或做空，价格穿越SMA50平旧仓，反手按净方向执行",
    ),
    "多项式追踪止损策略Polynomial-Trailing-Stop-Strategy.md": (
        "PolynomialExit",
        "收盘由下向上越过SMA20买入，以成交日20根最低价加持仓天数平方的十分之一上穿收盘时发市价平仓指令",
    ),
    "积极底部截获量化策略Aggressive-Bottom-Sniping-Quantitative-Strategy.md": (
        "VolumeTimer",
        "成交量高于20根均量加两倍标准差且RSI20低于30开多，持仓满十根平仓",
    ),
    "多重指数移动平均线交易策略Multiple-Exponential-Moving-Average-Trading-Strategy.md": (
        "EmaEdge",
        "EMA55首次低于8、13和21期EMA时开多，首次高于三者平仓",
    ),
    "唐奇安自适应移动平均线交易系统Donchian-Adaptive-Moving-Average-Trading-System.md": (
        "DualRange",
        "前期5与20日均线各加减20日均幅，突破两带入场，反穿任一带退出，反手按净方向执行",
    ),
    "趋势追踪利润最大化策略Trend-Tracking-Maximized-Profit-Strategy.md": (
        "MidpointLatch",
        "收盘穿越SMA20与20期区间中点的均值时反手，方向标记避免重复入场",
    ),
    "基于Stoch-RSI和MFI的量化交易策略Quantitative-Trading-Strategy-Based-on-Stoch-RSI-and-MFI.md": (
        "VolumeFlow",
        "随机RSI或以成交量为源的MFI上穿20做多，下穿70做空",
    ),
    "动量双均线交叉策略Momentum-Dual-Moving-Average-Crossover-Strategy.md": (
        "EqualBias",
        "EMA50高于SMA50且SMA50不低于SMA100开多，EMA50下穿同周期SMA退出",
    ),
    "基于MACD与RSI结合的交叉策略MACD-Crossover-Strategy-with-RSI-Confirmation.md": (
        "MacdLatchTimer",
        "RSI14曾上穿或下穿50后允许对应MACD交叉入场，距对应交叉三根平仓，许可标记保持",
    ),
    "基于KDJ和RSI的买卖点策略KDJ-RSI-Crossover-Buy-Sell-Signals-Strategy.md": (
        "KdjCalls",
        "两级独立递推KDJ的J与K交叉，结合6、12、24期RSI强弱及交叉反手",
    ),
    "基于突破回归策略The-Breakout-Regression-Strategy.md": (
        "QuietBreak",
        "短期振幅不大于长期振幅且收盘触及9日最高或50日最低时开仓，同向持仓十根退出",
    ),
    "多重指标趋势追踪策略-Multi-Indicator-Trend-Following-Strategy.md": (
        "FourEmaFlags",
        "四EMA排列与RSI3极值信号保留三根，按原分支优先级反手或用EMA50与200及RSI信号平仓",
    ),
    "带滑点止损的DCA定投策略DCA-Strategy-with-Trailing-Take-Profit.md": (
        "DipCounter",
        "收盘回撤1%更新买入基准，最多十次，原策略未开启加仓，仅首次实际建仓，超过基准0.6%后按收盘回落条件发平仓单",
    ),
    "超级趋势与布林带组合策略-Supertrend-and-Bollinger-Bands-Combination-Strategy.md": (
        "RecursiveBands",
        "价格穿越递推真实波幅带且位于布林外轨以外入场，穿越对侧递推带退出",
    ),
    "量化大师专属多级移动平均交叉策略Multi-level-Moving-Average-Crossing-Strategy-for-Quant-Masters.md": (
        "AsymmetricSma",
        "SMA50上穿100开多，SMA9下穿50退出，源码日期函数恒真",
    ),
    "多指标趋势动量ATR目标价交易策略-Multi-Indicator-Trend-Momentum-ATR-Target-Trading-Strategy.md": (
        "DirectionalTargets",
        "按DMI实际返回顺序比较正DI、负DI和ADX，结合RSI上穿60开多，收盘触及信号价加2.5或减1.5倍ATR发平仓单",
    ),
    "趋势追踪型最大移动平均线交叉策略Trend-Following-Maximized-Moving-Average-Crossover-Strategy.md": (
        "TimedRsiTrend",
        "2020至2112年日期窗口内SMA9上穿50且RSI14高于55买入，下穿退出",
    ),
    "多指标趋势背离量化交易策略-Multi-Indicator-Trend-Divergence-Quantitative-Trading-Strategy.md": (
        "IzmirFlags",
        "锁存跌破布林下轨、RSI及随机低位回升事件，资金流上行开多，跌回上轨内及RSI回落事件齐备平仓",
    ),
    "高级EMA交叉动量趋势捕捉策略-Advanced-EMA-Crossover-Momentum-Trend-Capture-Strategy.md": (
        "VolumeTargets",
        "EMA13穿越配合实体方向、ADX和放量开仓，日高低触及信号价外1.5倍ATR后收盘发平仓单",
    ),
    "威廉鳄鱼均线趋势捕捉策略-William-Alligator-Moving-Average-Trend-Catcher-Strategy.md": (
        "AlligatorState",
        "空仓时EMA200过滤中间价三条独立平滑线排列，反向排列且价格穿至趋势线另一侧平仓",
    ),
}


HISTORY = {
    "KPL波动跟踪策略KPL-Swing-Trading-Strategy.md": (
        "KPLSwing",
        "按前一突破事件选取20日高低通道，收盘穿越切换方向",
    ),
    "动量与资金流量叉路兑现策略Momentum-and-Money-Flow-Crossroad-Cashing-Strategy.md": (
        "StochasticCMF",
        "20日随机指标与3日均线交叉，按10日资金流比率分别过滤开平仓",
    ),
    "RSI敢死队融合策略RSI-Daredevil-Squadron-Fusion-Strategy.md": (
        "RSICloudDivergence",
        "RSI确认枢轴背离并按云带与EMA200过滤，原多空平仓均用上穿",
    ),
    "基于移动平均线背离策略Moving-Average-Divergence-Strategy.md": (
        "WMADivergence",
        "14日加权均线枢轴与价格常规或隐藏背离，右侧五根确认后交易，原日期函数恒真",
    ),
}


def collect(root: Path):
    require(sha(root) == COMMIT, "Unexpected FMZ revision")
    rows = []
    for path, (name, note) in (
        REVIEWED | STATEFUL | DAILY | FUNCTIONS | PERSISTENT | HISTORY | PENDING
    ).items():
        raw = subprocess.check_output(
            ["git", "-C", str(root), "cat-file", "blob", COMMIT + ":" + path]
        )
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
        if path in PENDING:
            rows.append(pending(source, row))
            continue
        rows.append(
            render(
                source,
                row,
                stateful="history"
                if path in HISTORY
                else "persistent"
                if path in PERSISTENT
                else "functions"
                if path in FUNCTIONS
                else "daily"
                if path in DAILY
                else path in STATEFUL,
            )
        )
    require(len({row["entry"].casefold() for row in rows}) == len(rows), "Duplicate adapter name")
    return {"entries": rows}
