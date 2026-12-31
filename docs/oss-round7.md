# 第七批 Pine 持久状态与日线成交核验

从 [2793717](https://github.com/layman163/single-stock-lab/commit/27937179866dbf3f2d96bb31d5cba1bd6f68cb0a) 开始，在独立云端分支验证。新增 FMZ 21 条、Pine 存档 1 条。22 条均通过隔离工作进程与工作台 HTTP 回放。20 条在 1005 根演示行情成交，2 条只在合成行情成交。演示共有 1096 笔成交、26 次拒单或保证金不足。合成行情三组完整回放共有 2290 笔成交。

累计 359 个来源，52 个排除，307 个可回测，其中 265 个演示有成交、42 个无成交。合并相同可执行 AST 后为 306 条，再沿用第五批两组历史家族合并，**保守计数 304 条规则，262 条演示有成交、42 条无成交**。距 1000 尚差 696 条。去重结果受人审和行情覆盖范围限制，不能证明所有规则在任意输入上互异。

## 静态筛查

[FMZ](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801) 与 [Pine 存档](https://github.com/trading-developer/tradingview-pine-scripts/tree/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800) 均从固定 Git 对象读取。限定逐文件明确 MPL-2.0 的脚本正文，校验署名、许可通知和来源链接，存档另要求页面作者与脚本署名吻合。原始文件 SHA-256、适配器、署名、撮合说明和回放摘要保存在 [第 14 分片](../tools/web/static/opensource-strategies-014.json) 和 [第 15 分片](../tools/web/static/opensource-strategies-015.json)。

第六批解析器剔除已通过、首个错误为外部或日内依赖的文件后，两库各剩 899 和 357 段。去单行注释后，分别有 293 和 87 段含 var，486 和 187 段含重新赋值，322 和 143 段含函数箭头。类别重叠。FMZ 状态组上轮有 54 段语法错误、43 段函数体超出范围。订单组有 93 段语法错误、55 段不支持的函数体、53 段三元位置错误。优先支持跨日标量与限定的局部递推，保留原有编译路径和历史摘要。

| 来源和首个匹配类别 | 输入 | 第六批语法 | 持久状态语法 | 两版并集 | 本次收录 |
|---|---:|---:|---:|---:|---:|
| FMZ 外部或时段 | 291 | 0 | 0 | 0 | 0 |
| FMZ 订单 | 501 | 6 | 6 | 7 | 1 |
| FMZ 日期 | 148 | 20 | 24 | 24 | 2 |
| FMZ 状态或函数 | 196 | 11 | 31 | 31 | 16 |
| FMZ 三元 | 72 | 19 | 20 | 20 | 1 |
| FMZ 其他 | 106 | 57 | 58 | 58 | 1 |
| FMZ 合计 | 1314 | 113 | 139 | 140 | 21 |
| Pine 存档 | 597 | 37 | 47 | 47 | 1 |

FMZ 两版并集 10.65%，存档 7.87%。原 FrozenAtr 的专用冻结价格识别继续由第六批转换器负责。新通过的 37 段中，22 条收录。其余 15 段包含重复出处、同规则参数或日期变体、图规模超限、许可通知解析歧义、高拒单低成交和默认日期不覆盖合成行情等情况。未调整日期窗口或仓位以制造成交。新版 FMZ 订单组仍有 73 个选项错误、44 个语法错误、40 个三元位置错误。只有首个失败原因可见，后面还可能有订单依赖。

另检查四棵固定树的 .pine、.pinescript、.txt 和 .py 中的订单调用，未新增条目。

- [free-pine-script-indicators](https://github.com/jayadevrana/free-pine-script-indicators/tree/705984151b871a01df4b32c41b022b940c2d203d) 有 9 个订单文件，5 个同时带 MPL 文本和署名，涉及收盘成交、滑点、分层或其他不支持语义。
- [Quant-Edge-Indicators](https://github.com/Ahmed-GoCode/Quant-Edge-Indicators/tree/fb08d347fa954f94c359ddd11369c14f2bc7878c) 的 7 个订单文件含 MPL 文本，仓库另有保留全部权利声明，暂不收录。
- [algo-lab](https://github.com/DexWilder/algo-lab/tree/3e80650c19f079004e90a71d3744d5503833d808) 和 [pinebench](https://github.com/n0n1m0us/pinebench/tree/916198fd29f6738ba9411bd4469659e54fa2af69) 分别命中 7 和 1 个文件，未找到满足本轮逐文件署名及 MPL 筛选的候选。

另一条后续路径是 [Sidechair 固定树](https://github.com/sidechairhq/pine-strategies-backtested/tree/7c2269a54c1ce42c2a6ec0f22d15012e0224fefb)。README 将策略授权为 MIT，指标与行情另有许可。[清点脚本](../tools/scan_sidechair_catalog.py) 校验 MIT 原文哈希和适用范围，只输出未验证清单。67 个含入场调用的脚本均设置非零滑点，37 个指定一跳、29 个两跳、1 个十跳。6 个设置收盘撮合，25 个含价格退出。排除这些和首个错误为外部或时段依赖的样本后剩 39 个，尚未排除重复与其他语义冲突。缺少按标的明确的价格最小跳动单位和原策略滑点执行条件，因此没有默认为零滑点或调整 broker。另两棵树 [ManasDoitto](https://github.com/ManasDoitto/trading-pine-strategies/tree/534ea0393fb86974e5ec6ba68611ebc2c97661c2) 和 [Clay2nine](https://github.com/Clay2nine/Testing-pinesript-strategies/tree/8cc12855ff5759348d167aaade0fb64ff2b2c768) 未找到明确授权且可收录的策略。

## 执行边界

- 仅静态解析上游文本。导入器把常量初值、当根读写和前一根最终快照分开。普通标量每天重新初始化，var 仅首根初始化。每个赋值都生成当时的表达式快照，分支守卫在写入前确定，收盘后一次提交状态。拒绝 varip、动态下标、负向索引、在条件写入中启动滚动计算。
- 递推函数只允许无条件直接调用、局部赋值和返回，按调用点分别分配历史。最多 16 个调用点、每个函数最多 16 行、状态总数不超过 24。函数内不允许下单、写外部状态、循环或请求外部序列。继续限制图规模，保留固定运行模板。
- 工作台使用日线，收盘确定信号，下一根开盘按净目标仓位执行。原本按收盘、最高或最低触发的 strategy.close 仍为市价指令，没有新增盘中止损或修改 broker。工作台按整数股及本地费率撮合，合并反手信号。未模拟原平台逐笔路径、盘中重算、部分退出和自定义滑点。
- DipCounter 在连续下跌时更新计数和基准价，源码未开启加仓，持有同向仓位时不会重复买入。DirectionalTargets 依据 DMI 实际返回顺序解释原脚本命名。VolumeFlow 将成交量作为 MFI 的源，沿用原表达式。VolumeTimer 与 VolumeTargets 在 demo 无成交。PolynomialExit 有 8 笔成交、23 次拒单，ContrarianVwma 有 13 笔成交、3 次拒单。仅说明可执行性，未作收益质量推断。
- 三类行情分别验证 768 根与 257、513 根的成交和权益历史，合计 132 次前缀比较。对有摘要的 128 条已发布移植核对三类行情成交方向和时间签名。并检查结构指纹、可执行 AST 和历史同族策略。新 MACD 规则初始名称与旧条目冲突，旧 ID 保留，新规则使用 MacdLatchTimer 单独复验。两个导入器增加了名称唯一性检查。
- [独立测试](../tools/web/tests/test_pine_persistent.py) 用独立循环校验均线锁存、持仓十根的退出、两个递推 KDJ 调用和三个 RSI 周期的实际成交日期、方向、数量与价格。另核对五个按权益比例下单的条目首笔成交数量。

## 逐条成交记录

| 固定来源 | 署名 | 交易规则 | 演示成交 | 拒单 | 趋势 / 周期 / 冲击 |
|---|---|---|---:|---:|---:|
| [Pine_Archive_ContrarianVwma](https://github.com/trading-developer/tradingview-pine-scripts/blob/bb80be4a8e0bdd7afb8e50d46b4d8ef01af8c800/Profitable%20Contrarian%20scalping.pine) | Jaerevan47 | 对SMA5做成交量加权，快线5穿越200反向入场，穿越20退出相应持仓 | 13 | 3 | 16/11/9 |
| [Pine_FMZ_LatchCross](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E4%BA%A4%E5%8F%89%E9%87%8F%E5%8C%96%E7%AD%96%E7%95%A5Moving-Average-Crossover-Quantitative-Strategy.md) | ZeroHeroTrading | SMA9上穿20后锁存，首根收阳且高于9日线开多并复位，下穿撤销信号，收盘低于9日线退出 | 10 | 0 | 10/40/32 |
| [Pine_FMZ_SlopeRegime](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8E%E7%BA%BF%E6%80%A7%E5%9B%9E%E5%BD%92%E6%96%9C%E7%8E%87%E7%9A%84%E5%8A%A8%E6%80%81%E5%B8%82%E5%9C%BA%E7%8A%B6%E6%80%81%E8%AF%86%E5%88%AB%E7%AD%96%E7%95%A5-Dynamic-Market-Regime-Identification-Strategy-Based-on-Linear-Regression-Slope.md) | tmalvao | 20日收盘斜率越过正负0.1做多或做空，价格穿越SMA50平旧仓，反手按净方向执行 | 52 | 0 | 28/98/94 |
| [Pine_FMZ_PolynomialExit](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E9%A1%B9%E5%BC%8F%E8%BF%BD%E8%B8%AA%E6%AD%A2%E6%8D%9F%E7%AD%96%E7%95%A5Polynomial-Trailing-Stop-Strategy.md) | Alferow | 收盘由下向上越过SMA20买入，以成交日20根最低价加持仓天数平方的十分之一上穿收盘时发市价平仓指令 | 8 | 23 | 4/2/4 |
| [Pine_FMZ_VolumeTimer](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E7%A7%AF%E6%9E%81%E5%BA%95%E9%83%A8%E6%88%AA%E8%8E%B7%E9%87%8F%E5%8C%96%E7%AD%96%E7%95%A5Aggressive-Bottom-Sniping-Quantitative-Strategy.md) | footlz | 成交量高于20根均量加两倍标准差且RSI20低于30开多，持仓满十根平仓 | 0 | 0 | 16/4/6 |
| [Pine_FMZ_EmaEdge](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E9%87%8D%E6%8C%87%E6%95%B0%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E7%BA%BF%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5Multiple-Exponential-Moving-Average-Trading-Strategy.md) | n1ghthawk | EMA55首次低于8、13和21期EMA时开多，首次高于三者平仓 | 12 | 0 | 9/29/17 |
| [Pine_FMZ_DualRange](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%94%90%E5%A5%87%E5%AE%89%E8%87%AA%E9%80%82%E5%BA%94%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E7%BA%BF%E4%BA%A4%E6%98%93%E7%B3%BB%E7%BB%9FDonchian-Adaptive-Moving-Average-Trading-System.md) | dongyun | 前期5与20日均线各加减20日均幅，突破两带入场，反穿任一带退出，反手按净方向执行 | 136 | 0 | 26/72/51 |
| [Pine_FMZ_MidpointLatch](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E8%B6%8B%E5%8A%BF%E8%BF%BD%E8%B8%AA%E5%88%A9%E6%B6%A6%E6%9C%80%E5%A4%A7%E5%8C%96%E7%AD%96%E7%95%A5Trend-Tracking-Maximized-Profit-Strategy.md) | ErdemDemir | 收盘穿越SMA20与20期区间中点的均值时反手，方向标记避免重复入场 | 57 | 0 | 30/39/61 |
| [Pine_FMZ_VolumeFlow](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8EStoch-RSI%E5%92%8CMFI%E7%9A%84%E9%87%8F%E5%8C%96%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5Quantitative-Trading-Strategy-Based-on-Stoch-RSI-and-MFI.md) | carterac | 随机RSI或以成交量为源的MFI上穿20做多，下穿70做空 | 146 | 0 | 67/42/77 |
| [Pine_FMZ_EqualBias](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%8A%A8%E9%87%8F%E5%8F%8C%E5%9D%87%E7%BA%BF%E4%BA%A4%E5%8F%89%E7%AD%96%E7%95%A5Momentum-Dual-Moving-Average-Crossover-Strategy.md) | Cryptoluc1d | EMA50高于SMA50且SMA50不低于SMA100开多，EMA50下穿同周期SMA退出 | 10 | 0 | 9/11/8 |
| [Pine_FMZ_KdjCalls](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8EKDJ%E5%92%8CRSI%E7%9A%84%E4%B9%B0%E5%8D%96%E7%82%B9%E7%AD%96%E7%95%A5KDJ-RSI-Crossover-Buy-Sell-Signals-Strategy.md) | innocentChart76064 | 两级独立递推KDJ的J与K交叉，结合6、12、24期RSI强弱及交叉反手 | 145 | 0 | 75/21/61 |
| [Pine_FMZ_QuietBreak](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8E%E7%AA%81%E7%A0%B4%E5%9B%9E%E5%BD%92%E7%AD%96%E7%95%A5The-Breakout-Regression-Strategy.md) | Celestial_Logic | 短期振幅不大于长期振幅且收盘触及9日最高或50日最低时开仓，同向持仓十根退出 | 92 | 0 | 75/66/71 |
| [Pine_FMZ_FourEmaFlags](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E9%87%8D%E6%8C%87%E6%A0%87%E8%B6%8B%E5%8A%BF%E8%BF%BD%E8%B8%AA%E7%AD%96%E7%95%A5-Multi-Indicator-Trend-Following-Strategy.md) | akadal | 四EMA排列与RSI3极值信号保留三根，按原分支优先级反手或用EMA50与200及RSI信号平仓 | 17 | 0 | 3/3/3 |
| [Pine_FMZ_DipCounter](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%B8%A6%E6%BB%91%E7%82%B9%E6%AD%A2%E6%8D%9F%E7%9A%84DCA%E5%AE%9A%E6%8A%95%E7%AD%96%E7%95%A5DCA-Strategy-with-Trailing-Take-Profit.md) | Stavolt | 收盘回撤1%更新买入基准，最多十次，原策略未开启加仓，仅首次实际建仓，超过基准0.6%后按收盘回落条件发平仓单 | 151 | 0 | 143/127/193 |
| [Pine_FMZ_RecursiveBands](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E8%B6%85%E7%BA%A7%E8%B6%8B%E5%8A%BF%E4%B8%8E%E5%B8%83%E6%9E%97%E5%B8%A6%E7%BB%84%E5%90%88%E7%AD%96%E7%95%A5-Supertrend-and-Bollinger-Bands-Combination-Strategy.md) | sabhiv27 | 价格穿越递推真实波幅带且位于布林外轨以外入场，穿越对侧递推带退出 | 15 | 0 | 19/45/35 |
| [Pine_FMZ_AsymmetricSma](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E9%87%8F%E5%8C%96%E5%A4%A7%E5%B8%88%E4%B8%93%E5%B1%9E%E5%A4%9A%E7%BA%A7%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E4%BA%A4%E5%8F%89%E7%AD%96%E7%95%A5Multi-level-Moving-Average-Crossing-Strategy-for-Quant-Masters.md) | Coinrule | SMA50上穿100开多，SMA9下穿50退出，源码日期函数恒真 | 10 | 0 | 7/10/8 |
| [Pine_FMZ_DirectionalTargets](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E6%8C%87%E6%A0%87%E8%B6%8B%E5%8A%BF%E5%8A%A8%E9%87%8FATR%E7%9B%AE%E6%A0%87%E4%BB%B7%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5-Multi-Indicator-Trend-Momentum-ATR-Target-Trading-Strategy.md) | SPcuttack | 按DMI实际返回顺序比较正DI、负DI和ADX，结合RSI上穿60开多，收盘触及信号价加2.5或减1.5倍ATR发平仓单 | 16 | 0 | 0/0/4 |
| [Pine_FMZ_TimedRsiTrend](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E8%B6%8B%E5%8A%BF%E8%BF%BD%E8%B8%AA%E5%9E%8B%E6%9C%80%E5%A4%A7%E7%A7%BB%E5%8A%A8%E5%B9%B3%E5%9D%87%E7%BA%BF%E4%BA%A4%E5%8F%89%E7%AD%96%E7%95%A5Trend-Following-Maximized-Moving-Average-Crossover-Strategy.md) | relevantLeader16058 | 2020至2112年日期窗口内SMA9上穿50且RSI14高于55买入，下穿退出 | 12 | 0 | 3/11/7 |
| [Pine_FMZ_IzmirFlags](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A4%9A%E6%8C%87%E6%A0%87%E8%B6%8B%E5%8A%BF%E8%83%8C%E7%A6%BB%E9%87%8F%E5%8C%96%E4%BA%A4%E6%98%93%E7%AD%96%E7%95%A5-Multi-Indicator-Trend-Divergence-Quantitative-Trading-Strategy.md) | ahmetkaratas4238 | 锁存跌破布林下轨、RSI及随机低位回升事件，资金流上行开多，跌回上轨内及RSI回落事件齐备平仓 | 10 | 0 | 8/34/20 |
| [Pine_FMZ_VolumeTargets](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E9%AB%98%E7%BA%A7EMA%E4%BA%A4%E5%8F%89%E5%8A%A8%E9%87%8F%E8%B6%8B%E5%8A%BF%E6%8D%95%E6%8D%89%E7%AD%96%E7%95%A5-Advanced-EMA-Crossover-Momentum-Trend-Capture-Strategy.md) | fatihcan | EMA13穿越配合实体方向、ADX和放量开仓，日高低触及信号价外1.5倍ATR后收盘发平仓单 | 0 | 0 | 8/16/4 |
| [Pine_FMZ_AlligatorState](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%A8%81%E5%BB%89%E9%B3%84%E9%B1%BC%E5%9D%87%E7%BA%BF%E8%B6%8B%E5%8A%BF%E6%8D%95%E6%8D%89%E7%AD%96%E7%95%A5-William-Alligator-Moving-Average-Trend-Catcher-Strategy.md) | tradedots | 空仓时EMA200过滤中间价三条独立平滑线排列，反向排列且价格穿至趋势线另一侧平仓 | 19 | 0 | 15/33/15 |
| [Pine_FMZ_MacdLatchTimer](https://github.com/fmzquant/strategies/blob/7853bb2bf262c4567ac238d3552d97f0e50cb801/%E5%9F%BA%E4%BA%8EMACD%E4%B8%8ERSI%E7%BB%93%E5%90%88%E7%9A%84%E4%BA%A4%E5%8F%89%E7%AD%96%E7%95%A5MACD-Crossover-Strategy-with-RSI-Confirmation.md) | ayamtech1 | RSI14曾上穿或下穿50后允许对应MACD交叉入场，距对应交叉三根平仓，许可标记保持 | 165 | 0 | 64/76/85 |

## 复现

按清单固定版本准备五个 Git 克隆目录，在云端启用原工作台的 Bubblewrap 和 seccomp 隔离。仅在本批提交上读取两个新增分片，复验其成交和权益摘要。

```sh
# 可选，独立核查尚未收录的 Sidechair 固定树
python tools/scan_sidechair_catalog.py "$SIDECHAIR" /tmp/sidechair7.json
python tools/scan_pine_subset.py "$PYNE" "$FMZ" /tmp/inventory7.json --persistent "$ARCHIVE" --candidates /tmp/round7.json
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE"
python tools/validate_bulk_strategy_catalog.py validate /tmp/round7.json --workers 4 --results /tmp/demo7.jsonl
python - <<'PY' >/tmp/published7.jsonl
import json
from pathlib import Path
for n in (14, 15):
    path = Path(f"tools/web/static/opensource-strategies-{n:03d}.json")
    for row in json.loads(path.read_text(encoding="utf8"))["entries"]:
        print(json.dumps(row))
PY
python tools/verify_causal_ports.py /tmp/published7.jsonl
python tools/verify_fmz_http.py --persistent
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```

首次录入使用 validate 后再 publish。发布器会从隔离工作进程重新运行、核验前缀、比较历史成交签名，再写入新分片。已收录条目不重复写入。静态通过不代表已放行。

云端实测核心测试 81 项通过。目录最后一条追加时，已启动的工作台测试保存了旧快照，首次目录一致性检查失败。固定最终版本后完整复跑工作台 298 项，297 项通过，仅 Windows DPAPI 专项在 Linux 跳过。22 次工作台 HTTP 回放全部返回 200，演示成交数、行情根数和拒单数一致。源码重新生成和哈希核验通过 128 条，修改的 Python 文件通过 Ruff 和公开文件检查。未修改底层撮合、历史报告或生产环境。
