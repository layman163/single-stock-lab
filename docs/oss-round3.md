# 第三批受限 Pine 日线转换

基线 [b5be8b1](https://github.com/layman163/single-stock-lab/commit/b5be8b15c33635f66ce496452d6fae4bc534b6d4) 有 197 个可运行来源。本批新增 16 个，内置 1005 根日线有成交 14 个，无成交 2 个。合计 265 个来源中可运行 213 个，历史排除 52 个。合并历史重复 AST 后为 212 组，有成交 178 组，零成交 34 组。距离 1000 组至少还差 788 组。不同 AST 不能保证所有历史条目语义独立。

## 运行方式

按上游 uv.lock 校验并静态阅读 PyneCore 6.12.1 的 Linux CPython 3.12 wheel（SHA-256 为 `2cd2235458ea35bf3b41b124bb084617b6066c4177b79ab2df04578859814888`）。ScriptRunner 动态加载脚本，含原生扩展依赖，列表模式可向脚本暴露末根信息。直接接入还需要验证流式可见范围、独立经纪模型、依赖白名单和资源限制。本批未安装或运行该引擎。

直接解析固定 Git 对象中的原始 Pine。转换器接受审阅名单中的 v4/v5 单赋值、默认输入、非负历史索引、有限指标和条件市价单。宿主仅做文本和语法树处理。输出仅含固定操作、数字和布尔值组成的信号树。运行模板对每个节点逐根缓存，条件不成立时仍推进指标。EMA 用首个完整窗口均值初始化，RSI 使用 Wilder 平滑，布林标准差用总体口径。未覆盖多周期、时段、外部请求、加仓、止损限价或自定义函数。筛查通过仍须逐条审阅。

隔离工作台按收盘信号下单，下一开盘执行，现金 100000，单边费率 0.05%。反向开仓按净目标反手，同根对旧仓位的平仓不重复下单。保留原目标一股或全部权益设置。前三项满仓按信号收盘价估算整数股，开盘跳空及费用可使买单被拒。仅作日线信号移植，未验证 TradingView 原生逐笔一致性。FMZ 的示例回测周期写在条目中，部分为小时级，所选规则不依赖盘中时段，仅在此按日线采样。

## 来源与实测

[第九分片](../tools/web/static/opensource-strategies-009.json) 含原始 Git 文件 SHA-256、MPL 2.0 声明、作者、修改说明、源链接和回放摘要。FMZ 仓库没有统一许可，只使用代码块明确署名并声明 MPL 2.0 的脚本，文章及回测配置不随库分发。[许可证全文](licenses/MPL-2.0.txt)。

每条经 Bubblewrap 与 seccomp 隔离检查、演示回测及独立重跑。趋势、周期、跳变各 768 根，每组另跑 257 和 513 根，96 次成交与权益前缀精确一致。三组合并的成交时点与方向签名在本批和第二批间无重复。转换器另按去除数值参数和变量名的结构指纹去重。表中合成行情记成交数 / 拒单数。

| 来源 | 作者 | 默认规则 | 演示成交 | 趋势 | 周期 | 跳变 |
|---|---|---|---:|---:|---:|---:|
| [Pine_UHsvM5JR](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/bollinger_band_breakout_UHsvM5JR.pine) | Senthaamizh | 上穿20期布林上轨做多，下穿下轨退出（1.5倍总体标准差） | 2 | 4 / 23 | 4 / 25 | 2 / 26 |
| [Pine_fF9nC8iP](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/donchain_breakout_fF9nC8iP.pine) | Senthaamizh | 上穿前20日最高价开多，下穿前20日最低价退出（默认选项1） | 2 | 4 / 33 | 9 / 29 | 4 / 27 |
| [Pine_Ru7qOVtp](https://github.com/theonetrade/pynecore-strategies/blob/13f6388d7d95144bb828f8881bede77cf2008ea7/assets/strategy/bit-exact/rsi_trend_crypto_Ru7qOVtp.pine) | FieryTrading | RSI14上穿35开多，下穿75退出，紧急退出默认关闭 | 1 | 2 / 18 | 6 / 11 | 4 / 19 |
| [Pine_FMZ_Seasonal](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/Sell-in-May-Buy-in-September-Strategy.md) | DynamicSignalLab | 九月开多、五月平仓 | 7 | 5 / 0 | 5 / 0 | 5 / 0 |
| [Pine_FMZ_Strike](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/三色交叉趋势追踪策略Three-Color-Cross-Trend-Tracking-Strategy.md) | softinterface2000 | 三根同向K线后反向一根，再突破前高或前低反手 | 0 | 10 / 0 | 11 / 0 | 11 / 0 |
| [Pine_FMZ_Histogram](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/MACD长线反转策略MACD-Long-Reversal-Strategy.md) | TheGrindToday | EMA6与26之差减其SMA9，柱值连升两次开多，低于两根前平仓 | 144 | 126 / 0 | 70 / 0 | 124 / 0 |
| [Pine_FMZ_PriorHigh](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于双重指标突破策略Dual-Indicators-Breakthrough-Strategy.md) | hobbiecode | RSI2低于15开多，收盘突破前高平仓 | 149 | 60 / 0 | 53 / 0 | 93 / 0 |
| [Pine_FMZ_BandEMA](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/Bollinger-Bands-EMA-9.md) | D499 | 前收低于当前布林下轨开多，收盘回到EMA9以上平仓 | 0 | 16 / 0 | 20 / 0 | 34 / 0 |
| [Pine_FMZ_DoubleSeven](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/趋势跟踪与均值回归双重优化交易系统Double-Seven-Strategy-Trend-Following-and-Mean-Reversion-Dual-Optimization-Trading-SystemDouble-Seven-Strategy.md) | EdgeTools | 高于200日均线且达七日收盘新低开多，七日收盘新高平仓 | 71 | 8 / 0 | 10 / 0 | 6 / 0 |
| [Pine_FMZ_DualCCI](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/双CCI滤波momentum爆发交易策略Dual-CCI-Filtered-Momentum-Explosion-Trading-Strategy.md) | capam | EMA8穿越SMA26，以均线动量、双CCI和RSI48阈值过滤多空 | 5 | 1 / 0 | 1 / 0 | 2 / 0 |
| [Pine_FMZ_MacdRsi](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/三重指标碰撞策略Triple-Indicator-Collision-Strategy.md) | fangdingjun | 价格、MACD及RSI同在各自EMA20上方做多，反之做空 | 11 | 11 / 0 | 39 / 0 | 33 / 0 |
| [Pine_FMZ_CrossExit](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于EMA均线和RSI指标的量化交易策略EMA-and-RSI-Quantitative-Trading-Strategy.md) | Wallstwizard10 | EMA50与SMA100交叉反手，RSI超买平多、超卖平空 | 20 | 16 / 0 | 12 / 0 | 16 / 0 |
| [Pine_FMZ_TripleCross](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/基于RSI和EMA的趋势突破策略RSI-EMA-Trend-Breakout-Strategy.md) | BrendanW98 | EMA9和21交叉且价格及两线同侧于EMA55入场，RSI从极值回穿至中线前退出 | 10 | 2 / 0 | 18 / 0 | 8 / 0 |
| [Pine_FMZ_TwoVotes](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/融合MACDRSI和RVOL的量化交易策略Quantitative-Trading-Strategy-Integrating-MACD-RSI-and-RVOL.md) | BobBarker42069 | RSI、MACD柱与相对量三个交叉中至少两个同时触发则反手 | 7 | 3 / 0 | 1 / 0 | 4 / 0 |
| [Pine_FMZ_BandReturn](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/Bollinger-Bands与RSI组合交易策略Bollinger-Bands-and-RSI-Combination-Trading-Strategy.md) | samuelarbos | 价格上穿下轨且RSI超卖做多，下穿上轨且超买做空 | 12 | 9 / 0 | 11 / 0 | 6 / 0 |
| [Pine_FMZ_Stack](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/多重均线趋势跟踪交易策略-Multi-EMA-Trend-Following-Trading-Strategy.md) | banyat6913 | 三EMA排列时价格穿越中线入场，中慢线反向交叉退出 | 18 | 8 / 0 | 4 / 0 | 12 / 0 |

## 候选规模和限制

- 复查[第二批余项](oss-round2.md)中 28 份信号和 63 份订单脚本，3 份信号通过转换，订单脚本均未通过。按去除行注释后关键词统计，订单组中 55 份含 strategy.exit，43 份出现 stop 或 limit 参数，48 份有重新赋值。这些分类可重叠。不能直接以日线收盘退出替换盘中止损。
- [FMZ](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801) 固定版本 5807 个文件。1314 段包含 MPL、署名和 entry 文本的围栏代码中，保守筛查留下 93 段，23 段通过语法检查，选入 13 段。其余含重复的 racer8 和 Donchain、重复文章、均线变体、参数下限冲突、二元期权和同根反手再平仓等待核规则。粗筛的 1221 段复杂代码不能计入可用数量。全体 1314 段按去注释后首次匹配的关键词分组，外部或时段相关 291，退出与特殊订单 501，日期 148，函数或重赋值 196，三元表达式 72，其余 106。扩展订单和有状态计算可能覆盖数百段，仍需逐份确认许可、数据依赖和交易语义。
- 其他固定树只做规模和目录审计。[QuantConnect Research](https://github.com/QuantConnect/Research/tree/d89cf67bc37bc032f0de47089e16d825bcd8a65f) Apache 2.0 共 27 份笔记本，含配对、组合、绘图及双语言重复。[Zipline](https://github.com/quantopian/zipline/tree/014f1fc339dc8b7671d29be2d85ce57d3daec343/zipline/examples) Apache 2.0 有 6 个示例脚本，主要为持有、双均线和多资产。[Jesse](https://github.com/jesse-ai/example-strategies/tree/7c91e0a37bf62165790120d730442e4f6eb00364) MIT 有 11 个顶层策略包及 8 个嵌套副本，已有适配历史。[backtesting.py](https://github.com/kernc/backtesting.py/tree/ca2e2611621e472542ba90f7243a1fa06a7d7108/doc/examples) AGPL 3.0 有 5 对教程和脚本。[NautilusTrader](https://github.com/nautechsystems/nautilus_trader/tree/50fb8118695f4a4765456d95143cf24f60cae038/examples/backtest) LGPL 3.0 有 21 个 Python 回测示例，多见盘口、外汇和 EMA 演示。[vectorbt](https://github.com/polakowo/vectorbt/blob/68f943b5fe6bc35427124b0b9c62e41dcf6dad69/LICENSE.md) 有 Commons Clause 附加条件，未引入。以上目录均未按示例数量计为策略。

## 复现

准备与来源链接一致的四个 checkout。在隔离工作台可用的云容器内执行。验证时使用新的结果文件。publish 会跳过已收录的规则。

```sh
python tools/scan_pine_subset.py /path/to/pynecore-strategies /path/to/fmz inventory.json --candidates pending.json
python tools/validate_bulk_strategy_catalog.py validate pending.json --results verified.jsonl --workers 3
python tools/validate_bulk_strategy_catalog.py publish --results verified.jsonl --workers 4
python tools/audit_port_sources.py /path/to/pynecore-strategies /path/to/vnpy_ctastrategy /path/to/ta4j /path/to/fmz
```

## 云端验收记录

核心 81 项通过。工作台 271 项中 270 项通过，Windows DPAPI 专用项跳过。另在云端回环地址读取工作台目录并逐一向 `/api/studio` 提交 16 份新增规则，全部返回 HTTP 200，均为 1005 根，成交笔数与表一致。随后修正重复验证时拒单提示重复追加的问题，仅变更展示文本和对应分片摘要。三条有拒单的记录均重新隔离回放，逐字段一致，目录专项 6 项通过。前三条在演示行情各有 30 次拒单或保证金不足。
