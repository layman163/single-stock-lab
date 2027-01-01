# 第 54 批 · Duckling 逐日整手委托

以 56bdc90 为基线，[分片 063](../tools/web/static/opensource-strategies-063.json) 增加 13 个可独立运行的开源规则。目录 905 条，10 万演示有成交 748 条、无成交 105 条，另有 52 条排除。可运行 853 条，合并历史别名后 850 组，距目标 150 组。另有 29 条原生，共 882 个可运行入口。未改历史分片、认证、共享撮合或旧报告。

## 来源及筛查

按仓库创建日期、体积以及中英文策略关键词分组查找 Backtrader 原类。两轮各读取 31、80 棵树，跨组去重后 105 棵，另有两次取源超时，未纳入。大量命中来自同一框架的分支、教学示例及测试。以下为保留下次复核的部分线索，尚未逐类核验授权与执行，均未计数。

| 仓库与固定树 | 筛查结果 |
| --- | --- |
| [ml4t/backtest](https://github.com/ml4t/backtest/tree/e87272043ff4ba7221a19822d8bec4b792af6182) | 61 星。多种仓位示例需要额外的信号列，需先找到原始生产函数。 |
| [Shadowell/StockPro](https://github.com/Shadowell/StockPro/tree/3d6ff9a01679c8d04be34fdc7b49ba59b96d48fe) | 合约、跨资产及高频占比较高，不能把这些输入降成单股日线。 |
| [JLLNANA/quant_research](https://github.com/JLLNANA/quant_research/tree/a12fdd1933020e19e9d5671be0ce3031c66cb584) | 有整手、涨跌限制、可选指数与自定义最低佣金、税费。需核实引擎注入 symbol 和原类参数兼容性。 |
| [CormacmacmCormac/trading-pipeline](https://github.com/CormacmacmCormac/trading-pipeline/tree/5820141ec27d89c6927373dac073c2b50cb90b4f) | 有独立基类，需区分日内、外部输入和另行计算点差的模拟路径。 |
| [patnamvamsi/CryptoTAEngine](https://github.com/patnamvamsi/CryptoTAEngine/tree/17e20a04e92712abf54db217faddc5860fb304b7) | 需核实信号模型、原始时间周期与买卖数量。 |
| [ypat999/quant-in-gpt-era](https://github.com/ypat999/quant-in-gpt-era/tree/02c8013f31aa93a27455f9bf8d0cd3dd6235e400) | 财务、日内和模型样本混合，暂缓。 |

既有 mista-wus 需要进一步核实保护单、跟踪及时间约束。TradeBot 的四条成交额依赖仍排除，其实验目录中按小数股买入的量价规则留待单独复核。

本批只选 [ZKLOCK/duckling](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/README.md)，固定对象 feb8b9a38934416ff8354ba2488f2267c9455b77，检索时 0 星，缺乏社区质量背书。固定提交作者 Frank36512，目录标记该项目贡献者。[上游 Apache-2.0](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/LICENSE) 与[随库分发的许可全文](licenses/Apache-2.0.txt)。固定树未发现 NOTICE。每条保留修改声明、原类文件及行号、许可、执行器、公共方法、配置及界面来源 SHA-256。没有执行原项目安装、交易服务或界面。

* 24 个混入 StrategyMixin 的类里，3 个模型命名样本未证实真实推理，GridTrading 需要逐层及可能多单的状态核验，MACD 简单交叉、WilliamsR 同构极值回穿和 VWAP 偏离回归按相似风险暂缓。
* 17 个进入初跑。GapTrading、MultiFactor 和 TripleScreen 在演示和三探针均无成交。KDJ 虽有成交，但与 Huo_StochasticStrategy 的极值区交叉结构近似，排除。剩下 13 条签名与历史拒收清单、代码结构和已存三行情成交方向对照。
* [回归测试](../tools/web/tests/test_daily54.py)独立重算逐日典型价及 CCI，三行情有 30 次退出触发入场信号价下方 5% 止损、未触发 CCI 回穿，与 Monagan_CciStrategy 的单一退出不同。海龟规则有 13 次日高突破而收盘未突破，卖出也看日低，与 Huo_TurtleTrading 收盘判定不同。DMI 须发生正向交叉且 ADX 达标，趋势强度类则需 ADX 上升及方向差或均线确认，两者的退出也不同。上述独立性指可观察的交易规则差异，不代表收益不相关。

## 原版与账户

[回测器](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/business/backtest_engine.py#L145-L170)给普通 Backtrader broker 仅设置佣金，[直接加载原生策略类](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/business/backtest_engine.py#L217-L231)。滑点和印花税只存配置，未进入此回测路径。不能套用另一个交易服务的费用。按[引擎默认](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/business/backtest_engine.py#L146)、[配置文件](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/config/config.yaml#L16)、[界面初值](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/ui/backtest_panel.py#L234)和平台默认四档单边佣金 0.03%、0.02%、0.1%、0.05% 各自重新执行。保留现金反馈，不能据此宣称原收益等价。

[共用计算](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/strategy_helpers.py#L66-L77)用现金 95% 按收盘向下取整百股，至少提交 100 股。另一些原类使用 90%、95% 或标准分决定的动态比例，不足一手跳过。布林带中轨逐次减半按股取整，不强制补整手。涉及成本和止损的内部入场基准沿用原策略的信号收盘价。日终观察高低价也只发次开市价单，无盘中保护。AlphaArbitrage 仅用价格偏离及动量评分做多，没有对冲腿、基本面或训练模型。

[导入器](../tools/import_daily54.py)只静态读取固定对象。原类及混入类在 Bubblewrap 与 seccomp 内执行，逐日喂入，禁止预加载。平台版内联依赖、类名加前缀，去除界面参数说明及文档字符串。[验证器](../tools/verify_daily54.py)按日记录原委托及账户，独立核对股数、成交价、现金、佣金、拒单、持仓、权益。三行情各 768 根和两档 1005 根演示均做 257、513 根截断，原参考 13 × 5 × 4 × 3 共 780 次。平台正式发布三行情 39 次完整及 78 次截断，按平台费率的[冻结委托](../tools/web/tests/batch54_orders.txt)检查账本。

## 实测成交及拒单

表内每格为成交笔数/拒单次数。1 万演示 345/23，布林带 15 次和 CCI 8 次拒单。10 万演示 425/0，三行情合计 1032/0。ATR 突破、放量均线、限幅破阻力仅探针成交，分别 15、4、8 笔。布林带趋势探针最低权益约 23577，双均线增强周期探针约 30304。两档持仓、拒单、低权益及稀疏样本风险逐条列入详情和 Studio。合成样本不能当作可投资业绩。

| 源类 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Duckling_AlphaArbitrageStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/alpha_arbitrage_strategy.py#L28-L306) | 20/0 | 20/0 | 16/0 | 34/0 | 21/0 |
| [Duckling_ATRBreakoutStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/atr_breakout_strategy.py#L12-L136) | 0/0 | 0/0 | 0/0 | 0/0 | 15/0 |
| [Duckling_BollingerBandsStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/bollinger_strategy.py#L12-L92) | 27/15 | 62/0 | 23/0 | 114/0 | 55/0 |
| [Duckling_CCIStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/cci_strategy.py#L12-L116) | 20/8 | 36/0 | 28/0 | 26/0 | 32/0 |
| [Duckling_DMIStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/dmi_strategy.py#L12-L135) | 18/0 | 18/0 | 21/0 | 35/0 | 27/0 |
| [Duckling_DualMAEnhancedStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/dual_ma_enhanced_strategy.py#L26-L228) | 10/0 | 10/0 | 9/0 | 39/0 | 27/0 |
| [Duckling_MAVolumeStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/ma_volume_strategy.py#L12-L122) | 0/0 | 0/0 | 0/0 | 0/0 | 4/0 |
| [Duckling_MeanReversionStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/mean_reversion_strategy.py#L26-L240) | 2/0 | 31/0 | 36/0 | 54/0 | 42/0 |
| [Duckling_MomentumBreakoutStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/momentum_breakout_strategy.py#L27-L259) | 36/0 | 36/0 | 36/0 | 26/0 | 20/0 |
| [Duckling_OBVStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/obv_strategy.py#L37-L168) | 116/0 | 116/0 | 46/0 | 38/0 | 40/0 |
| [Duckling_SupportResistanceStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/support_resistance_strategy.py#L28-L250) | 0/0 | 0/0 | 2/0 | 6/0 | 0/0 |
| [Duckling_TrendStrengthStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/trend_strength_strategy.py#L27-L220) | 34/0 | 34/0 | 25/0 | 29/0 | 19/0 |
| [Duckling_TurtleTradingStrategy](https://github.com/ZKLOCK/duckling/blob/feb8b9a38934416ff8354ba2488f2267c9455b77/strategies/turtle_trading_strategy.py#L12-L141) | 62/0 | 62/0 | 17/0 | 37/0 | 33/0 |

## 回放证据

冻结摘要 `0e2480e851ab6155f06b14736b17cc0f57cfeef2d7b770f3eadda022813fbbd8`，三行情委托 SHA-256 为 `0d84e1f99acdad6fdc691833bbf5e2daa62d910e532e1101ef0d60d20e88697c`。65 个规则与行情组合中 54 个组合的期末权益随费率变化，四档费率下成交和拒单笔数未变。不同初始资金的数量、成交和拒单则有明显差异。

全新验证 7.4 秒，发布回放 59.1 秒，独立账本及原版 71.9 秒。主清单四槽双路耗时 120.3 秒，HTTP 两路 19.6、17.3 秒，Chromium 双预算 75.1、65.0 秒，V2 120.2、106.3 秒。1 万 HTTP 与 V2 同清单分片补验 120.7、106.7 秒。浏览器逐条断言发送源码、入口、参数和两档成交、拒单数。V2 用独立临时 HTTPS 服务和经认证的隔离工作进程，核对每条版本与六场景、前缀及主场景成交，双档合计 156 场景。使用合成行情，未连接线上账户。

云端另通过 81 项核心测试、CLI 复现与 95 项策略及目录回归。Chromium 逐条验证策略详情与 Studio 显示完整风险提示，新建时清空旧提示。

## 复现

A 为上述固定版本的 ZKLOCK/duckling Git 目录，D 为临时目录。

```sh
python tools/import_daily54.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 56bdc90 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily54.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-063.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk54
```
