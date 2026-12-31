# 第 31 批 · 原始市价委托与独立方向

从 3c6299c 增加[分片 040](../tools/web/static/opensource-strategies-040.json) 的 10 条。603 项中 484 条默认演示成交，67 条无成交，52 条排除。可回测 551 条，沿用历史三对合并后为 548 组，其中 481 组演示成交，离目标还差 452 组。

## 筛选与去重

复用第 30 批 57 库 206 文件的 267 条函数记录，按固定 Git 对象重读并核对 SHA-256。按名称、参数与移除文档字符串后的函数体分组，得到 254 种文本。重名同参方法可能归在一起，这个数字只用于筛查。命中包括回测指标、抽象接口、生成器、刻意前视样例、组合配置和重复实验入口。未声称对每个函数进行了完整动态审计。

- 原队列命中 Bui Gia Huy 的 14 个函数，追溯到成本实验的 7 条序列，取两条。排除买入持有、常见均线与 RSI、与现有策略相近的标准分及同系列 RegimeV2。
- 从更早的缓存追溯 Vinay Voleti 的分发函数，三条取两条。跳过简单均线交叉。
- 补充定向检索的 17 棵树中 11 库命中 52 个函数。沿 Bernard Monagan 的 on_bar 入口核对 extra_strategies 的 10 个类，取六条。跳过均线、MACD 和普通 ROC，默认 Williams %R 等于原始随机值减 100，两者的穿越规则只留一个。
- 不使用依赖盘中止损的 aryashreep、依赖全样本或外部输入的规则。新条目之间及与已有三行情记录之间的成交方向签名无碰撞。相同指标也比较交易状态和退出条件。历史无完整签名条目仍有漏判可能。

## 固定来源与原版核对

每条保留许可全文、作者、修改说明、GitHub 固定链接和相关源文件 SHA-256。原版代码仅由[离线验证器](../tools/verify_daily31.py)在 Bubblewrap 和 seccomp 隔离后读取执行。单源同进程复用已核对模块，组合实验按行情和前缀长度缓存，发布不读旧回放结果。

1. [Bernard Monagan 的 backtester](https://github.com/bmonagan/backtester/blob/ba5156ec58f8d240af7b09b476fa8493171228d3/src/backtester/extra_strategies.py)（[MIT](https://github.com/bmonagan/backtester/blob/ba5156ec58f8d240af7b09b476fa8493171228d3/LICENSE)）。运行原策略、引擎和账户，记录入队的有符号数量，核对下一开盘成交时间、数量、价格和原佣金。默认零佣金及每笔固定 5 货币单位压力情景的完整委托一致。保留每次 100 股，参考与平台均只做多。平台按实际持仓同步，每根只执行当日规则产生的订单。随机值使用原始 K，CCI 用典型价并仅回穿正负 100。通道使用前日上轨与当日下轨穿越，区别于 Quant100_083 的中线退出。跟踪规则突破前高，区别于 Quant100_084 的最高收盘，持有期只在收盘检查退出。云层取 26 根以前，VWAP 恢复比较昨日均价。
2. [Bui Gia Huy 的 Quant_Trading](https://github.com/giahuygiahuy271105-create/Quant_Trading/blob/8200239660835496ef6db0a02680ef64ec262e45/notebooks/03_03_cost_analysis.py)（[MIT](https://github.com/giahuygiahuy271105-create/Quant_Trading/blob/8200239660835496ef6db0a02680ef64ec262e45/LICENSE)）。提取实验的 build_all_signals，调用原特征、风控依赖和引擎，沿用默认关闭止损。RegimeV1 保留被均线方向屏蔽的内部 RSI 状态，NaiveAvg 的均线只投 0 或 1，另两项允许负票。分别断言开头恰有 199、49 根预热缺失，按预热比例设置原版缺失告警阈值。核对原收盘收益对应的滞后一日方向和默认零费用，以及佣金 10、滑点 5 基点与年化 3% 借券压力下的方向及扣费。平台只映射为负一、零、正一股，不模拟借券和强平。
3. [Vinay Voleti 的 stock-trend-lab](https://github.com/voletivinay532-cell/stock-trend-lab/blob/b21f8f39a8018792574d1a8227aa8085256df82b/src/stocktrend/signals.py)（[MIT](https://github.com/voletivinay532-cell/stock-trend-lab/blob/b21f8f39a8018792574d1a8227aa8085256df82b/LICENSE)）。使用配置中的年化常量和原指标、默认 positions_for、run_backtest。分别按零、默认 10 和 200 基点对照滞后一日持仓及换手后收益。MACD 和趋势都满足即可持有，区别于 RanMACD 仅金叉入场。RSI 从下方回升入场，达到上限即退，区别于等待下穿退出。平台使用所选收盘行情和零或一股。

## 成交与拒单

标准回放按日线收盘决策，次开市价，单边 0.05%，不模拟原滑点。上游收盘收益、分数头寸及成本无法与此直接比较。原版参考仓位一致性针对测试输入，拒单会影响后续持仓。以下为合成样本，不能当作可投资业绩。

| 规则 | 10万演示成交 | 1万演示成交 / 拒单 | 趋势成交 | 周期成交 | 冲击成交 |
| --- | ---: | ---: | ---: | ---: | ---: |
| StochasticOscillator | 17 | 14 / 15 | 12 | 40 | 32 |
| Cci | 11 | 10 / 14 | 10 | 40 | 28 |
| KeltnerChannel | 12 | 12 / 0 | 9 | 33 | 17 |
| AtrTrailingBreakout | 32 | 32 / 0 | 11 | 37 | 25 |
| IchimokuCloud | 10 | 10 / 0 | 9 | 27 | 17 |
| VwapMeanReversion | 21 | 16 / 60 | 14 | 34 | 36 |
| RegimeV1 | 31 | 31 / 0 | 17 | 20 | 12 |
| NaiveAvg | 45 | 45 / 0 | 24 | 60 | 50 |
| macd_trend | 56 | 56 / 0 | 21 | 15 | 17 |
| rsi_reversion | 11 | 11 / 0 | 8 | 32 | 16 |

10 万演示合计成交 246 笔，三类 768 根行情合计成交 723 笔，均无拒单。1 万演示合计 237 笔，拒单 89 次，已按条目显示。持仓量保持原规则。所有完整轨迹均检查 257、513 根截断权益和成交前缀，独立账本复算成交日、方向、数量、价格、手续费、拒单及每日权益。首次隔离验证最终条目用时 12.419 秒，新鲜发布重放 107.480 秒，重新运行上游及核对 30 组账本用时 16.688 秒。

清单摘要 `6c737694ae5fb05e3a7764e8273178ce2597be3466a8db8f1fa3079905b9dfea`，四个槽位，双路分片各 5 条。并发阶段 129.866 秒，含启动的命令耗时 134.248 秒。逐条 HTTP 13.256 / 15.463 秒，Chromium 双资金共 20 场 98.493 / 98.754 秒，V2 隔离回测共 60 场 123.533 / 129.859 秒。

两档演示和三类合成行情未见非正权益。81 项本地核心测试、16 项专项及目录测试与 CLI 复现通过。Chromium 逐条确认管理页及 Studio 展示完整风险提示。

## 复现

A、B、C 分别指上述固定版本的 backtester、Quant_Trading、stock-trend-lab Git 目录，D 指临时目录。

```sh
python tools/import_daily31.py "$A" "$B" "$C" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 3c6299c tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily31.py "$A" "$B" "$C" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-040.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk31
```
