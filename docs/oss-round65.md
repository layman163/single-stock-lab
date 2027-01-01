# 第 65 批 · 同批发现类方法与带注解的函数注册表

基线为 6790f93930c41157c940990394e2fc771e132bfa。按真实上游定义计数，20 个 StocksX 类和 4 个 Viprasol 函数，第 64 批已有 929 条，本批合计 953 条开源可回测记录，距 1000 还差 47 条。29 条原生另计。这里允许真实来源之间存在相同逻辑，不将窗口或仓位选项自行展开为记录。例如 ArrivalPrice 和 VWAPExecution 两个类在这些样本上的成交相同。

## 来源、许可与适配范围

- [StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE)，许可 SHA-256 为 `3e3c6b691e303602fdadd5b679dc7ba680cdeb6c20cdbdde06ecd8140242cdb8`。固定树 src/strategies 下显式定义 generate_signals 的 170 个类，已有 97 个。初验 21 个，MultiFactorModel 在三组探针全无成交且分别拒单 17、22、30 次，暂缓。余下 52 个中，17 个输入和时点待审、14 个优化依赖待核、7 个仓位类评分无信号、4 个含整段样本统计，另有随机数、居中窗口、未来移位、依赖总长度、全样本优化、基类和无触发等 10 个。未执行独立优化器，未审条目不得自动启用。
- [Viprasol Tech Private Limited · MIT](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/LICENSE)，许可 SHA-256 为 `dc80ba485ddde4658af49ef7250a11138acd48dce4af9af357dff7719e5ac6ec`。固定树 src/backtesting_python 中 [STRATEGIES](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/strategies.py) 注册 5 个入口，保留 4 个，买入持有仅作基准。signals.py 中未注册的 moving_average_crossover 留待单独核验。sizing.py 的可选仓位器不计作策略。两库均未据实时星数分级。
- 每条适配保留原始许可、作者、源码行范围、文件及依赖摘要和修改说明。新注册表扫描支持单名带注解的字典，拒绝动态值、重复键、重绑定和别名。函数 AST 差异与文件、已声明依赖、许可、执行契约的复核提醒分开。未声明依赖及运行期修改无法通过此静态方法全面检出。原第 63 批两库用新解析器重建为零新增。两次新批次构建输出候选、库存和两库清单逐字节相同，第二次 2.886 秒。
- 仅读取固定 Git 对象。工作进程在 Bubblewrap 和 seccomp 内加载审核过的导入和定义，不执行项目顶层入口或安装脚本。StocksX 对照原 StrategyScorer 接收的每日方向和无费前权重收盘收益，未使用 calculate_position_size。SMACross 初次在趋势行情漏掉 5 根 −1，追溯到原 StopLossMixin，已按原虚拟入场收盘、收盘跌幅至少 5% 或涨幅至少 10% 重置，跟踪止损默认关闭。该 −1 是原评分的空头方向，不是盘中保护委托。策略名中的学习、盘口、套利等均按原代码实际使用的日线价格或量价代理披露。
- Viprasol 调用原函数和 [run_backtest](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/engine.py#L85-L165)，不改原文件。保留 RSI 首 14 个涨跌均值后再递推第 14 个差值、含当前收盘的布林总体标准差、仅用此前收盘的唐奇安通道。前一目标乘收盘收益，扣当根目标变动绝对值乘费率。核对默认零费及另测 5 基点的原版逐日收益、含初始点权益、按初始权益计的累计费用与变仓次数。
- 平台统一用 DailyTarget 按当日收盘权益向零取整股、次开市价、单边 0.05%，无额外滑点。原向量均无真实整股订单，平台成交与权益另用独立账本复核。满仓跳空或费用可导致持续拒单，空翻多可仅平空，不模拟借券或强平，原收益不可比。10 万档 Viprasol 动量成交 26 次、拒单 291 次。LatencyArbitrage 实际仅做单日反转，1 万与 10 万档最低权益约 52 和 66，存在严重损失风险。两档演示均无成交的 TransformerOptimized 与 VolumeBreakout 仅探针成交。实测风险见各条目录详情和 Studio。

## 每条成交数 / 拒单数

| 固定原定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StocksXMore_XBayesianOptimization](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_complete.py#L236-L279) | 18/2 | 12/5 | 10/5 | 44/17 | 32/13 |
| [StocksXMore_XSMACross](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L34-L72) | 41/3 | 35/6 | 20/5 | 81/17 | 46/12 |
| [StocksXMore_XPairTrading](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_final.py#L348-L403) | 143/2 | 140/22 | 117/5 | 22/12 | 13/59 |
| [StocksXMore_XLSTMPredictorOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_microstructure_batch_optimization.py#L31-L85) | 333/3 | 473/49 | 344/11 | 367/16 | 289/238 |
| [StocksXMore_XTransformerOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_microstructure_batch_optimization.py#L92-L148) | 0/0 | 0/0 | 2/1 | 69/16 | 42/29 |
| [StocksXMore_XDQNAgentOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_microstructure_batch_optimization.py#L155-L213) | 353/61 | 260/203 | 175/94 | 255/172 | 151/64 |
| [StocksXMore_XLevel2DepthOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/ai_ml/ai_microstructure_batch_optimization.py#L285-L343) | 645/65 | 601/225 | 376/203 | 387/192 | 425/122 |
| [StocksXMore_XOpeningRangeBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies_complete.py#L116-L188) | 215/57 | 154/134 | 165/65 | 81/31 | 100/23 |
| [StocksXMore_XDonchianChannelOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/phase2_trend_batch_optimization.py#L158-L198) | 233/53 | 164/138 | 183/69 | 164/70 | 122/39 |
| [StocksXMore_XVolumeBreakout](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/breakout/breakout_strategies.py#L280-L337) | 0/0 | 0/0 | 14/3 | 22/6 | 12/1 |
| [StocksXMore_XLatencyArbitrage](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_complete.py#L68-L98) | 285/3 | 453/34 | 508/144 | 504/100 | 403/287 |
| [StocksXMore_XETFNavArbitrage](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_complete.py#L148-L179) | 333/4 | 508/54 | 315/14 | 400/127 | 340/274 |
| [StocksXMore_XIcebergOrders](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L84-L135) | 214/26 | 147/140 | 151/53 | 92/6 | 85/58 |
| [StocksXMore_XArrivalPrice](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_final.py#L197-L243) | 343/5 | 505/50 | 322/7 | 388/104 | 348/196 |
| [StocksXMore_XVWAPExecution](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_strategies.py#L25-L76) | 343/5 | 505/50 | 322/7 | 388/104 | 348/196 |
| [StocksXMore_XTWAPExecution](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/execution/execution_strategies.py#L83-L133) | 293/4 | 461/22 | 312/9 | 289/287 | 310/239 |
| [StocksXMore_XKyleLambda](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/microstructure/micro_strategies.py#L429-L452) | 448/16 | 425/167 | 293/22 | 331/37 | 330/40 |
| [StocksXMore_XCVaRPosition](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/risk_management/risk_strategies.py#L292-L358) | 246/13 | 228/83 | 106/25 | 108/51 | 67/82 |
| [StocksXMore_XEMACrossOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/phase2_trend_batch_optimization.py#L27-L75) | 26/5 | 20/8 | 12/4 | 40/19 | 37/11 |
| [StocksXMore_XMARibbonOptimized](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/phase2_trend_batch_optimization.py#L205-L262) | 427/27 | 412/419 | 356/187 | 404/32 | 410/32 |
| [ViprasolTargets_Vmomentum](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/strategies.py#L39-L62) | 68/31 | 26/291 | 10/181 | 59/46 | 46/119 |
| [ViprasolTargets_Vrsi_reversion](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/strategies.py#L65-L121) | 13/2 | 16/106 | 13/15 | 18/108 | 9/73 |
| [ViprasolTargets_Vbollinger_breakout](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/strategies.py#L124-L165) | 20/15 | 15/231 | 12/177 | 50/83 | 17/169 |
| [ViprasolTargets_Vdonchian_breakout](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/strategies.py#L168-L206) | 22/15 | 22/263 | 12/179 | 46/71 | 40/76 |

## 冻结与复现

原版隔离复验的 72 条目标序列与初验逐字节一致。每策略对趋势、周期、冲击各 768 根及 257、513 根历史前缀做对照，共 72 组完整、144 组截断。三情景共 12,781 笔成交、5,661 次拒单。两档演示的独立账本分别为 5,062 / 417 和 5,582 / 2,700。逐笔对照还包括部分平空、费用、每日权益和空头天数。候选重验 22.635 秒，正式成交与前缀回放 181.405 秒，原版与独立账本复核含两档演示 87.221 秒。复核两库全部 117 + 4 条已收录定义，再导入新增为零。冻结清单摘要为 `c52b61341ba7bc7da352fdde5833c01af3459cbd00c3c016d64c4a0927bf0eca`，包含运行器、依赖版本及本批记录摘要，环境变化会改变摘要。

准备两份离线 Git 树 X 和 V，HEAD 分别为 21220e21bffb47e314da01924db0138f076b1afd 和 4f62d22c64978929913def8df14fb6208713358d。D 为新的私有临时目录。复现新增时 BASE 是基线的 tools/web/static 副本，需在副本的 sources 中加入本批已审的 Viprasol 固定源条目。对当前版本运行 build 只会检查已发布身份。发布验证需同一隔离运行环境，以下命令不部署。

```sh
python tools/import_daily65.py "$X" "$V" "$BASE" "$D/intake"
python tools/validate_bulk_strategy_catalog.py validate "$D/intake/candidates.json" --results "$D/results" --workers 2
python tools/validate_bulk_strategy_catalog.py publish --root "$BASE" --results "$D/results" --proof-dir "$D/proofs" --workers 2
cmp "$BASE/opensource-strategies-074.json" tools/web/static/opensource-strategies-074.json
python tools/verify_daily65.py "$X" "$V" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" tools/web/static/opensource-strategies-074.json --inventory "$D/intake/inventory.json"
export NODE_OPTIONS=--v8-pool-size=1 UV_THREADPOOL_SIZE=1 STOCKLAB_UI_FAILURE_DIR="$D/failures"
mkdir -m700 "$STOCKLAB_UI_FAILURE_DIR"
python tools/release_batch.py run "$D/plan.json" "$D/result.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk65
```

本轮将两档 HTTP 与 HTTPS 拉取式 V2 按固定 ID 分组，每档 V2 两路，每条每档六个场景，按 ID 与版本核对。Chromium 独占时段单页顺序回测两档，并单独比较策略详情和 Studio 的完整风险说明。上面的命令给出低并发复现方式。所有回测限临时云端测试实例，不涉及生产认证、真实私有库或外部执行器。
