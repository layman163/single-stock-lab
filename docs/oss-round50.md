# 第 50 批 · 日线整根缺口与累计量权信号

基于 8ee5d42，新增[分片 059](../tools/web/static/opensource-strategies-059.json)三条。817 条可回测开源，717 条在 10 万演示有成交、100 条无成交，52 条排除。保守合并历史别名后 814 组，距 1000 组还需 186 组。另有 29 条原生。历史分片、身份认证、账户和撮合未改动。

## 来源与边界

本轮三个检索缓存按仓库名合并为 223 棵树，涵盖跨语言策略示例与 Python 策略集合，含历史待审库。按实际策略入口、持仓、数据需求和原版可运行性筛查，未逐仓逐条验收。[AlgoBulls](https://github.com/algobulls/pyalgostrategypool/tree/dd3c141252c15c8ed3b0e1715c75c5dd233a1d0e/pyalgostrategypool) 的 11 个 delivery 配置中 1 个用 15 分钟，10 个用 60 分钟。[trade-bot](https://github.com/sc0Vu/trade-bot/tree/2d2af4a11f44d6b35009d5620fae148718822490/crates) 锚定均价需要真实报价成交额，不能拿日典型价乘成交量替代。均未计入。

采用第 15 批曾列待审的 CrazyAlgo，筛查时 0 星。[MIT 许可](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/LICENSE)全文、作者、源行号和修改声明随代码保留。固定提交、许可证和依赖文件摘要由导入器和来源审计核对。10 个信号文件只选 3 个。买入持有、均线类、RSI、布林带与三根突破未能证明相对存量有足够差异。

* 整根缺口严格比较今天与昨天的高低区间，等收盘后才确认，接触即失效。不同于开盘跳空或缺口加趋势过滤。
* 穿越只在相邻收盘从一侧跨到另一侧时触发，下一根不再穿越即回零。[上游均价](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/indicators/vwap.py)从样本首日累计日线典型价与成交量。与此前拒收的滚动偏离反转方向和触发机制均不同。
* 回踩需前五根至少四次收在同侧，今天触及均价并收回原侧且实体同向。允许连续同侧。三种 768 根行情中穿越与回踩目标分别在 11、17、19 根上不同，整根缺口相对穿越差 14、21、24 根，相对回踩差 11、12、17 根。

上游 generate_signals 无账户、成交或成本输入。此次明确采用单列方向映射，+1、0、−1 为全多、空仓、全空。上游未规定原始股数，也没有与这些信号绑定的订单引擎。隔离调用其[单独的权重评估器](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/evaluation/backtest.py)，逐日核对滞后一根的持仓、换手费用与收盘收益复利，分别用默认 0.1% 和零成本，确认原信号一致。此映射由平台选定，不能声称复现原账户或原收益。

平台按当日权益乘目标除以收盘价向零取整，次开交易，单边 0.05%，不叠加原评估器的滞后或费用。满仓可能因费用或跳空被拒，实际持仓可持续偏离目标。未模拟借券、强平或额外滑点。1 万档穿越有一次平空后开多被拒，成交与费用各记一次。回踩两档各仅 4 笔，统计样本很少。成交、拒单、最低权益和限制均在条目展示。

## 实测成交 / 拒单

| 源码 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [CrazyAlgo_FullGap](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/strategies/gap_trading.py#L5-L36) | 60/20 | 46/27 | 10/2 | 8/2 | 10/2 |
| [CrazyAlgo_VWAPCross](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/strategies/vwap_crossover.py#L7-L41) | 33/3 | 20/10 | 10/4 | 19/5 | 21/6 |
| [CrazyAlgo_VWAPRetest](https://github.com/CrazyAlgo/technical-analysis-strategies/blob/49497e6183f8d6278365457a631fbeb87ba14fb3/src/technical_analysis/strategies/vwap_pullback.py#L7-L58) | 4/1 | 4/1 | 6/1 | 12/0 | 10/4 |

三组探针统一 10 万，106 笔成交、26 次拒单。1 万和 10 万演示合计分别为 97/24 和 70/38。三条均有成交，五种样本均未出现非正权益。

## 验收

* 全新隔离重放 3 × 3 × (768、257、513) 共 27 次，15.5 秒。原版逐日信号、权重评估器、9 组独立账本及两档演示核对用时 11.3 秒。检查实际带符号股数、成交价、费用、拒单、空头天数、每日权益与截断一致性。
* [三行情方向记录](../tools/web/tests/batch50_orders.txt) SHA-256 为 `e2c6a8a551ae3d88f7750fe24279f3e7b368ab9c757fb03468c3efcbf64e0e76`。冻结摘要 `b065112109f96ed3819f126eac2f299de0f8171f8164aef7cb5ebd6086ca88e6`。
* 共享 4 槽实跑 32.407 秒。双路 HTTP 7.823/8.317 秒、Chromium 21.471/27.899 秒、V2 22.090/32.402 秒。三入口各覆盖三条，10 万演示均合计 70 笔，Chromium 两档均执行。另跑 1 万 HTTP/V2 与详情、Studio 风险文本断言。

* 1 万 HTTP 与 V2 共 49.088 秒，V2 两档每条各 6 个案例。三条风险说明均通过 Chromium 可见性检查。核心 81 项、分批回归与目录 85 项、CLI 复现实验通过。

## 复现

A 为上述固定版本的 CrazyAlgo/technical-analysis-strategies Git 目录，D 为临时目录。

```sh
python tools/import_daily50.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 8ee5d42 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily50.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-059.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk50
```
