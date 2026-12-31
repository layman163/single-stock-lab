# 第四十二批 · QuantSim 目标权重与 StocksX 日线信号

基于 [9147242](https://github.com/layman163/single-stock-lab/commit/914724203149e3f08a76a772087e8846703fcab2)。[分片 051](../tools/web/static/opensource-strategies-051.json) 新增 14 条，两档演示各 11 条成交。累计 765 条可回测，其中 669 条演示有成交、96 条演示无成交。另有 52 条排除。按当前保守去重口径为 762 组，距 1000 组还有 238 组。

## 来源与边界

本轮在 51 棵新源码树中命中 38 库 214 条函数记录、25 库 140 条事件记录。两类有交集，包含指标、辅助函数、模型及重复接口，不能相加当成独立策略。按实际目标接口审查后选中一个新来源，另从 StocksX 既有缓存复核。每条在源码注释保留 MIT 全文、作者、修改说明与原版行号，目录记录原文件、依赖和许可 SHA-256。

* [HarleyHu01 / QuantSim · MIT](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/LICENSE) 的八个经典因子策略中采用三个。另五个均线、布林、均值回归、MACD、RSI 先留待与既有常见规则对照。使用原类默认参数和 generate_signals，分别注入 1 万、10 万初始资金，核对逐日 target_weight。三个类均未读取账户、费用或成交反馈。网格以首日收盘为锚连续调权，动量到期强制空一日。海龟使用入场日锁定的 ATR 判断收盘退出和单位增减，按当日 ATR 计算权重，盘中越线不触发。[上游交易设置](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/quant/core/models.py#L204-L214) 默认双边佣金 0.025% 最低 5 元、卖税 0.05%、过户费 0.001%、滑点 1bp，另有保证金规则。本批只验证独立目标函数，无上游组合分配、风控或经纪账户收益等价声明。
* [StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 采用 11 个默认规则。[原评分路径](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py#L33-L43) 以昨日目标乘今日收盘收益，无费用或仓位反馈，零信号清仓。逐项对照原信号及收益。TurtleTrading 只按前 20 日最高价和前 10 日最低价发方向，与 QuantSim 海龟的状态和数量不同。NR7 使用昨日窄幅加今日上破，区别于第 39 批当日窄幅且可双向。T3Average 取六级 EMA 的严格穿越，区别于 TillsonT3 组合与斜率。ElderRay 空头条件对正常高低价不可达，照原逻辑保留。WaveletAnalysis 实为均线斜率，StatisticalArbitrage 是单股日收益残差，SniperStrategy 只观察日成交量和五日收益。未引入盘口或外部数据。
* 排除居中窗口 TrianglePattern、全样本波动中位数 MarkovRegime、依赖数据总长的 TWAPSignal、阈值不可达的 FisherTransform 和恒零风险模板。CupAndHandle 与 TripleBreakout 仅改突破期，均跳过。quantify 涉及停机与风险退出，fst 按现价滑点、手数和最低佣金执行，均未取信号替代实际委托。QLab 和 trading-tester 未纳入。

## 历史排除复核与原始目标

初稿 [59556ad](https://github.com/layman163/single-stock-lab/commit/59556adf2b453822b4f7c772110bf7a489b71886) 的成交方向去重漏掉了历史上已判为近似、但未发布的两个类。本次从 9147242 重新发布，剔除以下两个条目，未改历史分片。以下 StocksX 均固定在 21220e21bffb47e314da01924db0138f076b1afd。

* [第 40 批](oss-round40.md) 排除的 [VWAPReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L497-L539) 与初稿同路径、同类和同文件 SHA-256 `9d0191312a8730fcbbd517f25386728a158a4a5519040d62ecabd329951ae49e`。与 [Xiao_VWAPStrategy](https://github.com/riversxiao/portforlio_construction/blob/131a9e82b52dfb1f9d1ce009de819b87330de7ed/src/quant_portfolio/strategies/technical/vwap_strategy.py) 都取 20 日典型价量加权中枢，收盘低于下带做多、高于上带做空，否则清仓。两倍样本标准差分别用典型价和收盘价，Xiao 分母另加极小量。Xiao 原回测将信号滞后一日，按换手计佣金和滑点，平台映射为正负一股。StocksX 评分不扣费，平台按权益映射整股。这些差异不足以计为独立规则。
* [第 39 批](oss-round39.md) 点名的 [WedgePattern](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_strategies.py#L284-L340) 在固定树只有这一处定义，文件 SHA-256 `4439e36bab0d4bb4f1e1b5da24b1f0ce8620779d9a0defd61cb6a43d7161a8b8`。与 [FlagPennant](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_complete.py#L73-L109) 同样要求振幅比低于阈值的条件滞后 N 日，再判断收盘是否突破此前 N 日最高或最低，未突破即清仓。区别仅为 N 取 30 或 10、阈值取 10% 或 5%。Wedge 未实际拟合趋势线。两类另有基于 2% 资金风险和两倍波动的数量函数，原评分均未调用。
* [本批 DualThrust](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L442-L490) 以当日开盘为锚。H、L 为含当日四日最高与最低，P 为前四日最高收盘，原代码的 lc 和 hc 均取 P。收盘相对开盘越过 ±0.7 × max(H−P, P−L) 顺向。[第 40 批 DualThrustBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L25-L86) 以昨收为锚，半宽 0.5 × (H−L)，不读开盘或前四日最高收盘。跳空后收盘回到开盘附近，两者可能发出不同信号。[第 41 批 DoubleThrust](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L34-L108) 要求两根连续阳线且收盘为五日最高收盘，或两根阴线且收盘为五日最低收盘，不用高低价通道。三者无触发均归零，原评分都用 −1、0、1 目标，不调用独立数量函数。保留本批的理由是锚点、输入和触发结构，不依赖数量或成本差异。

重新在隔离器中运行七个原类，按 768 根逐日目标直接比较，另核对 257、513 根截断。Xiao 从原目标一阶差分累加还原。表中为多头日数 / 空头日数，其余为零目标，均在取整、费用与拒单之前。

| 原类 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|
| VWAPReversion（剔除） | 64/96 | 50/52 | 85/66 |
| Xiao_VWAPStrategy | 57/87 | 42/40 | 73/49 |
| WedgePattern（剔除） | 0/0 | 0/0 | 0/6 |
| FlagPennant | 5/4 | 1/0 | 2/2 |
| DualThrust | 43/16 | 35/7 | 41/25 |
| DualThrustBreakout | 22/33 | 20/27 | 31/37 |
| DoubleThrust | 165/154 | 209/245 | 134/158 |

两对剔除项与对应旧规则分别有 20/20/29 和 9/1/10 日目标不同。差异天数本身不能证明逻辑独立。DualThrust 与第 40、41 批分别有 54/43/44 和 324/450/290 日不同，其中 12/9/5 日仅本批发出非零目标。新增回归测试直接读取三批冻结目标，并在全目录检查两条历史排除类。剔除项原始目标保留在初稿提交的 batch42_orders.txt，仅供复核。

## 成交与限制

平台按收盘权益乘目标权重除收盘价，向零取整股，次开市价，单边 0.05%，无额外滑点、借券或强平。拒单后持仓可持续偏离目标。1 万演示 1855 笔成交、271 次拒单，10 万演示 1373 笔成交、1007 次拒单。动量在 10 万演示仅成交 52 笔却拒单 329 次，周期行情最低权益约 29861。NR7 在 10 万演示仅 6 笔。三组行情合计 4194 笔成交、1305 次拒单。五组样本未出现非正权益。历史风险不构成最大损失界限，结果不能当作可投资业绩。

下表各格为成交笔数 / 拒单次数。趋势、周期、冲击均以 10 万起始。

| 原版类 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [QuantSim_QGridStrategy](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/alpha/factors/strategies/grid.py#L27-L57) | 245/0 | 250/3 | 137/0 | 160/0 | 89/9 |
| [QuantSim_QMomentumStrategy](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/alpha/factors/strategies/momentum.py#L16-L61) | 120/33 | 52/329 | 63/124 | 81/62 | 63/99 |
| [QuantSim_QTurtleStrategy](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/alpha/factors/strategies/turtle.py#L26-L104) | 537/3 | 568/32 | 685/0 | 592/0 | 562/0 |
| [StocksXSignal_XKAMA](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L345-L448) | 195/40 | 138/69 | 70/27 | 68/31 | 95/46 |
| [StocksXSignal_XT3Average](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L555-L650) | 24/5 | 20/7 | 14/4 | 62/20 | 33/15 |
| [StocksXSignal_XTurtleTrading](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/advanced_trend_strategies.py#L132-L237) | 229/58 | 165/138 | 200/71 | 235/76 | 154/35 |
| [StocksXSignal_XDualThrust](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L442-L490) | 92/22 | 40/68 | 52/33 | 18/33 | 50/40 |
| [StocksXSignal_XSupertrend](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L239-L307) | 0/0 | 0/0 | 0/0 | 0/0 | 20/8 |
| [StocksXSignal_XElderRay](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L131-L221) | 184/50 | 36/163 | 58/69 | 32/101 | 116/110 |
| [StocksXSignal_XNR7](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L515-L542) | 52/24 | 6/48 | 18/16 | 2/33 | 6/27 |
| [StocksXSignal_XWaveletAnalysis](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L25-L63) | 0/0 | 0/0 | 46/7 | 53/23 | 67/18 |
| [StocksXSignal_XStatisticalArbitrage](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_complete.py#L25-L61) | 36/1 | 24/9 | 47/12 | 33/9 | 22/7 |
| [StocksXSignal_XTailRiskHedge](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L433-L487) | 141/35 | 74/141 | 57/38 | 66/48 | 24/36 |
| [StocksXSignal_XSniperStrategy](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L29-L77) | 0/0 | 0/0 | 16/7 | 20/8 | 8/3 |

## 验证

在隔离器内执行原始类，逐日比较三组 768 根日线及各自 257、513 根截断。QuantSim 仅离线原版验证器增加只读参数校验依赖，不更改生产工作进程。演示序列也独立运行原版并核对两档资金的成交、费用、拒单、空头持有天数和权益。三组目标序列冻结在 [batch42_orders.txt](../tools/web/tests/batch42_orders.txt)。先对照已有目录三组合成行情的成交方向摘要，再在发布时重新隔离回放，不复用筛查结果替代发布验证。

* 候选验证 7.2 秒，重新发布 57.9 秒，含 42 组完整及 84 组截断回放。重新运行上游并比对 42 份独立账本用时 10.2 秒。与初稿比较，保留的 14 条记录全部字段一致。
* 冻结清单 SHA-256 为 `59026a9408ff2ffdd665dfe8a5b1c65ff2430885da6c16ee1355787140d4e89c`。四槽并行共 96.6 秒。两路 HTTP 分别用时 14.1 和 15.3 秒，两路 Chromium 用时 61.2 和 62.7 秒，两路 V2 用时 96.6 和 96.6 秒。每个入口均核验全部 14 条，浏览器覆盖两档资金，V2 每条 6 个场景。每个入口的 10 万演示合计均为 1373 笔。
* 同源审计覆盖 QuantSim 3 条与 StocksX 新旧共 73 条。旧分片和历史报告未重写。
* 81 项核心测试、命令行实验及 57 项专项回归通过。14 条在策略管理详情和 Studio 中均显示完整风险文本。

## 复现

A、B 依次指上述固定版本的 HarleyHu01、iiooiioo888 Git 目录，D 指临时目录。

```sh
python -m pip install pydantic==2.14.4
python tools/import_daily42.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 9147242 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily42.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-051.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk42
```
