# 第 51 批 · Backtrader 经典策略与小数股账户

基于 8b265b1，新增[分片 060](../tools/web/static/opensource-strategies-060.json)五条。822 条开源可回测，其中 10 万演示 720 条有成交、102 条无成交，另有 52 条排除。保守合并历史别名后 819 组，距目标 181 组。加上 29 条原生，共 851 个可运行入口。未修改已有分片、引擎、认证或历史结果。

## 筛查

[固定版 LEAN](https://github.com/QuantConnect/Lean/tree/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827/Algorithm.CSharp) 903 个 C# 文件按顺序筛查。去掉单行注释后，636 个无显式 Resolution.Daily，158 个无 AddEquity 调用，34 个混用更细粒度，32 个无所筛下单调用，32 个路径带 Regression。余 11 个为人工复核入口。此检索可能漏掉间接调用。未重复收录已有 RollingSlope。模板、期权、期货、组合、外部经济数据、波动率演示和 Renko 回归例不计入。[Accord](https://github.com/QuantConnect/Lean/blob/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827/Algorithm.CSharp/AccordVectorMachinesAlgorithm.cs) 在周一开盘十分钟后调度。[模糊推理](https://github.com/QuantConnect/Lean/blob/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827/Algorithm.CSharp/FuzzyInferenceAlgorithm.cs) 用剩余保证金折算股数。本机没有 .NET 或 Mono，未执行这些 C# 代码。仅有方向近似不足以还原账户。

[Fastquant](https://github.com/enzoampil/fastquant/blob/df3c3676140da56d8f47d8c30821ee6a82d8e0f2/python/fastquant/backtest/backtest.py#L207) 开启收盘成交。[Quant101](https://github.com/ruuOnChain/101-Quant-Strategies/blob/9dea928b75759a6ef97dc8b2dbb75900a7b5be1f/src/quant101/engine.py) 有漂移仓位、10% 交易带、利息和日内第二次成交。均未按简单方向替代。

采用 Will Chien 和贡献者的 [whchien/ai-trader](https://github.com/whchien/ai-trader/tree/7681fe331fb638beab1ae20d3552c802bbaa9174)，筛查时 1155 星。[GPLv3](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/LICENSE) 按第 3 版分发，见[许可全文](../LICENSE)。分片含修改版源码、修改日期、源链接、策略和辅助文件哈希。只用 classic 中的确定性 Backtrader 类，未调用任何模型。15 个非初始化模块中选 4 个文件共 5 个类。排除买入持有、常见简单均线、布林带、RSI、阈值 ROC 等。DoubleTop 使用正 ago，AdaptiveRSI 初值涉及窗口边缘，未按前缀安全认定。其余未证实的类不计。

## 交易规则与风险

按[上游配置](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/utils/backtest.py#L204-L230)调用 PercentSizer(95)，空仓时买可用现金的 95% 除以收盘价，保留小数股，离场卖出实际持仓。仅用已到达行情。次开市价。原版和平台使用相同测试初始资金和行情，分别按上游默认单边 0.1425% 与平台 0.05% 运行原始类，逐日比较各自的订单、现金、持仓、成交价、费用、拒单与权益。平台复核使用后者的委托，费用变化会传导至后续股数。无额外滑点，不代表原版业绩。

* Momentum 用正动量入场，跌破均线清仓，均线下仍可再买。与已有双阈值动量、均线过滤 MACD 不同。冲击探针最低权益约 57274。
* ROCStoch 要求正动量同时慢 K 超卖，负动量同时超买才退出。两档演示均只开仓未平仓。ROCMA 要求正动量与上穿事件同日出现，负动量或下穿均能平仓。周期探针最低约 69498。
* [VCPPattern 和 AlphaRSIPro](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/indicators.py#L333-L487) 分别按量价同步收缩后突破、ATR 自适应阈值加趋势斜率交易。两档演示均零成交，各在探针中仅成交 4 笔。不得据此推断策略质量。

## 成交 / 拒单

| 源码 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [WCClassic_MomentumStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/momentum.py#L15-L56) | 52/0 | 52/0 | 37/0 | 95/0 | 105/0 |
| [WCClassic_ROCStochStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/roc.py#L15-L66) | 1/0 | 1/0 | 0/0 | 0/0 | 4/0 |
| [WCClassic_ROCMAStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/roc.py#L69-L120) | 16/0 | 16/0 | 9/0 | 39/0 | 29/0 |
| [WCClassic_VCPStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/vcp.py#L7-L95) | 0/0 | 0/0 | 4/0 | 0/0 | 0/0 |
| [WCClassic_AlphaRSIProStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/alpharsi_pro.py#L7-L108) | 0/0 | 0/0 | 0/0 | 3/0 | 1/0 |

## 验收

验证使用现有无网络、无凭证 Bubblewrap 与 seccomp 工作进程。仅从固定 Git 对象按 AST 提取所需原类、指标、基类，以标准日志替代上游项目日志，未安装上游包。适配版去除记录日志的基类，在 start 注册相同的仓位计算器。原类与平台均保留默认交易条件。测试以相同价格输入逐日对账，不依赖原项目的数据提供方。

* 候选实跑 3.432 秒。从基线目录全新生成 060 和索引，逐字节一致。三行情 768 根及 257、513 截断共 45 次平台重放，27.050 秒。
* 原类在三行情及两档演示、两费率、完整和两个截断下共 150 次重放。原版与独立账本、平台证明、双档直接回放核验共 24.422 秒。15 组探针账本合计 326 笔，演示每档 69 笔。实测均无拒单。另以跳空拒单、重新下单及篡改各字段的单测检查核对器。
* [原版平台费率委托](../tools/web/tests/batch51_orders.txt) SHA-256 为 `7c65460cd82bfaf776bb4c3fd9403e646586e72b27ba500a8114593dd80d6896`。冲击探针 Momentum 按原费率期末 78138.63，平台费率 85712.05，同为 105 笔，不能直接比较收益。
* 冻结清单摘要 `e18fc8ea04839907e862d35a5aaf97d81945c8cc9e237be90e2811cc12ad3eab`，共享四槽 48.063 秒。两路 HTTP 10.563/8.286 秒、Chromium 35.166/29.787 秒、V2 48.058/37.945 秒。三入口各覆盖五条，10 万均合计 69 笔。Chromium 逐条运行两档资金。
* 1 万 HTTP/V2 补验 76.658 秒，V2 两档每条各 6 个案例。五条详情和 Studio 的风险提示均通过可见性检查。核心 81 项、历史与目录回归 87 项及 CLI 复现实验通过。

## 复现

A 为上述固定版本的 whchien/ai-trader Git 目录，D 为临时目录。

```sh
python tools/import_daily51.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 8b265b1 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily51.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-060.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk51
```
