# 第 66 批 · Xiao 日线方向类

基于 6b7b203e46476019cb784d5191eac788ab9dd39d。新增 29 个上游类，其中 27 个演示成交，2 个仅探针成交。目录 868 条演示成交、114 条演示无成交、52 条不兼容。可回测开源记录 982 条，距 1000 还差 18 条。29 条原生另计。不按逻辑相似性排除，不主张 982 组独立算法。例如布林反向和标准分数回归是不同文件和不同上游类，在这些样本中成交相同。

## 仓库入口与边界

- [Wenhao Xiao · MIT](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/LICENSE)，固定提交 131a9e82b52dfb1f9d1ce009de819b87330de7ed，许可 SHA-256 为 `bc99d5749cb34e3a98943a3f6a9cc9c4c9e0ea98b0957fe4a1323052017ab4df`。沿用离线 Git 缓存，本轮未重查星数。各条均保留原许可及修改说明，分片中有源行号、文件与依赖摘要。
- [导入器](../tools/import_daily66.py) 复用类方法扫描，盘点 src/quant_portfolio/strategies 下明确实现 generate_signals 的 101 个类。61 个已发布、29 个新增、1 个抽象基类、1 个 HurstExponent 此前三行情无信号、9 个模型训练与时点未核验。只收录经审查的类定义。LSTMStrategy 是 RecurrentWeightedStrategy 的别名，只记一次。该类实际对前十根收益指数加权，未训练神经网络，也不使用当根收益。
- 29 个类复用同一方向接口。仅提取经核对的导入和定义，分组在 Bubblewrap 与 seccomp 下运行，未执行项目启动代码、安装脚本或数据下载。原始市场输入严格按单股实现。SectorMomentum 使用自身滚动统计，没有行业排序。PairsTrading 与 JohansenCointegration 使用自身均价代理，PCAStatArb 没有主成分分解。TurtleTrading 初验发现趋势行情第 247、248 号索引有分歧，原类的两侧通道均用 20 日 entry_period，10 日 exit_period 未参与。适配按实际运算修正，已增加边界回归。
- [原始 Backtester.run](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/backtesting/engine.py#L94-L145) 将信号后移一根后乘当日收盘收益，按持仓变化绝对值扣佣金和滑点。逐日比对方向、持仓、收益、权益。默认 0.1% 佣金和 0.05% 滑点，另验零成本与 2% 佣金加 0.3% 滑点。原版没有实际整股委托。
- 平台沿用已发布同仓库的正负一股或空仓映射，次日开盘市价、单边 0.05%，不模拟滑点、借券与强平。正负一股的资金利用率很低，收益与原版不能直接比较。独立账本按原方向的逐日变化核对股数、价格、费用、空头天数、拒单和权益，依赖本批样本无拒单，遇拒单需重新审核。两档演示各 2,351 笔成交，三行情合计 6,114 笔。MoneyFlow 与 VolRiskPremium 两档演示均无成交。TimeSeriesMomentum 冲击行情仅 5 笔。逐项提示见目录详情及 Studio。

## 成交 / 拒单及原始类定位

| 原类 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [XiaoSignals_QualityFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/quality_factor.py#L9-L42) | 22/0 | 22/0 | 24/0 | 24/0 | 20/0 |
| [XiaoSignals_ValueFactor](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/factor/value_factor.py#L9-L40) | 22/0 | 22/0 | 10/0 | 20/0 | 18/0 |
| [XiaoSignals_BollingerBands](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/bollinger_bands.py#L9-L42) | 78/0 | 78/0 | 70/0 | 80/0 | 79/0 |
| [XiaoSignals_JohansenCointegration](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/johansen_cointegration.py#L9-L47) | 65/0 | 65/0 | 44/0 | 30/0 | 32/0 |
| [XiaoSignals_MovingAverageReversion](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/moving_average_reversion.py#L9-L40) | 51/0 | 51/0 | 37/0 | 71/0 | 67/0 |
| [XiaoSignals_OrnsteinUhlenbeck](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/ornstein_uhlenbeck.py#L9-L48) | 77/0 | 77/0 | 61/0 | 42/0 | 51/0 |
| [XiaoSignals_PairsTrading](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/pairs_trading.py#L9-L47) | 64/0 | 64/0 | 36/0 | 18/0 | 28/0 |
| [XiaoSignals_RSIReversion](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/rsi_reversion.py#L9-L50) | 31/0 | 31/0 | 109/0 | 95/0 | 88/0 |
| [XiaoSignals_ZScoreReversion](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/mean_reversion/zscore_reversion.py#L9-L45) | 78/0 | 78/0 | 70/0 | 80/0 | 79/0 |
| [XiaoSignals_RecurrentWeightedStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/ml/lstm_strategy.py#L9-L68) | 175/0 | 175/0 | 69/0 | 68/0 | 141/0 |
| [XiaoSignals_DualMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/dual_momentum.py#L9-L40) | 25/0 | 25/0 | 19/0 | 36/0 | 25/0 |
| [XiaoSignals_MACDMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/macd_momentum.py#L9-L50) | 98/0 | 98/0 | 44/0 | 41/0 | 46/0 |
| [XiaoSignals_RSIMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/rsi_momentum.py#L9-L51) | 25/0 | 25/0 | 71/0 | 85/0 | 134/0 |
| [XiaoSignals_SectorMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/sector_momentum.py#L9-L42) | 53/0 | 53/0 | 41/0 | 71/0 | 70/0 |
| [XiaoSignals_SimpleMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/simple_momentum.py#L9-L39) | 111/0 | 111/0 | 41/0 | 79/0 | 86/0 |
| [XiaoSignals_TimeSeriesMomentum](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/momentum/time_series_momentum.py#L9-L43) | 12/0 | 12/0 | 11/0 | 8/0 | 5/0 |
| [XiaoSignals_ETFArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/etf_arb.py#L9-L40) | 285/0 | 285/0 | 148/0 | 107/0 | 215/0 |
| [XiaoSignals_PCAStatArb](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/stat_arb/pca_stat_arb.py#L9-L43) | 51/0 | 51/0 | 27/0 | 36/0 | 43/0 |
| [XiaoSignals_CCIStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/cci_strategy.py#L9-L46) | 151/0 | 151/0 | 130/0 | 94/0 | 121/0 |
| [XiaoSignals_DMIStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/dmi_strategy.py#L9-L51) | 16/0 | 16/0 | 21/0 | 41/0 | 54/0 |
| [XiaoSignals_MoneyFlow](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/money_flow.py#L9-L48) | 0/0 | 0/0 | 76/0 | 82/0 | 58/0 |
| [XiaoSignals_OBVStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/obv_strategy.py#L9-L39) | 126/0 | 126/0 | 62/0 | 57/0 | 55/0 |
| [XiaoSignals_WilliamsR](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/williams_r.py#L9-L47) | 165/0 | 165/0 | 147/0 | 116/0 | 188/0 |
| [XiaoSignals_ADXTrend](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/adx_trend.py#L9-L57) | 23/0 | 23/0 | 29/0 | 40/0 | 60/0 |
| [XiaoSignals_KeltnerChannel](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/keltner_channel.py#L9-L55) | 147/0 | 147/0 | 113/0 | 118/0 | 104/0 |
| [XiaoSignals_MovingAverageCrossover](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/moving_average_crossover.py#L9-L39) | 12/0 | 12/0 | 9/0 | 34/0 | 20/0 |
| [XiaoSignals_TurtleTrading](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/trend_following/turtle_trading.py#L9-L43) | 141/0 | 141/0 | 220/0 | 176/0 | 143/0 |
| [XiaoSignals_VolRiskPremium](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_risk_premium.py#L9-L49) | 0/0 | 0/0 | 50/0 | 70/0 | 37/0 |
| [XiaoSignals_VolSurface](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/volatility/vol_surface.py#L9-L50) | 247/0 | 247/0 | 164/0 | 165/0 | 110/0 |

## 验收与复现

正式候选重验 25.982 秒，完整回放及前缀检查 240.037 秒，独立原版和双档演示账本核对 70.919 秒。87 组 768 根完整账本，174 组 257 和 513 根截断。完整目标变化序列与初验逐字节相同。原版对照还使用 1,005 根演示行情及其前缀。再次扫描为 90 个已发布、0 个新增。冻结清单摘要 `ba61afe8678379316ccc3c62e9e81120e2585d57034eb836ba9ce6fdcacb5e2e`，运行环境或代码改变需重新冻结。

X 为固定上游 Git 树，BASE 为基线 6b7b203 的 tools/web/static 私有临时副本，D 为本轮新建的私有工作目录。保留相同沙箱和数据源。以下是低并发复现命令，工作台使用本批提交的目录。上游逐组装入隔离进程，冻结的逐日订单变化在 [batch66_orders.txt](../tools/web/tests/batch66_orders.txt)，验证脚本默认比较，不回写。

```sh
python tools/import_daily66.py "$X" "$BASE" "$D/intake"
python tools/validate_bulk_strategy_catalog.py validate "$D/intake/candidates.json" --results "$D/results" --workers 2
python tools/validate_bulk_strategy_catalog.py publish --root "$BASE" --results "$D/results" --proof-dir "$D/proofs" --workers 2
cmp "$BASE/opensource-strategies-075.json" tools/web/static/opensource-strategies-075.json
python tools/verify_daily66.py "$X" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" tools/web/static/opensource-strategies-075.json --inventory "$D/intake/inventory.json"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1 STOCKLAB_UI_FAILURE_DIR="$D/failures"
mkdir -m700 "$STOCKLAB_UI_FAILURE_DIR"
python tools/release_batch.py run "$D/plan.json" "$D/result.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk66
```

本轮分别按 ID 与版本分配两档 HTTP 和 HTTPS 拉取式隔离 V2 测试，单档每条六场景。Chromium 使用已核验签名的同版本 Headless Shell，在独占时段单路单页顺序核验真实源码、参数、预算、成交、拒单，以及详情和 Studio 提示。临时测试站点不连接生产。
