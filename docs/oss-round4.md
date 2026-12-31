# 第四批日线策略验收

从 [74d6544](https://github.com/layman163/single-stock-lab/commit/74d6544df950e83874288d882c59b33362804e02) 新增 17 个 FMZ 来源，全部在工作台演示行情成交。现有 282 个来源，230 个可运行（196 个演示有成交、34 个零成交），另有 52 个历史排除项。沿用历史 ID，合并原有重复可执行 AST 后为 229 组（195 有成交、34 零成交），离 1000 至少还差 771 组。AST 与有限行情的交易差异都无法证明任意两条规则在所有市场条件下独立。

## 筛选与许可

[FMZ 固定版本](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801) 未统一授权。只移植逐段明确声明 MPL 2.0 并带有原作者的 Pine 规则，保留通知、修改说明和[许可证](licenses/MPL-2.0.txt)。[分片 010](../tools/web/static/opensource-strategies-010.json) 记录源 Markdown Git 对象完整字节的 SHA-256、GitHub 链接、原示例周期、适配代码和验证摘要。未转发文章、外部交易服务或账户设置。

1314 个带许可、署名和 entry 文本的 FMZ 代码段中，第四批语法解析通过 44 段。12 段已收录，17 段通过复核新增。另 15 段含重复、简单均线变体、同根反手再平仓、四小时和二元期权专用、输入默认值与下限冲突等情况，暂不收录。未通过的 1270 段仅表示本版解析受限。543 段首先触发三元语法限制，包括多层、内嵌及显示语句，不能据此推算可增加的数量。第二批清单 28 份信号、63 份订单也复跑了新语法，只有两份历史信号通过，无新增。上一批转换器仍可原样重建历史目录。

宿主仅解析文本和语法树，不导入上游代码。按人工核对的固定路径生成限定操作图，再走原工作台 Bubblewrap 和 seccomp。只允许已到达的日线，保护单不基于收盘价伪造成交。排除动态外部数据、盘中时段和未映射撮合逻辑。部分 FMZ 示例曾以小时线运行，入选规则不依赖盘中时钟，按日线采样会改变交易结果。

## 订单与因果证据

- 日线收盘计算，市价单次日开盘执行。采用工作台初始资金 100000 和单边费率 0.05%。日期仅接受零点日历常量，按行情日期比较。TimedFast 在日期门槛前无成交，门槛后每次十股。ConfirmedPivot 与 EmaSide 沿用原 100% 权益设置，演示中分别拒单 207 和 417 次，受开盘价格与交易成本影响显著。
- GChannel 同时保存前根两轨，用上根差值计算新轨，按穿越距今根数与 EMA 决定多空。仅支持每根写入一次的递推和不含状态函数的简单条件分支。枢轴须等右侧窗口全部到达后才可读取。QuickPivot 对 513 根跳变行情逐笔核对确认时点和次日反手数量。
- StochLayers 的随机 RSI 平滑线上穿触发线且两项都在低位时加一股，最多三次，达到退出阈值整仓清空。周期样本前四笔分别在索引 141、181、218、232 成交，数量为 +1、+1、+1、−3。
- DipBracket 的入场单成交后，在该日收盘挂出两笔互斥卖单，下一交易日起有效。买入价减两倍或加一倍前 15 根真实波幅均值，价格在买入时冻结。使用 Backtrader Stop 与 Limit，一笔成交撤销另一笔。若早于波幅预热完成买入，原公式冻结空值，该仓可能一直没有保护单。周期样本出现一次买入且没有退出。演示中 167 笔成交含两类保护单，83 笔互斥撤销。
- [测试](../tools/web/tests/test_stateful_pine.py) 固定买入价 96，波幅均值 2.2。买入日虽穿过两个阈值，保护单尚未生效。次日分别检验限价 98.2、向上跳空 100、止损 91.6、向下跳空 90、双触发先检查止损 91.6。日线无法确定真实盘中路径，平台顺序可能与 TradingView 不同。暂不支持盘中即时挂单、移动止损、部分止盈、多空混合加仓和任意限价开仓。
- 17 条均经演示回放、独立重新验收及三种各 768 根合成行情回测。每种另跑 257 和 513 根，102 次逐笔成交及逐根权益前缀比较通过。合并三种行情的成交时点与方向签名和此前两批带签名的记录均无碰撞。尚未在 TradingView 做逐笔比对。

## 日线成交数与拒单数

每格为成交 / 拒单。全部 17 条通过云端回环 HTTP 读取工作台目录并逐条提交到 `/api/studio`，返回 200、1005 根，演示成交数与拒单数均与分片相同。

| 源链接 | 署名 | 规则 | 演示 | 趋势 | 周期 | 跳变 |
|---|---|---|---:|---:|---:|---:|
| [Pine_FMZ_TimedFast](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于SMA指标的短中期趋势跟踪策略Short-Mid-Term-Trend-Following-Strategy-Based-on-SMA-Indicators.md) | Geduldtrader | 2009年2月起SMA3上穿50开多，下穿40或价格下穿50退出 | 20 / 0 | 7 / 0 | 39 / 0 | 29 / 0 |
| [Pine_FMZ_TripleSlope](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/三重移动平均线交叉系统Triple-Moving-Average-Crossover-System.md) | dongyun | SMA9高于18且SMA4上行做多，反向条件仅在有多仓时反手 | 12 / 0 | 15 / 0 | 39 / 0 | 33 / 0 |
| [Pine_FMZ_FiveLow](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/反转低点反弹策略Low-Point-Rebound-Strategy.md) | hobbiecode | 收盘破前五日低位做多，RSI2高于50或信号已满五根退出 | 157 / 0 | 104 / 0 | 110 / 0 | 98 / 0 |
| [Pine_FMZ_EightRun](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/八日扩展运行策略Eight-Day-Extended-Run-Strategy.md) | Marcuscor | 单侧持续超过八根后逆向穿越SMA5入场，距该信号超过十根退出 | 50 / 0 | 61 / 0 | 71 / 0 | 41 / 0 |
| [Pine_FMZ_DualRSI](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/RSI双叉反转策略RSI-Dual-Cross-Reversal-Strategy.md) | email_analysts | RSI5与11严格交叉，前根RSI6超卖或超买过滤反手 | 12 / 0 | 9 / 0 | 36 / 0 | 18 / 0 |
| [Pine_FMZ_HighLowDate](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于SMA的多空策略SMA-Based-Dual-Thrust-Strategy.md) | AlanAntony | 2015年6月起突破高低均线反手，两侧均按高价均线偏移1%平仓 | 62 / 0 | 25 / 0 | 51 / 0 | 54 / 0 |
| [Pine_FMZ_Reversal123](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于123点位反转的动态持仓期策略-Dynamic-Holding-Period-Strategy-Based-on-123-Point-Reversal-Pattern.md) | EdgeTools | 五根高低点形态做多，距最近信号七根或回到SMA200退出 | 221 / 0 | 66 / 0 | 60 / 0 | 74 / 0 |
| [Pine_FMZ_ConfirmedPivot](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于支撑阻力突破的趋势追踪策略Trend-Following-Strategy-Based-on-Pivot-Point-Breakout.md) | Yo_adriiiiaan | 左右各十根确认高低枢轴，收盘突破上一根已知枢轴开多或退出 | 10 / 207 | 3 / 1 | 3 / 7 | 6 / 16 |
| [Pine_FMZ_PercentB](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/布林带超买超卖策略-Bollinger-Band-Overbought-Oversold-Strategy.md) | EdgeTools | SMA200上方且连续三根布林百分比低于0.2做多，高于0.8平仓 | 9 / 0 | 4 / 0 | 2 / 0 | 2 / 0 |
| [Pine_FMZ_StochLayers](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/多层级超买超卖震荡买入策略-Multi-Level-Oversold-Oscillator-Buy-Strategy.md) | aeperalta | 双随机低位且随机RSI金叉分批买入，随机RSI平滑值达99清仓 | 21 / 0 | 16 / 0 | 19 / 0 | 18 / 0 |
| [Pine_FMZ_DipBracket](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/低吸多头追踪止盈止损策略Buying-dips-with-take-profit-and-stop-loss.md) | racer8 | 跌破前七根最低价开多，按买入前15根真实波幅均值固定两倍止损与一倍止盈 | 167 / 0 | 98 / 0 | 1 / 0 | 78 / 0 |
| [Pine_FMZ_GChannel](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/双均线价格通道交易策略Dual-Moving-Average-Price-Channel-Trading-Strategy.md) | paparegier | 递推收缩上下轨，比较两侧穿越距今根数，EMA20反向过滤多空 | 10 / 0 | 7 / 0 | 21 / 0 | 9 / 0 |
| [Pine_FMZ_DualExit](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/EMA-SMA-均线交叉-动量指标-EMA-SMA-Moving-Average-Crossover-Momentum-Indicator.md) | Target2026 | EMA9上穿SMA30开多，下穿SMA30或SMA50退出 | 18 / 0 | 9 / 0 | 39 / 0 | 27 / 0 |
| [Pine_FMZ_AtrChannel](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于ATR通道突破的量化交易策略An-ATR-Channel-Breakout-Quantitative-Trading-Strategy.md) | omererkan | 突破SMA150上下四倍ATR30反手，回穿中线退出 | 20 / 0 | 13 / 0 | 21 / 0 | 13 / 0 |
| [Pine_FMZ_QuickPivot](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/自动支撑-阻力策略Auto-S-R-Breakout-Strategy.md) | lukaRT | 以收盘枢轴确认五根前支撑阻力，收盘上穿支撑做多或下穿阻力做空 | 10 / 0 | 6 / 0 | 5 / 0 | 5 / 0 |
| [Pine_FMZ_EmaSide](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/EMA均线收盘策略EMA-Close-Strategy.md) | x11joe | 收盘及EMA8、13、21同侧于EMA55时多空反手 | 2 / 417 | 4 / 160 | 27 / 45 | 1 / 199 |
| [Pine_FMZ_DeviationExit](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于相对强弱指数RSI和滑动平均SMA的波动率标准差DEV交易策略-Standard-Deviation-DEV-Trading-Strategy-Based-on-Relative-Strength-Index-RSI-and-Simple-Moving-Average-SMA.md) | tmalvao | RSI极值配合标准差外轨回穿开仓，内轨反穿或RSI反向极值退出 | 53 / 0 | 23 / 0 | 39 / 0 | 17 / 0 |

## 复现

在原隔离工作台就绪后，使用固定 checkout 和全新结果路径。已存在的规则发布时自动跳过。

```sh
python tools/scan_pine_subset.py /path/to/pynecore-strategies /path/to/fmz inventory.json --stateful --candidates pending.json
python tools/validate_bulk_strategy_catalog.py validate pending.json --results verified.jsonl --workers 3
python tools/validate_bulk_strategy_catalog.py publish --results verified.jsonl --workers 4
python tools/audit_port_sources.py /path/to/pynecore-strategies /path/to/vnpy_ctastrategy /path/to/ta4j /path/to/fmz
python -m unittest discover -s tools/web/tests -p test_stateful_pine.py -v
```

云端核心 81 项通过。工作台 277 项中 276 项通过，Windows DPAPI 专用测试跳过。六项状态与订单专项测试单独重跑通过，包括 GChannel 与直接递推逐笔对比。第二至第四批共 51 条来源按固定 Git 对象重建审计通过。收紧解析约束后重新筛选，17 条候选与实际送验文件逐字节相同。
