# 第 47 批 · 三个仓库的独立日线目标

基于 4f9e26b，新增[分片 056](../tools/web/static/opensource-strategies-056.json)的 4 条规则。原版入口都是单标的目标函数。累计 803 条可回测开源策略，合并旧别名后 800 组。10 万演示中 703 条有成交、100 条无成交，另有 52 条目录排除项。保留历史分片和报告，未修改第 46 批导入器、撮合、认证或任务上限。

## 筛查与排除

从既有来源继续查 30 位维护者的其他项目，粗筛 69 项，58 棵新树命中 5 条函数记录。按策略名称组合和策略库规模定向查找的另 14 棵树命中 30 条记录。函数数包含工具函数和指标。此轮没有从这两组直接录用，回到既有 Git 缓存核对明确的交易规则。三个采用仓库在各自初筛记录均为 0 星，未获得广泛社区验证。

* [Day Trade 1000](https://github.com/Essa-Shakeel/daytrade-1000/tree/4247bea31f610d79c70555debb0d96d08f40fa31) 声明 100 个基础规则各十组参数，要求当日平仓。若要验证需支持开盘信息可见时点和日内平仓等，不能用次日开盘代理；未逐条验证，不能计作 100 个独立候选。
* [Jun-Patel](https://github.com/Jun-Patel/Strategy-backtesting-engine-prod/blob/f9bce5a5bf139ef3db56010be1435fa689d3440d/src/backtester/engine.py) 使用当日收盘成交、费用后分数股和末日强平。[Softpandaa](https://github.com/Softpandaa/seasonal-anomalies/blob/e48449040197d171bcb2251cfc0cf836b514ad7a/src/strategy.py) 用下一行交易日标记生成当前仓位。两者都未移植。
* 5 个目标进入隔离预检。ibs_reversion 虽有成交，但将 Ozsoy_stochastic 的高低区间缩至一根并改变退出阈值，锁存结构相同。已加入[拒收清单](../tools/near_duplicates.json)。同批也未计入相似的随机和 CCI 阈值变体。

## 交易语义

代码保留原作者、MIT 全文、修改声明、固定源链接、行号及源码和依赖 SHA-256。平台按收盘权益定整股、次开市价、单边 0.05%，不额外模拟滑点。原成本和收益不可直接比较。

* ludoonchart 的 [MIT 日历规则](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/LICENSE) 从自然月 28 日跨月持有到次月 3 日。已有 QuantiHack_s39 从每月首条数据起数五个交易观察日，不能跨月提前进入。沿用第 46 批逐日再平衡，原引擎是前日目标乘收盘收益，按换手扣费 10 基点与滑点 5 基点，另核对零成本。
* mangalvinayak13-vin 的 [MIT CMFTrend](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/LICENSE) 以日内收盘位置乘量的滚动合计给出正值持有、否则空仓的完整目标，不需要成交反馈。按第 45 批原引擎对照真实账户，原版目标变化时按次开权益和开盘价定股、买入缩至可付股数，默认佣金 0.1%、滑点 0.05%。平台保留目标变化时点和拒单后不补单，股数和实际成交可不同。
* Aryan Gorde 的 [MIT Quantlab](https://github.com/aryangorde8/quantlab/blob/caa394ac1f673b2999574010a9a7e47b612701c7/LICENSE) 两个函数只接收单一收盘序列，分别是单慢线加连续缩仓、双速任一满足即可恢复且只在高波动时减仓。原始目标在趋势、周期、冲击分别有 57、40、54 天的有仓与空仓判断不同，另有 20、48、4 天前者部分持仓而后者满仓。使用默认参数，扩展波动仅累积至当前日。隔离观察末次 shift 的输入，逐日核对原函数的后移输出、未插桩调用及增量实现，避免重复后移。[原收益函数](https://github.com/aryangorde8/quantlab/blob/caa394ac1f673b2999574010a9a7e47b612701c7/quantlab/backtest.py) 用合成收盘收益和每日 0.0001 的测试防御收益检查换手成本 0.1% 和零成本，两者不改变原目标。平台仅逐日回放两个独立权重函数，不移植[组合实验](https://github.com/aryangorde8/quantlab/blob/caa394ac1f673b2999574010a9a7e47b612701c7/run_research.py#L57-L83)的三倍基金、国债和债券动量，不计算闲资收益，不能视为原组合业绩。

## 成交 / 拒单

| 规则与源行号 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [LudoonCalendar_Qturn_of_month](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L199-L202) | 105/39 | 59/142 | 66/75 | 46/114 | 28/130 |
| [LabFlow_BCMFTrend](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/volumerules.py#L50-L77) | 52/17 | 12/37 | 8/9 | 0/23 | 4/21 |
| [GordeWeights_Avol_managed_regime](https://github.com/aryangorde8/quantlab/blob/caa394ac1f673b2999574010a9a7e47b612701c7/quantlab/strategies.py#L43-L77) | 57/6 | 60/14 | 34/7 | 64/12 | 22/38 |
| [GordeWeights_Atrend_ladder_vt](https://github.com/aryangorde8/quantlab/blob/caa394ac1f673b2999574010a9a7e47b612701c7/quantlab/strategies.py#L80-L136) | 13/5 | 12/63 | 11/48 | 28/42 | 38/52 |

四条均在两档演示成交。1 万合计 227 笔成交、67 次拒单，10 万为 143 笔、256 次拒单，三行情合计 349 笔、571 次拒单。整股取整后的余款会影响次日能否付清跳空和费用，满仓目标可能长期无法实现。CMFTrend 在周期行情 23 次拒单、零成交。各项最低权益均为正。每条详情列出实测风险，Chromium 逐条检查可见性。

## 本轮验收

* 三个仓库合计审计 21 条新旧来源。新增条目隔离演示验证 5.34 秒，重新发布 41.89 秒，逐条覆盖三行情 768 根及 257、513 根前缀，共 12 次完整、24 次截断。原版与独立账本核对 7.55 秒，另核两档演示 22.69 秒。
* 冻结清单摘要为 `bf42e213678ff9ec0613ed200af3dbf838188abc88818bda5a694648f01d7472`。四槽双路验证 76.82 秒，覆盖 HTTP、Chromium 两档与 V2。小资金 HTTP 与 V2 另耗 96.44 秒。每档 V2 各 24 个场景，四个 ID 和成交总数均与演示一致。
* 核心 81 项、CLI、专项回归 75 项通过。各阶段可重叠，耗时不能直接相加。

## 复现

A、B、C 分别指上述固定版本的 4realinsane300/quant-backtest-strategies、mangalvinayak13-vin/Backtest-lab 与 aryangorde8/quantlab Git 目录，D 指临时目录。

```sh
python tools/import_daily47.py "$A" "$B" "$C" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 4f9e26b tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily47.py "$A" "$B" "$C" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-056.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk47
```
