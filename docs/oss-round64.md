# 第 64 批 · 仓库级日线评分类

基线 f412735，907 条可运行开源记录增加 22 条至 929 条，距 1000 条还差 71 条。原生 29 条另计。记录按上游原始定义计数，包含同类策略，不主张逻辑独立性或获利能力。旧分片、鉴权、共享撮合和历史报告未改。

## 扫描范围与兼容契约

[StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 的许可 SHA-256 为 `3e3c6b691e303602fdadd5b679dc7ba680cdeb6c20cdbdde06ecd8140242cdb8`，每份适配保留许可、固定源行号和修改说明。未重新核实社区星数。扫描固定 Git 树 src/strategies 内直接定义 generate_signals 的类，排除继承但未重新定义方法的别名。基于行范围、文件 SHA-256、路径及仓库匹配原身份。170 个类中已有 75 个，24 个完成原版初验，两个未在三组探针触发（GapFill、CommoditySuperCycle），正式新增 22 个。其余 71 个包括待审输入与时点 39、优化封装依赖待审 22、无有效评分信号的仓位类 7、抽象基类 1、居中窗口 1 和未来移位待核 1。静态告警并不涵盖所有未来泄漏。

- [仓库工具](../tools/repository_intake/classes.py) 输出原路径、类、方法、构造参数、行号、哈希、已发布或待验身份及暂缓原因。重复构建 2.854 秒，候选与清单逐字节一致。自动发现不等于自动批准，仍由本地受审公式映射。22 条共用 SignalSpec 直接方向、DailyTarget 每日折股和同一参考接口。
- [原评分器](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py) 用单股方向乘次日收盘收益、无费用，不调用原仓位管理器。保留默认参数，只取受审导入、原类及依赖类定义在 Bubblewrap 和 seccomp 中执行，不执行顶层启动代码。用原评分器内实际收到的信号和收益对照流式公式。信号 +1、−1、0 表示多、空、清仓；不跨日锁存。无原生整股委托可直接比较。
- 平台按实际收盘权益折整股，次开市价，单边 0.05%，无额外滑点。拒单可能使实际仓位持续偏离目标；不模拟借券和强平。空翻多可能只成交平空腿，费用只扣一次。方向一致不意味着收益一致。风险类采用其原评分方法，不承诺应用类名所指的资金管理算法。GoldRealRate 仅计算股价动量，BootstrapConfidence 没有抽样，OpeningRangeBreakout 没有盘中委托。详情和 Studio 说明实际算法。
- 对 [QuantJourney 7f130a9](https://github.com/QuantJourneyOrg/quantjourney-bt/tree/7f130a9854e924caa6f179a5bedda97d03f85b27) 仅做静态检查。根 Apache-2.0，未见单列 NOTICE 文件。75 本笔记中 34 本显式实现 _compute_weights，17 本实现 _compute_orders，另 24 本无此类显式定义。[权重引擎](https://github.com/QuantJourneyOrg/quantjourney-bt/blob/7f130a9854e924caa6f179a5bedda97d03f85b27/backtester/core.py#L2288-L2305) 将目标后移一根，并考虑现金预留、调整收盘、缺口和再平衡策略。W 系列的单列投影不能代表多列组合。O01、O02 有实际持仓、挂单和不同重试语义，不可直接套用每日折股。未执行 notebook，未收录。

## 成交 / 拒单

| 源定义 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StocksXClasses_XTTOOpeningRange](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_complete.py#L205-L245) | 519/334 | 466/418 | 537/176 | 519/202 | 515/199 |
| [StocksXClasses_XOpeningRangeBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L93-L141) | 634/267 | 570/400 | 519/220 | 510/243 | 494/253 |
| [StocksXClasses_XSidewaysReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L529-L583) | 91/3 | 75/17 | 114/7 | 102/36 | 79/50 |
| [StocksXClasses_XCupAndHandle](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L474-L492) | 78/48 | 35/133 | 38/102 | 26/95 | 10/78 |
| [StocksXClasses_XTripleBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L495-L512) | 58/48 | 34/108 | 38/69 | 15/13 | 6/33 |
| [StocksXClasses_XHorizontalChannel](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L545-L573) | 233/53 | 164/138 | 183/69 | 164/70 | 122/39 |
| [StocksXClasses_XMeanReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L576-L604) | 91/3 | 75/17 | 114/7 | 102/36 | 79/50 |
| [StocksXClasses_XVolumeBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L391-L466) | 0/0 | 0/0 | 24/6 | 30/7 | 20/4 |
| [StocksXClasses_XDonchianChannel](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L395-L435) | 233/53 | 164/138 | 183/69 | 164/70 | 122/39 |
| [StocksXClasses_XEMACross](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L79-L115) | 26/5 | 20/8 | 12/4 | 40/19 | 37/11 |
| [StocksXClasses_XMACDCross](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L122-L169) | 214/43 | 150/75 | 78/24 | 42/20 | 63/28 |
| [StocksXClasses_XAntiMartingale](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L226-L285) | 26/4 | 20/7 | 14/2 | 40/18 | 35/11 |
| [StocksXClasses_XFixedFractional](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L94-L146) | 18/2 | 12/5 | 8/4 | 32/17 | 18/10 |
| [StocksXClasses_XFixedRatio](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L153-L219) | 167/1 | 280/15 | 281/15 | 307/38 | 194/155 |
| [StocksXClasses_XGoldRealRate](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_complete.py#L229-L260) | 462/18 | 461/352 | 404/221 | 443/46 | 452/230 |
| [StocksXClasses_XCountryRotation](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_strategies.py#L264-L312) | 505/114 | 490/386 | 391/309 | 401/350 | 411/339 |
| [StocksXClasses_XCrossCommoditySpread](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_complete.py#L65-L98) | 234/4 | 234/67 | 71/69 | 8/37 | 11/49 |
| [StocksXClasses_XHarmonicPatterns](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_complete.py#L113-L149) | 41/11 | 9/38 | 15/11 | 7/31 | 13/22 |
| [StocksXClasses_XVolumeProfileShape](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_complete.py#L200-L241) | 230/1 | 311/59 | 142/5 | 93/81 | 54/133 |
| [StocksXClasses_XSDEMeanReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L159-L193) | 276/2 | 458/26 | 295/5 | 299/206 | 303/183 |
| [StocksXClasses_XBootstrapConfidence](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L200-L242) | 31/2 | 11/15 | 48/20 | 56/9 | 20/11 |
| [StocksXClasses_XKalmanFilter](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_strategies.py#L84-L140) | 801/6 | 848/100 | 242/8 | 53/40 | 15/3 |

演示 1 万和 10 万分别 4968/1022、4887/2522，21 条演示成交，VolumeBreakout 仅在探针有成交。三组探针合计 10277/5036。FixedRatio 最低权益约 255 和 2698，SDEMeanReversion 最低约 488 和 5500，存在严重损失风险。没有改仓位降低拒单。

## 实测

正式隔离验证 21.462 秒，全新发布 175.536 秒，原版对照及两档独立账户验证 87.560 秒。三组 768 根行情逐日比对方向及收益，另对每组 257 和 513 两个前缀分别验证，66 份完整账本和 132 次截断。独立账本对平台回放逐笔检查成交、拒单、空仓方向和逐日权益。目标文件 SHA-256 为 `38ac73a5708d20c7ba8d873338ef89adae4f07eb71c5c5a8df36a5fef407a453`。

冻结清单摘要 `7fc4da2ba2ebc5b1f40b208e73e60547765f115b3f77b86ba49e011924b1ba91`。10 万档认证 HTTPS 拉取执行器 V2 共 22 条，每条六场景，319.268 秒。单页串行 Chromium 两档 156.284 秒，10 万档 HTTP 30.771 秒。各入口 10 万档均为 4887 笔。另用冻结清单按 ID 分成两组补验 1 万档 HTTP 和 V2。独立页面验证逐条比较管理详情与 Studio 原文。上述工作计时针对本次云端输入，不作跨批性能比较。

## 复现

A 为固定提交的 StocksX_V0 本地 Git 仓库，D 为空临时目录。启用既有隔离环境。浏览器单路调度、单页串行，不同时运行其他验收。失败响应目录只保留在私有临时环境。

```sh
git archive f412735 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python tools/repository_intake/classes.py build "$A" "$root" "$D/intake"
python tools/validate_bulk_strategy_catalog.py validate "$D/intake/candidates.json" --results "$D/results" --workers 2
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/results" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily64.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-073.json" --inventory "$D/intake/inventory.json"
mkdir -m700 "$D/failures"
export STOCKLAB_UI_FAILURE_DIR="$D/failures" NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk64
```

其他来源先使用 scan，Q 为固定的 QuantJourney Git 仓库。只解析定义，不运行安装脚本、导入、笔记本单元或模型，不复制行情和输出。此处按单元编号（从零起）、方法、类及源摘要定位，未发现不代表没有继承、动态工厂或其他入口。

```sh
for method in _compute_weights _compute_orders; do
  python tools/repository_intake/classes.py scan "$Q" 7f130a9854e924caa6f179a5bedda97d03f85b27 cd66c90c3b626a3de7ca8b54ab0e3f054659dd8b9bf90e72b6692d2f364e72d9 notebooks "$method" > "$D/$method.json"
done
```
