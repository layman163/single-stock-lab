# 第五批受限 Pine 转换和成交核验

从 [f1f93a9](https://github.com/layman163/single-stock-lab/commit/f1f93a95c0d7c778d5d3a0c5797fa119ee6ab74e) 继续。数据源为 [FMZ 固定版本](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801)。仅采用带明确 Mozilla Public License 2.0 和作者声明的 Pine 代码块，不将许可扩展到周边文章。目录保留原链接、原作者、[MPL 全文](licenses/MPL-2.0.txt)链接、修改说明与整份 Git 文件原始字节 SHA-256。

## 同一批输入的静态对照

分类沿用第三批的去注释后关键词首匹配顺序。通过仅表示解析器可构建表达式，不表示通过许可、交易规则或隔离验收。

| 类别 | 总段数 | 第四批语法通过 | 其中已收录 | 第五批语法通过 | 本批通过 | 演示有成交 |
|---|---:|---:|---:|---:|---:|---:|
| 外部或时段 | 291 | 0 (0%) | 0 | 0 (0%) | 0 | 0 |
| 订单 | 501 | 1 (0.2%) | 1 | 4 (0.8%) | 2 | 2 |
| 日期 | 148 | 2 (1.4%) | 2 | 14 (9.5%) | 7 | 7 |
| 状态或函数 | 196 | 4 (2.0%) | 3 | 6 (3.1%) | 1 | 1 |
| 三元条件 | 72 | 6 (8.3%) | 4 | 16 (22.2%) | 11 | 11 |
| 其他 | 106 | 31 (29.2%) | 19 | 50 (47.2%) | 15 | 11 |
| 合计 | 1314 | 44 (3.3%) | 29 | 90 (6.8%) | 36 | 32 |

两版解析器分别静态筛查同一批 Git 文件。上一批通过且未收录的 15 段均已审查过。新语法通过的 90 段中，27 段已收录，27 段因重复、普通均线模板、混合订单、时段设定或语义歧义未纳入。例子包括相同布林突破稿、同一 G 通道的均线参数替换、TAM 日内脚本和仅加日期门槛的已有 EMA 规则。另有一条滚动 ATR 交叉初测可成交，核对后与 Pine_NsD6sRKu 交易逻辑高度重合，已排除。各轮导入器分开保留，旧版本支持的语句无需通过新语法才能复现。未找到 50 条同时满足条件的新增规则。

## 对应关系与限制

- 从 Git 读取源码，仅做语法分析。表达式节点限定为已实现运算、布尔与数值。默认开关可折叠，动态条件分支禁止新增有状态调用。预处理剔除未引用的单行赋值和显示语句，不向宿主导入上游模块。入库仍受审阅路径名单限制。可解析的 Pine 版本范围为 v4 至 v6 的有限子集。
- 新支持了嵌套条件、固定日期、简单布尔触发标记、累积量价、真实波幅平滑、超级趋势、线性回归与方向指标等。日期按日线标签比较，零点严格大于会排除同一标签。原始脚本声明但未用于交易的日期不额外施加。FMZ 示例中部分采样周期较短，只收录不依赖特定时段的逐根逻辑。日线重采样会改变结果。
- 市价信号收盘确定，下一开盘撮合。原 100% 目标仓位保留，按信号日收盘价格估算整数股，费用与跳空可能造成大量拒单。工作台按净目标反手，同根旧仓平仓和反向开仓不重复下单。没有验证与 TradingView 原生逐笔一致性。
- SqueezeShort 和 MeanBracket 仅在确认持仓的收盘时点挂出固定百分比 Stop 和 Limit 互斥订单，下一根起有效。空仓时不预挂，不以收盘退出替代保护单。工作台双触发先检查止损，跳空按经纪模拟器执行。日线不能辨认真实盘中路径。未支持入场当根立即生效的保护、动态改单、分批止盈及任意交易时段。
- [专项测试](../tools/web/tests/test_daily_pine.py) 包括固定仓位方向检查、拒绝非固定保护价、向前引用、外部数据和错误时段。用独立最小二乘公式比对回归信号成交，用每日开高低逐笔检验空头回补价格及触发顺序。

## 历史信号合并

保留各来源的 ID、适配器、默认值和历史结果，只在汇总中按已核对的可执行代码摘要合并。原 Backtrader 两条 LongShortStrategy 仍按相同 AST 计一次。另核对下列两组。

- racer8 的 Pine_AHxkEMXm 和 Pine_FMZ_DipBracket 均在收盘跌破前七日低点后买入，并按买入前平均波幅冻结止盈止损。波幅长度和止盈倍数等设置不同。
- BobBarker42069 的 Pine_7GmXKfig 和 Pine_FMZ_TwoVotes 使用完全相同的三项信号及两票门槛。前者仅允许做多，后者允许反向开空。这里保守按一组信号统计，两种订单行为仍可分别选择。

四份适配器均按原文 SHA-256 锁定同源关系，避免不同 Python 版本的 AST 字段差异影响合并。代码与有限样本交易迹线无法证明所有历史规则在任意行情下彼此独立。这些数字仅用于目录审核，无成交和大量拒单均不构成策略质量证据。

## 验收数据

36 条全部通过原工作台 Bubblewrap 和 seccomp 隔离检查及 1005 根日线重跑。演示有成交 32 条，零成交 4 条。PowerStoch 仅一笔成交并有 28 次拒单，MeanBracket 有 18 笔成交和 53 次拒单。未修改原仓位。趋势、周期、跳变各 768 根，每种另跑 257 和 513 根，216 次成交与逐根权益前缀完全一致。每条在至少一种合成行情上有成交。新旧带摘要的 87 条记录中，三组合并的成交时点与方向摘要无碰撞。

累计 318 个来源，其中 266 个可运行（228 个演示有成交，38 个零成交），另有 52 个历史未兼容。按原 AST 口径为 265 组，纳入上述两对同源信号后为 263 组（225 个演示有成交，38 个零成交）。第四批基线按相同口径为 227 组。距离 1000 组至少还差 737 组。

[第 11 分片](../tools/web/static/opensource-strategies-011.json)保存每个条目的源码哈希、撮合说明和回放摘要。表中数字为成交笔数 / 拒单次数。

| 来源 | 作者 | 默认信号 | 演示 | 趋势 | 周期 | 跳变 |
|---|---|---|---:|---:|---:|---:|
| [Pine_FMZ_VolumeBasis](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/多指标趋势动量交易策略基于布林带相对强弱与交易量的综合量化交易系统-Multi-Indicator-Trend-Momentum-Trading-Strategy-A-Comprehensive-Quantitative-Trading-System-Based-on-Bollinger-Bands-RSI-and-OBV.md) | ahmetkaratas4238 | 收盘高于布林中线、RSI高于50且OBV均线走强买入，低于下轨退出 | 12 / 0 | 9 / 0 | 37 / 0 | 25 / 0 |
| [Pine_FMZ_LaggedCloud](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/平均最高最低波动交易策略Average-Highest-High-and-Lowest-Low-Swinger-Strategy.md) | exlux99 | 同时比较快慢区间中点及滞后26根的两条云线，多空反手 | 11 / 0 | 9 / 0 | 27 / 0 | 19 / 0 |
| [Pine_FMZ_MixedMACD](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/一个简单高效的MACD量化交易策略MACD-Crypto-Trading-Strategy.md) | SoftKill21 | 按默认开关用两条简单均线之差与指数信号线比较，柱值正负决定多空 | 37 / 0 | 41 / 0 | 39 / 0 | 43 / 0 |
| [Pine_FMZ_RsiMemory](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/RSI金叉死叉策略RSI-Crossover-Strategy.md) | xaurr | RSI5的EMA20和EMA50交叉后持续保留最近方向 | 38 / 0 | 19 / 0 | 38 / 0 | 28 / 0 |
| [Pine_FMZ_VortexFlow](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于ATREOM和VORTEX的长线趋势策略ATR-EOM-and-VORTEX-Based-Long-Trend-Strategy.md) | SoftKill21 | ATR与平滑值、简易波动指标及双向涡旋均值同时确认后开平多仓 | 12 / 0 | 15 / 0 | 37 / 0 | 29 / 0 |
| [Pine_FMZ_ConfirmedMix](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/均线交叉牛市支撑带策略-EMA-SMA-Crossover-Bull-Market-Support-Band-Strategy.md) | rodrinverte | EMA21与SMA20交叉以收盘涨跌确认入场，反向交叉直接平仓 | 20 / 0 | 32 / 0 | 38 / 0 | 39 / 0 |
| [Pine_FMZ_CloudDates](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于一目均衡表的比特币交易策略Bitcoin-Trading-Strategy-Based-on-Ichimoku-Cloud.md) | Alferow | 三组高低区间构成两组平均线交叉，2020与2025年元旦之间开平多仓 | 54 / 0 | 7 / 0 | 13 / 0 | 9 / 0 |
| [Pine_FMZ_ExtremeDI](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/DMI乘数均线交易策略DMI-Moving-Average-Trading-Strategy.md) | email_analysts | 十一期正负方向指标一侧低于10另一侧高于40时逆向入场 | 12 / 0 | 7 / 0 | 8 / 0 | 4 / 0 |
| [Pine_FMZ_CloudSMI](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/一目均衡动力指数策略Ichimoku-Oscillator-with-Stochastic-Momentum-Index-Strategy.md) | manoharbauskar | 中间价均线振荡值和双重平滑随机动量相对信号线共同决定方向 | 11 / 0 | 9 / 0 | 37 / 0 | 23 / 0 |
| [Pine_FMZ_SmoothedCost](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于均差平滑的趋势跟踪策略Trend-Following-Strategy-Based-on-Smoothed-Deviation.md) | dead0001ing1 | 五日区间中点减20日均价后平滑五期，按正负值反手 | 22 / 0 | 15 / 0 | 40 / 0 | 34 / 0 |
| [Pine_FMZ_PowerStoch](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/指数平滑随机指标异动策略Exponential-Smoothed-Stochastic-Oscillator-Strategy.md) | faytterro | 按指数变换14日随机值，上穿20或下穿80反手 | 1 / 28 | 3 / 20 | 1 / 21 | 2 / 38 |
| [Pine_FMZ_BearMomentum](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/动量指标与恐慌指数交叉策略Momentum-and-Fear-Index-Crossover-Strategy.md) | gary_trades | 50日价差低于负五做空，价差上穿恐慌指标平仓，原日期变量未参与下单 | 11 / 0 | 8 / 0 | 34 / 0 | 18 / 0 |
| [Pine_FMZ_FastPullback](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/智能型指数均线交易策略优化系统-Intelligent-Exponential-Moving-Average-Trading-Strategy-Optimization-System.md) | Jerryorange | 顺EMA9与21趋势，价格穿越快线入场，反穿退出 | 117 / 0 | 41 / 0 | 20 / 0 | 94 / 0 |
| [Pine_FMZ_CumulativeFade](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/VWAP标准差回归均值交易策略-VWAP-Standard-Deviation-Mean-Reversion-Trading-Strategy.md) | jklonoskitrader | 从样本首根累计量价均线，向外突破标准差带逆向开仓，回归均线退出 | 21 / 0 | 7 / 0 | 9 / 0 | 10 / 0 |
| [Pine_FMZ_RsiCrossGuard](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/双均线交叉结合RSI动量优化交易策略-Dual-Moving-Average-Crossover-with-RSI-Momentum-Enhancement-Strategy.md) | McTunT | 双EMA交叉，RSI未超买才做多、未超卖才做空 | 23 / 0 | 10 / 0 | 39 / 0 | 21 / 0 |
| [Pine_FMZ_ThirdBody](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/利用双均线反转策略Dual-Moving-Average-Reversal-Strategy.md) | stormis | 连续三根同向且实体占比达标时逆向入场，空头另需低于均线，以前高低点退出 | 95 / 0 | 22 / 0 | 47 / 0 | 18 / 0 |
| [Pine_FMZ_RegressionTrend](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/大趋势指标多头策略Major-Trend-Indicator-Long.md) | jensenvilhelm | 2001年6月18日起比较两层区间回归与短长收盘回归，条件失效平多 | 22 / 0 | 13 / 0 | 37 / 0 | 27 / 0 |
| [Pine_FMZ_Chaloke](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/趋势跟踪移动平均指标策略Moving-Average-Trend-Tracking-Strategy.md) | ceyhun | 三日收盘新高决定均线用当期或前期价格，ATR调整后短中交叉开多，短长或价格跌破反手 | 27 / 0 | 10 / 0 | 40 / 0 | 30 / 0 |
| [Pine_FMZ_BreakoutAge](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于突破止损反转策略Breakout-Reversal-Strategy-with-Stop-Loss.md) | All_Verklempt | 突破前百根最高收盘开多，距最后一次突破25根平仓，原日期输入未参与下单 | 10 / 0 | 7 / 0 | 11 / 0 | 7 / 0 |
| [Pine_FMZ_RelativePop](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/相对量指标策略The-Relative-Volume-Indicator-Strategy.md) | gary_trades | 相对量超过1.5并伴随RSI突破入场，RSI回落或回升退出 | 0 / 0 | 12 / 0 | 16 / 0 | 12 / 0 |
| [Pine_FMZ_SixRsi](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于RSI均值回归的交易策略RSI-Average-Reversion-Trading-Strategy.md) | exlux99 | 六种价格的RSI50均值穿越中线反手，触及两侧退出阈值平仓 | 30 / 0 | 23 / 0 | 40 / 0 | 28 / 0 |
| [Pine_FMZ_PriceConfirmed](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于双均线交叉的趋势跟踪自适应策略-Adaptive-Trend-Following-Strategy-Based-on-Dual-EMA-Crossover-System.md) | BFXGold | EMA10与20交叉且收盘同侧确认才反手 | 23 / 0 | 10 / 0 | 39 / 0 | 27 / 0 |
| [Pine_FMZ_TrendEnvelope](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/布林带反转趋势策略Bollinger-Bands-Reversal-Trend-Strategy.md) | Aayonga | 整条波动带位于长均线同侧时上穿对应轨道入场，外轨或长期均线触发退出 | 0 / 0 | 6 / 0 | 0 / 0 | 12 / 0 |
| [Pine_FMZ_SuperStack](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于超趋势的5日10日20日均线交叉策略Strategy-Based-on-5-10-20-Day-EMA-Crossover-Using-Super-Trend-Confirmation.md) | aadilpatel07 | 三EMA排列与超级趋势方向共同确认反手 | 24 / 0 | 11 / 0 | 40 / 0 | 26 / 0 |
| [Pine_FMZ_SlowStoch](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于随机指标交叉的交易策略Stochastics-Crossover-Trading-Strategy.md) | utanico | 随机值先后平滑21根，以快慢线相对位置反手，原日期过滤开关恒真 | 35 / 0 | 25 / 0 | 36 / 0 | 26 / 0 |
| [Pine_FMZ_TripleGate](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/多均线趋势交叉三重过滤交易策略-Triple-Moving-Average-Cross-Filter-Trading-System.md) | Vezpa | 快慢SMA上穿且两线在长期SMA之上开多，反向且两线在长期线下退出 | 0 / 0 | 0 / 0 | 7 / 0 | 1 / 0 |
| [Pine_FMZ_WaveFilter](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/动态跟踪型波浪趋势策略-Dynamic-Wave-Trend-Tracking-Strategy.md) | mojomarv | 双平滑波动指标从极端区回穿且趋势同向入场，反向回穿退出 | 0 / 0 | 2 / 0 | 0 / 0 | 1 / 0 |
| [Pine_FMZ_SmoothedRSI](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/修正相对强弱指数趋势跟踪策略-Modified-Relative-Strength-Index-Trend-Following-Strategy.md) | YogirajDange | 对EMA13计算RSI14，再与自身EMA5交叉反手 | 73 / 0 | 22 / 0 | 39 / 0 | 47 / 0 |
| [Pine_FMZ_AtrMidpoint](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/EMA动态趋势追踪交易策略-EMA-Dynamic-Trend-Following-Trading-Strategy.md) | Maboi_q | 前期区间中点EMA的ATR带与极值交叉，叠加平滑高点卖线反手 | 10 / 0 | 7 / 0 | 3 / 0 | 7 / 0 |
| [Pine_FMZ_FibCandles](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于斐波那契平均K线和移动平均线的量化交易策略Fibonacci-Average-Candle-with-Moving-Average-Strategy-for-Quantitative-Trading.md) | SoftKill21 | 斐波那契间隔平均K线形态结合九条均线均值过滤开平多仓 | 12 / 0 | 9 / 0 | 31 / 0 | 23 / 0 |
| [Pine_FMZ_SuperRsi](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/Supertrend结合RSI的量化交易策略Supertrend-Combined-with-RSI-Quantitative-Trading-Strategy.md) | alorse | 超级趋势转多入场，RSI超过72或趋势转空退出，默认禁用空头 | 40 / 0 | 12 / 0 | 40 / 0 | 22 / 0 |
| [Pine_FMZ_MultipleCross](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于多重指标的趋势追踪策略Trend-Tracking-Strategy-Based-on-Multi-indicator.md) | lepstick-TC | 多均线同侧且收盘穿越布林轨和中线、短长RSI同步交叉反手，开盘穿越另一轨退出 | 2 / 0 | 6 / 0 | 4 / 0 | 7 / 0 |
| [Pine_FMZ_ConnorsReentry](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于移动平均线和相对强弱指数的量化交易策略Force-Breakthrough-Strategy.md) | JoseMetal | 长短EMA各侧配合RSI2从极端回穿入场，收盘重回短线另一侧退出 | 68 / 0 | 16 / 0 | 22 / 0 | 26 / 0 |
| [Pine_FMZ_SqueezeShort](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/双重动量挤压交易系统SMIUBS指标组合策略-Dual-Momentum-Squeeze-Trading-System-SMIUBS-Indicator-Combination-Strategy.md) | algostudio | 双平滑区间动量走弱且跌破14均线做空，按持仓均价上方2.5%止损和下方0.4%止盈 | 24 / 0 | 20 / 0 | 34 / 0 | 44 / 0 |
| [Pine_FMZ_MeanBracket](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于动量均线反转策略Momentum-Moving-Average-Reversal-Strategy.md) | Coinrule | 价格高于SMA9且RSI低于40开多，按持仓均价下方1.5%止损与上方3%止盈，原日期函数恒真 | 18 / 53 | 4 / 24 | 10 / 25 | 4 / 34 |
| [Pine_FMZ_RsiFlag](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于多重EMA和RSI的趋势追踪策略Multi-EMA-and-RSI-Trend-Following-Strategy.md) | Ravikant_sharma | 1990至2043年内两组EMA任一上穿且平滑价格RSI强势做多，按原收盘条件退出 | 14 / 0 | 8 / 0 | 12 / 0 | 10 / 0 |

全部 36 条均通过云端临时回环 HTTP 服务从工作台目录读取，并经 /api/studio 逐条回测。返回状态 200、1005 根行情、成交及拒单次数与分片相符。另独立重跑的 108 份完整合成行情摘要和发布结果完全相同。第二至第五批 87 条带哈希记录均通过固定 Git 对象重新生成审计。

## 复现

在云端准备对应的固定 Git checkout 和现有隔离工作台。使用新文件保存检查点。重新发布时会跳过已收录规则。

```sh
python tools/scan_pine_subset.py /path/to/pynecore-strategies /path/to/fmz inventory.json --daily --candidates pending.json
python tools/validate_bulk_strategy_catalog.py validate pending.json --results verified.jsonl --workers 3
python tools/validate_bulk_strategy_catalog.py publish --results verified.jsonl --workers 4
python tools/audit_port_sources.py /path/to/pynecore-strategies /path/to/vnpy_ctastrategy /path/to/ta4j /path/to/fmz
python tools/verify_fmz_http.py
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```

云端核心测试 81 项通过，工作台 282 项中 281 项通过，Windows DPAPI 专项跳过。改用适配器原文摘要锁定同源关系后，目录专项 6 项、第五批专项 5 项、全部 36 条 HTTP 回放再次通过。Python 3.12 和 3.13 的汇总均为 263 组。
