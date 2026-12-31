# 第四十一批 · StocksX 日线规则

基线 [feaf145](https://github.com/layman163/single-stock-lab/commit/feaf145514f03f54bf6b97a5bcf5e3b8ee9095ab)。[分片 050](../tools/web/static/opensource-strategies-050.json) 收录 21 条，双预算演示各 19 条成交。累计 751 条可运行，其中 658 条演示成交、93 条演示无成交。另有 52 条未兼容。按现有保守去重口径为 748 组。

## 来源与信号解释

[StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 固定提交 21220e21bffb47e314da01924db0138f076b1afd。每个条目保存原文件与依赖摘要、原类精确行号、许可全文、作者和修改说明。沿用第 39、40 批同一入口，执行[原版评分器](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py#L33-L43)，核对原类默认信号与实际收益，再继续原评分。该路径用前一日信号乘当日收盘收益，零信号清仓，未扣费，不调用原类风险仓位方法，无账户或委托状态反馈。

- Level2Analysis 读取日高低差和收盘，未使用盘口。YieldCurve 读取双均价差，VIXTrading 与 CreditSpread 读取个股历史收益波动。没有外部利率、信用或波动率指数。SeasonalStrategy 按实际行情日期取月，月份之间的成交可由每日目标股数变化产生。
- TransformerPredict、LSTMPredictor、GraphNeuralNetwork 等沿用上游类名追溯，实际为均价斜率、价格偏离或自相关交叉，无神经网络训练、跨市场数据或模型推断。EnsembleVotingFinal 保留原版带外和标准分的两个投票项。KellyCriterion 以凯利值作门槛，原评分给出的目标为 1 或 0。
- 22 个类完成初验。DQNAgent 在两档演示和三组探针均未成交，剔除。跳过使用全样本波动中位数的 OnlineLearning、随机模拟的 GANPriceGeneration、全样本调参的 GeneticOptimization 和按样本末端波动改变历史参数的 AdaptiveKD。未收录均线周期排列或同逻辑重复条目。
- 本批 PivotPointBreakout 比较今昨两根收盘相对于各自前日枢轴的位置，需要严格交叉。第 40 批 PivotBreakout 使用日内高低点与同一组枢轴。FibonacciRetracement 仅在回撤位附近且收盘上涨时做多，其余清仓。第 40 批 FibonacciBreakout 用高低触及及实体方向产生双向目标。三组目标序列与第 39、40 批归档及本批逐条比较，成交时间和方向另与目录已有签名核对。有限样本无法保证所有输入下的独立性。

## 不兼容来源

- [QLab 量价突破](https://github.com/HongRZ123/QLab/blob/d5e84b8acd9a5cc9b72576e6d9f170ced1b290f5/strategies/Tech/vpa_breakout.py#L52-L82) 的信号使用前日截止通道和当日量、振幅相对值。[原运行入口](https://github.com/HongRZ123/QLab/blob/d5e84b8acd9a5cc9b72576e6d9f170ced1b290f5/run/run_vpa_breakout.py#L32-L49) 开启动态仓位，[核心](https://github.com/HongRZ123/QLab/blob/d5e84b8acd9a5cc9b72576e6d9f170ced1b290f5/backtest/core.py#L95-L139) 依赖上一日权益、按手取整与交易限制。[默认配置](https://github.com/HongRZ123/QLab/blob/d5e84b8acd9a5cc9b72576e6d9f170ced1b290f5/backtest/engine.py#L52-L64) 为每手 100 股、佣金 0.025%、卖出税 0.05%、滑点 0.1%，检查涨跌停。没有将纯信号单独计入。
- [trading-tester-website](https://github.com/davidschouten0/trading-tester-website/blob/a7e1a839c18a0def8c0713f55dd8e0ca991ecdb9/main.py#L84-L98) 的 28 个事件命中使用比例下单，网页[预设](https://github.com/davidschouten0/trading-tester-website/blob/a7e1a839c18a0def8c0713f55dd8e0ca991ecdb9/templates/index.html#L136-L144) 为 5% 和佣金 0.2%。原 backtesting.py 依据可用资金成交，真实仓位影响后续事件，且开启期末平仓。两库均仅静态核查，尚未复现独立原账户，不纳入。

## 执行风险

平台把收盘权益乘方向除以收盘价，向零取整股，次日开盘市价，单边 0.05%，不另计滑点。未预留满仓费用，跳空或现金不足可能连续拒单，仓位偏离目标。空翻多可能仅成交平空同时拒绝开多。没有借券或强平模拟，极端行情可能出现非正权益。本批五组样本未见非正权益。合成回放成本和收益不可与原版直接比较，也不能视作可投资业绩。

- YieldCurve 在 10 万周期行情中最低权益约 2,433。CustomOscillator 与 TransferLearning 同场景分别约 6,403、7,417。ContrastiveLearning 在 10 万演示中成交 71 笔、拒单 453 次。KellyCriterion 在冲击行情只成交 6 笔、拒单 95 次。
- VIXTrading 与 EnsembleVotingFinal 两档演示都无成交，仅探针有成交。FibonacciRetracement 的 10 万演示只有 9 笔。EnsembleVoting 的周期探针只有 15 次拒单、无成交。高拒单和稀疏结果限制可解释性。

## 成交 / 拒单

| 原类行号 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StocksXRules_XDoubleThrust](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L34-L108) | 503/269 | 428/379 | 272/120 | 324/193 | 291/104 |
| [StocksXRules_XPivotPointBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L196-L283) | 208/45 | 152/73 | 297/88 | 272/97 | 263/106 |
| [StocksXRules_XFibonacciRetracement](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L291-L383) | 20/5 | 9/14 | 8/8 | 10/18 | 13/16 |
| [StocksXRules_XLevel2Analysis](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L504-L523) | 496/61 | 313/176 | 311/113 | 287/137 | 280/132 |
| [StocksXRules_XSeasonalStrategy](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_strategies.py#L25-L82) | 403/4 | 444/69 | 335/177 | 336/142 | 347/69 |
| [StocksXRules_XYieldCurve](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_strategies.py#L146-L196) | 440/11 | 434/407 | 383/179 | 377/18 | 344/23 |
| [StocksXRules_XVIXTrading](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_strategies.py#L203-L257) | 0/0 | 0/0 | 62/0 | 278/1 | 389/0 |
| [StocksXRules_XCreditSpread](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/macro/macro_complete.py#L187-L222) | 149/13 | 139/71 | 162/72 | 137/45 | 82/28 |
| [StocksXRules_XKellyCriterion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L25-L87) | 26/10 | 20/133 | 11/53 | 36/35 | 6/95 |
| [StocksXRules_XParabolicSAR](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L314-L388) | 270/55 | 211/99 | 140/74 | 128/67 | 166/98 |
| [StocksXRules_XHullMA](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/hull_ma_strategy.py#L15-L160) | 206/43 | 146/73 | 192/65 | 83/33 | 142/62 |
| [StocksXRules_XTEMA](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/hull_ma_strategy.py#L163-L250) | 218/40 | 152/73 | 152/61 | 72/27 | 109/52 |
| [StocksXRules_XStochasticRSI](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/advanced_oscillators.py#L167-L274) | 74/6 | 50/18 | 127/39 | 45/18 | 105/40 |
| [StocksXRules_XCustomOscillator](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/final_oscillators.py#L438-L586) | 247/21 | 192/104 | 196/18 | 262/29 | 124/122 |
| [StocksXRules_XTransformerPredict](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_complete.py#L25-L71) | 484/109 | 470/386 | 392/264 | 441/76 | 372/334 |
| [StocksXRules_XEnsembleVoting](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_complete.py#L78-L125) | 238/13 | 266/76 | 193/4 | 0/15 | 35/45 |
| [StocksXRules_XTransferLearning](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_final.py#L24-L82) | 173/5 | 183/44 | 223/42 | 221/25 | 103/63 |
| [StocksXRules_XContrastiveLearning](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_final.py#L89-L138) | 328/177 | 71/453 | 88/6 | 62/101 | 46/6 |
| [StocksXRules_XLSTMPredictor](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_final.py#L145-L199) | 307/81 | 223/202 | 224/111 | 282/189 | 184/74 |
| [StocksXRules_XEnsembleVotingFinal](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_final.py#L410-L491) | 0/0 | 0/0 | 39/4 | 134/29 | 56/29 |
| [StocksXRules_XGraphNeuralNetwork](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_strategies.py#L425-L539) | 228/19 | 154/56 | 64/7 | 34/11 | 48/11 |

## 核验与复现证据

- [构建器](../tools/import_daily41.py) 依固定 Git 对象构建，[核验器](../tools/verify_daily41.py) 在原有 Bubblewrap 和 seccomp 限制下执行原版。按 768、257、513 根分别运行原版与逐日适配，核对每根目标及收益。[方向档案](../tools/web/tests/batch41_orders.txt) SHA-256 为 `d8c8981b964d27fc679312d3533867ad5c8b4286bdc292a10e8327c13ae411a8`，空字段表示零目标。
- 63 份完整独立账本与 126 次截断回放通过。按现金、持股、收盘预检和次开实际可成交量重建每笔方向、日期、股数、价格、类型和费用，核对拒单、空头日与每日权益。三行情合计成交 11,197 笔、拒单 4,320 次。正式演示初验 11.244 秒，发布回放 83.163 秒，原版与账本校验 15.435 秒。
- 冻结清单摘要 `52cf5d71c9328b7d80e2ce84795d6ea2b62df32121ee014e3acc1490d2b3996f`。四槽耗时 150.807 秒，HTTP 两路 18.660 / 23.230 秒、Chromium 两路 84.703 / 89.047 秒、V2 临时 HTTPS 与独立鉴权拉取执行器两路 140.618 / 150.799 秒。
- 双预算另用原版演示信号和独立账本重演，耗时 39.847 秒。1 万成交 5,018 笔、拒单 987 次，10 万成交 4,057 笔、拒单 2,906 次。成交已含部分平空 25 和 1 笔，费用只扣一次。无新账本差异。
- 固定 Git 对象重新构建 StocksX 已有 41 条与本批 21 条，核对原文、许可、作者、代码和风险提示。旧来源、旧分片及目录原条目未改。核心 81 项、CLI 复现、定向回归 52 项通过，包括按实际月份切换、历史账本及清单校验。
- 三个入口各覆盖 21 条，10 万演示合计均为 4,057 笔。Chromium 双预算共 42 次，V2 共 126 个场景。另逐条打开 21 条的策略详情和 Studio，风险说明均可见且与目录一致。

## 复现

A 指上述固定版本的 StocksX Git 目录，D 指临时目录。

```sh
python tools/import_daily41.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive feaf145 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily41.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-050.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk41
```
