# 第四十批 · StocksX 日线目标

基线 [d403ed8](https://github.com/layman163/single-stock-lab/commit/d403ed8436bd6bbe33e67cde5706ccea71116dff)。[分片 049](../tools/web/static/opensource-strategies-049.json) 新增 22 条。两档演示各有 19 条成交，另 3 条仅在合成探针成交。累计 730 条可运行，639 条演示成交、91 条演示无成交，另有 52 条未兼容。按现有去重口径为 727 组。

## 适用范围与风险

原作者 [StocksX Team](https://github.com/iiooiioo888/StocksX_V0/tree/21220e21bffb47e314da01924db0138f076b1afd)，[MIT 许可](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE)。原文、版权及修改说明随适配代码保留。每条记录原文件 SHA-256、类行号、基类、评分器及许可摘要。

- 仅对照 [StrategyScorer 的计算路径](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py#L33-L43)。原类在默认参数下读取日线 OHLCV 的子集。今日输出 +1、−1、0，分别表示多、空、清仓。原评分器用其乘次日收盘收益，未使用波动仓位函数、费用或成交反馈。
- 标准化研究回放按收盘权益乘目标权重除以收盘价，向零取整股，次开市价成交，单边 0.05%，不另计滑点。无借券、强平模拟。满仓且不预留费用，跳空或费用可令实际持仓持续偏离目标。空翻多可能同时发生平空成交和开多拒单。调仓也计入成交。原成本与收益不可直接比较，合成回放不能代表可投资业绩。
- MarketMaking 只比较收盘与高低中点计算出的两个参考价。POVStrategy 只看量比和均价偏离，ImplementationShortfallEnhanced 用动量、量比和波动排名。没有真实盘口、逐笔、拆单、参与率或执行缺口测量。CointegrationPair 只用本股收盘残差，不读第二资产。ARFIMA 用固定幂律权重并保留最早收益权重最大这一顺序。名称不代表已执行相应统计模型。
- **低权益和高拒单**　ARFIMA 的 1 万、10 万演示最低权益约 442、7,474，10 万周期探针最低约 3,956。五组样本均未出现非正权益，极端行情仍可能发生。ImplementationShortfallEnhanced 的 10 万演示成交 6 笔、拒单 246 次。CopulaDependence 的 935 笔含同方向整股再平衡，不能解释为 935 次独立信号。
- **仅探针成交**　BollingerSqueeze 趋势 4 笔、冲击 2 笔。FlashCrashDetection 仅冲击 2 笔、拒单 8 次，周期另有 2 次拒单。POVStrategy 三行情均有成交。常规探针未覆盖前两者的向上突破与反弹做空。额外使用窄幅振荡后跳涨，以及急跌后次日反弹，在隔离器内对照原版方向分别为 +1 和 [+1, −1]。补充样本不加入成交统计。

## 筛选与去重

复用 37 棵树的 462 条函数、104 条事件命中。StocksX 的 156 和 46 是原索引命中量，含重复、辅助函数及已审条目，两类不可相加。第 39 批已收录 19 条。本次选择 24 个新类进入隔离初验，原版三行情方向及前缀通过，排除 2 条近似规则。BootstrapConfidence 与 XiaoDaily_MeanFieldArb 仅改收益窗口和异常阈值，VWAPReversion 与 Xiao_VWAPStrategy 的波动带输入不同但结构接近。未用标准化仓位差异计数。

TrianglePattern 使用居中窗口，MarkovRegime 读取全样本中位数，MovingAverageRibbon 检查整段排列，均跳过。InsideBarBreakout 取过去三根中的内包极值并要求当前窗口仍有内包，原评分器允许做空及无信号归零，与已收录的单根内包突破持多状态不同。ADXStrategy 独立平滑两向变化，强度回落清仓，区别于强度不足保持方向的旧规则。完整三行情实际成交方向签名与已存签名及批内比较，另检查批内原始目标序列。有限样本不能证明任意输入下都独立。

其余来源尚未全部审完。以下均未计数。

- [trading-tester-website](https://github.com/davidschouten0/trading-tester-website/blob/a7e1a839c18a0def8c0713f55dd8e0ca991ecdb9/main.py#L84-L98) 的 28 个事件命中使用 backtesting.py 资金比例、实际仓位、佣金和期末平仓，需要独立重现原账户。
- [sift](https://github.com/Malekhalifa/sift/blob/f5847523857f8a87a95941a2d99f0504fd01a963/src/tp/strategies/rsi2.py) 的 9 个策略文件调用保护单接口，不能只取方向。
- [QLab](https://github.com/HongRZ123/QLab/blob/d5e84b8acd9a5cc9b72576e6d9f170ced1b290f5/strategies/Tech/vpa_breakout.py#L55-L77) 的量价突破持仓函数可继续审查，需一起核对量差辅助函数及原回测入口。

## 成交 / 拒单

| 原类行号 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StocksXDaily_XInsideBarBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_final.py#L27-L75) | 132/11 | 80/45 | 179/58 | 133/71 | 132/54 |
| [StocksXDaily_XDualThrustBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L25-L86) | 50/15 | 48/16 | 81/14 | 56/19 | 75/30 |
| [StocksXDaily_XPivotBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L148-L202) | 571/257 | 492/418 | 362/182 | 406/200 | 361/176 |
| [StocksXDaily_XBollingerSqueeze](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L209-L273) | 0/0 | 0/0 | 4/0 | 0/0 | 2/0 |
| [StocksXDaily_XFibonacciBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L344-L403) | 366/119 | 289/241 | 301/90 | 267/245 | 303/221 |
| [StocksXDaily_XTripleTopBottom](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L469-L522) | 303/5 | 318/50 | 323/33 | 201/20 | 210/20 |
| [StocksXDaily_XDiamondPattern](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_complete.py#L25-L64) | 66/20 | 49/79 | 126/50 | 45/13 | 122/19 |
| [StocksXDaily_XElliottWave](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_complete.py#L71-L106) | 174/31 | 170/136 | 118/121 | 274/25 | 162/131 |
| [StocksXDaily_XWyckoffMethod](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_complete.py#L156-L193) | 105/15 | 79/34 | 119/39 | 35/30 | 58/35 |
| [StocksXDaily_XMarketMaking](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_strategies.py#L140-L189) | 228/15 | 176/41 | 143/28 | 136/21 | 163/35 |
| [StocksXDaily_XFlashCrashDetection](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_complete.py#L105-L141) | 0/0 | 0/0 | 0/0 | 0/2 | 2/8 |
| [StocksXDaily_XPOVStrategy](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L142-L190) | 0/0 | 0/0 | 54/17 | 50/23 | 44/19 |
| [StocksXDaily_XImplementationShortfallEnhanced](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L250-L302) | 4/4 | 6/246 | 218/125 | 167/190 | 190/147 |
| [StocksXDaily_XBollingerPercentB](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/final_oscillators.py#L305-L430) | 113/5 | 100/26 | 135/19 | 133/34 | 99/64 |
| [StocksXDaily_XARFIMA](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L70-L109) | 168/10 | 180/49 | 170/38 | 242/22 | 116/34 |
| [StocksXDaily_XCopulaDependence](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L116-L152) | 869/0 | 935/0 | 260/65 | 670/0 | 215/31 |
| [StocksXDaily_XCointegrationPair](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_strategies.py#L25-L77) | 234/4 | 234/67 | 71/69 | 8/37 | 11/49 |
| [StocksXDaily_XChangePointDetection](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_strategies.py#L271-L328) | 555/337 | 496/450 | 416/299 | 388/325 | 377/334 |
| [StocksXDaily_XCCI](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L245-L337) | 122/14 | 80/35 | 79/25 | 52/21 | 60/31 |
| [StocksXDaily_XZLEMA](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L456-L547) | 214/41 | 150/73 | 176/70 | 59/28 | 128/54 |
| [StocksXDaily_XTillsonT3](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L658-L765) | 534/114 | 462/427 | 406/243 | 415/271 | 423/273 |
| [StocksXDaily_XADXStrategy](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L176-L232) | 534/88 | 513/323 | 398/266 | 398/353 | 367/191 |

## 可复核证据

- [构建器](../tools/import_daily40.py) 和 [原版核验器](../tools/verify_daily40.py) 复用第 39 批的计算与隔离路径，旧工具的默认来源和批次不变。对 StocksX 共 41 条（既有 19、新增 22）按固定 Git 对象重建并核对来源、许可、作者、文件摘要、说明和策略代码。旧目录除汇总与新分片引用外保持一致。
- 隔离器内执行原类及评分器，在评分入口捕获未扣费收益和原信号，并完成原评分。按 768、257、513 根分别比对方向和收益。[原版一致目标序列](../tools/web/tests/batch40_orders.txt) 以空字段表示 0，SHA-256 为 `0511a50a8c65b7f2a41592f6dea935c1a4a1bc5b9225652d68751d124b18ec48`。独立现金和持股账本重建股数、逐笔日期、价格、费用、类型、拒单、空头日和逐日权益。三行情共 66 份完整账本、132 次截断，成交 11,894 笔、拒单 5,757 次。正式演示验证 12.346 秒，发布回放 92.719 秒，原版与账本核对 16.964 秒。
- 两档演示另跑原版及独立账本 37.339 秒。1 万成交 5,342 笔、拒单 1,105 次，10 万成交 4,857 笔、拒单 2,756 次。成交包含部分平空 35、6 笔，费用只扣一次。
- 冻结清单摘要 `0715f5ae6b12fce414a2bea6cf9dbac61eba16caa581445bfe6ad8edeaed87ec`。共享四槽 156.006 秒。HTTP 两路 21.135 / 20.460 秒，Chromium 两路 95.042 / 94.143 秒，V2 临时 HTTPS 与独立鉴权拉取执行器两路 152.048 / 156.000 秒。三个入口均覆盖 22 条，10 万演示成交合计一致。Chromium 双预算回放 44 次，V2 验证 132 个场景。
- 核心 81 项、CLI 复现、定向回归 50 项通过。另在浏览器逐条核对 22 条的策略详情与 Studio 提示，均与目录一致。

## 复现

A 指上述固定版本的 StocksX Git 目录，D 指临时目录。

```sh
python tools/import_daily40.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive d403ed8 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily40.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-049.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk40
```
