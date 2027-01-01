# 第 52 批 · 两套 Backtrader 账户的逐日对照

基于 0d39b4e，新增[分片 061](../tools/web/static/opensource-strategies-061.json)四条。826 条可运行开源，其中 10 万演示成交 724 条、无成交 102 条，另排除 52 条。保守合并历史别名后 823 组，距目标 177 组。另有 29 条原生，共 855 个可运行入口。未修改历史分片、撮合、认证或历史报告。

## 来源与筛选

沿用 Will Chien 和贡献者的 [ai-trader](https://github.com/whchien/ai-trader/tree/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic)，上批检索时 1155 星。[上游 GPLv3](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/LICENSE) 与[许可全文](../LICENSE)。新增三条，原五条连同新三条按固定对象重新审计。未引入模型推理。原版默认 0.1425% 单边费率，按现金 95% 除收盘价下单，保留小数股，卖出时按实际持仓全平。

另按 README 中 Backtrader、bt.Strategy、策略与 sizer 等词，排除已缓存目录并按许可筛查两组 13、8 棵树。大量类属于框架测试或多标的示例，finbot 已在第 18 批审查。选用 [JavaLuSir/backtrader_web](https://github.com/JavaLuSir/backtrader_web/tree/1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f)，检索时仅 1 星。[Apache-2.0](https://github.com/JavaLuSir/backtrader_web/blob/1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f/LICENSE)，附[许可全文](licenses/Apache-2.0.txt)。参考执行保留[原包装类及账户设定](https://github.com/JavaLuSir/backtrader_web/blob/1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f/btweb/backtest.py#L68-L153)，单边 0.1%，突破策略显式指定整数股数。分片保留各自修改版源代码、作者、修改声明、原类和依赖哈希。

五条进入实跑，四条验收。[KDJ 抄底](https://github.com/JavaLuSir/backtrader_web/blob/1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f/strategies/kdj_rsi_bottom_fishing.py) 探针有成交但演示出现 ZeroDivisionError。其首次 buy 未指定股数，实际使用 95% 现金，内部 30% 仅用于加仓状态。未修补或计入。另跳过重复的简单均线与阈值规则、正向 ago 的 DoubleTop、起始窗口存疑的 AdaptiveRSI 以及未证明可靠的其他模块。

## 规则差异

* TripleRsi 要求长周期强、中周期不过热，短期连续三根达标且相对两根前升幅超过 2%。从买单日起超过 60 个自然日且收盘跌破均线才能卖出。冲击样本无成交，周期只有一笔。
* MACD 要求两线同时为正且当日发生金叉，死叉卖出。与持续比较双线大小、外加均线趋势条件或穿越零轴有别。使用原 TA-Lib MACDEXT 的三段 EMA，周期样本无成交。
* RiskAverse 组合日线蜡烛路径波动、百日新高、成交量和高低区间，四项满足买入、至少两项失效才卖出。蜡烛路径为指标公式，不推断盘中成交先后。使用流式输入，百根预热后才交易，首根缺少前收盘不会进入交易时的 20 根窗口。名称不保证风险低，10 万演示最低权益约 51988。
* PGTrendBreakoutATR 要求收盘突破前 55 根最高价且高于 EMA200。用权益的 1% 除以三倍 20 日 ATR，95% 资金封顶，资金允许时至少一股。以前 20 根低点或从实际买价开始更新的最高收盘减三倍 ATR 作为退出阈值。只在收盘检查，无盘中止单或逐层加仓。

## 成交 / 拒单

| 源码 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [WCSignals_TripleRsiStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/rsi.py#L37-L104) | 10/0 | 10/0 | 4/0 | 1/0 | 0/0 |
| [WCSignals_MACDStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/macd.py#L6-L67) | 66/0 | 66/0 | 19/0 | 0/0 | 8/0 |
| [WCSignals_RiskAverseStrategy](https://github.com/whchien/ai-trader/blob/7681fe331fb638beab1ae20d3552c802bbaa9174/ai_trader/backtesting/strategies/classic/risk_averse.py#L7-L76) | 17/0 | 17/0 | 4/0 | 8/0 | 3/0 |
| [BTWeb_PGTrendBreakoutATR](https://github.com/JavaLuSir/backtrader_web/blob/1e47d24d655e0b2b074d8004ffbe36cd9c0a7d0f/strategies/pg_trend_breakout_atr.py#L44-L235) | 18/0 | 18/0 | 9/0 | 7/0 | 6/0 |

## 验收

* 固定 Git 对象按 AST 提取原策略、基类和指标。只在现有无凭证、无网络的 Bubblewrap 与 seccomp 隔离工作进程执行。禁用预加载与向量化整段执行，逐日传入 OHLCV。未运行外部项目安装脚本。
* 平台 4 × 3 × (768、257、513) 共 36 次隔离重放，用时 26.009 秒。原始类按三种市场、两档演示，各跑两种费率的完整与截断，共 120 次。含平台直接回放和 12 组独立账本验收共 20.109 秒。独立重算买卖股数、成交价、手续费、现金、持仓和每日权益。另测 ATR 风险单位、资金上限、最少一股与买不起一股边界。
* 三组探针合计 69 笔，两档演示各 111 笔，均无拒单。平台统一次开单边 0.05%，不能视作原收益。10 万演示 PG 原费率期末 118750.69，平台 118976.76。RiskAverse 分别为 51386.61 和 52198.45。
* [平台费率下的原版逐日委托](../tools/web/tests/batch52_orders.txt) SHA-256 为 `1b7cdde51226a3c52cc5f67bcf38689fd22de12abfbe9811d6292355688443cd`，冻结清单摘要 `80e980cf3c0dd5c9cdc02c4574fe4b6aac3d4cf3b5af8ce3fb06470fa4d09a9b`。
* 四槽验证 38.051 秒。双路 HTTP 9.630/9.228 秒、Chromium 26.672/28.813 秒、V2 37.670/33.186 秒。三入口各覆盖全部四条。Chromium 每条执行两档资金。
* 1 万 HTTP 与 V2 补验用时 61.275 秒，V2 两档每条各 6 个案例。四条详情及 Studio 风险说明均通过 Chromium 可见性验证。核心 81 项、历史及目录回归 90 项、CLI 复现实验通过。

## 复现

A、B 分别为上述固定版本的 whchien/ai-trader 和 JavaLuSir/backtrader_web Git 目录，D 为临时目录。

```sh
python tools/import_daily52.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 0d39b4e tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily52.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-061.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk52
```
