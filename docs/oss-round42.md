# 第四十二批 · QuantSim 目标权重与 StocksX 日线信号

基于 [9147242](https://github.com/layman163/single-stock-lab/commit/914724203149e3f08a76a772087e8846703fcab2)。[分片 051](../tools/web/static/opensource-strategies-051.json) 新增 16 条，两档演示各 13 条成交。累计 767 条可回测，其中 671 条演示有成交、96 条演示无成交。另有 52 条排除。按当前保守去重口径为 764 组，距 1000 组还有 236 组。

## 来源与边界

本轮在 51 棵新源码树中命中 38 库 214 条函数记录、25 库 140 条事件记录。两类有交集，包含指标、辅助函数、模型及重复接口，不能相加当成独立策略。按实际目标接口审查后选中一个新来源，另从 StocksX 既有缓存复核。每条在源码注释保留 MIT 全文、作者、修改说明与原版行号，目录记录原文件、依赖和许可 SHA-256。

* [HarleyHu01 / QuantSim · MIT](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/LICENSE) 的八个经典因子策略中采用三个。另五个均线、布林、均值回归、MACD、RSI 先留待与既有常见规则对照。使用原类默认参数和 generate_signals，分别注入 1 万、10 万初始资金，核对逐日 target_weight。三个类均未读取账户、费用或成交反馈。网格以首日收盘为锚连续调权，动量到期强制空一日。海龟使用入场日锁定的 ATR 判断收盘退出和单位增减，按当日 ATR 计算权重，盘中越线不触发。[上游交易设置](https://github.com/HarleyHu01/QuantSim/blob/392bf4cd5f989095053366f5a6677041333f3494/quant/core/models.py#L204-L214) 默认双边佣金 0.025% 最低 5 元、卖税 0.05%、过户费 0.001%、滑点 1bp，另有保证金规则。本批只验证独立目标函数，无上游组合分配、风控或经纪账户收益等价声明。
* [StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 采用 13 个默认规则。[原评分路径](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/analytics/strategy_scorer.py#L33-L43) 以昨日目标乘今日收盘收益，无费用或仓位反馈，零信号清仓。逐项对照原信号及收益。TurtleTrading 只按前 20 日最高价和前 10 日最低价发方向，与 QuantSim 海龟的状态和数量不同。NR7 使用昨日窄幅加今日上破，区别于第 39 批当日窄幅且可双向。T3Average 取六级 EMA 的严格穿越，区别于 TillsonT3 组合与斜率。ElderRay 空头条件对正常高低价不可达，照原逻辑保留。WaveletAnalysis 实为均线斜率，StatisticalArbitrage 是单股日收益残差，SniperStrategy 只观察日成交量和五日收益。未引入盘口或外部数据。
* 排除居中窗口 TrianglePattern、全样本波动中位数 MarkovRegime、依赖数据总长的 TWAPSignal、阈值不可达的 FisherTransform 和恒零风险模板。CupAndHandle 与 TripleBreakout 仅改突破期，均跳过。quantify 涉及停机与风险退出，fst 按现价滑点、手数和最低佣金执行，均未取信号替代实际委托。QLab 和 trading-tester 未纳入。

## 成交与限制

平台按收盘权益乘目标权重除收盘价，向零取整股，次开市价，单边 0.05%，无额外滑点、借券或强平。拒单后持仓可持续偏离目标。1 万演示 2028 笔成交、276 次拒单，10 万演示 1528 笔成交、1041 次拒单。动量在 10 万演示仅成交 52 笔却拒单 329 次，周期行情最低权益约 29861。NR7 在 10 万演示仅 6 笔。三组行情合计 4534 笔成交、1452 次拒单。五组样本未出现非正权益。历史风险不构成最大损失界限，结果不能当作可投资业绩。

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
| [StocksXSignal_XVWAPReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L497-L539) | 140/2 | 123/23 | 157/33 | 80/36 | 94/78 |
| [StocksXSignal_XElderRay](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/oscillator/complete_oscillators.py#L131-L221) | 184/50 | 36/163 | 58/69 | 32/101 | 116/110 |
| [StocksXSignal_XNR7](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L515-L542) | 52/24 | 6/48 | 18/16 | 2/33 | 6/27 |
| [StocksXSignal_XWaveletAnalysis](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/statistical/stat_complete.py#L25-L63) | 0/0 | 0/0 | 46/7 | 53/23 | 67/18 |
| [StocksXSignal_XStatisticalArbitrage](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_complete.py#L25-L61) | 36/1 | 24/9 | 47/12 | 33/9 | 22/7 |
| [StocksXSignal_XTailRiskHedge](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L433-L487) | 141/35 | 74/141 | 57/38 | 66/48 | 24/36 |
| [StocksXSignal_XWedgePattern](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_strategies.py#L284-L340) | 33/3 | 32/11 | 0/0 | 0/0 | 9/0 |
| [StocksXSignal_XSniperStrategy](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L29-L77) | 0/0 | 0/0 | 16/7 | 20/8 | 8/3 |

## 验证

在隔离器内执行原始类，逐日比较三组 768 根日线及各自 257、513 根截断。QuantSim 仅离线原版验证器增加只读参数校验依赖，不更改生产工作进程。演示序列也独立运行原版并核对两档资金的成交、费用、拒单、空头持有天数和权益。三组目标序列冻结在 [batch42_orders.txt](../tools/web/tests/batch42_orders.txt)。先对照已有目录三组合成行情的成交方向摘要，再在发布时重新隔离回放，不复用筛查结果替代发布验证。

* 候选验证 9.7 秒，重新发布 77.6 秒，含 48 组完整及 96 组截断回放。重新运行上游并比对 48 份独立账本用时 13.0 秒。
* 冻结清单 SHA-256 为 `76bd0d87dbeeaeb055322a1cd2071d8579193cfb446a5a2301ad4818b2cd8def`。四槽并行共 123.8 秒。两路 HTTP 分别用时 20.1 和 16.1 秒，两路 Chromium 用时 80.7 和 77.6 秒，两路 V2 用时 118.8 和 123.8 秒。每个入口均核验全部 16 条，浏览器覆盖两档资金，V2 每条 6 个场景。每个入口的 10 万演示合计均为 1528 笔。
* 同源审计覆盖 QuantSim 3 条与 StocksX 新旧共 75 条。仅新增分片、来源与展示信息，旧分片和历史报告未重写。
* Chromium 逐条打开策略管理详情及 Studio，16 条风险文本均实际可见并与目录一致。云端 81 项核心测试、命令行实验与 55 项专项回归通过。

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
