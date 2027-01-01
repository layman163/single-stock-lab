# 第 46 批 · 两种日线目标与再委托

基于 715822d，新增[分片 055](../tools/web/static/opensource-strategies-055.json)。8 条通过隔离的规则，两档演示都有成交。原分片、撮合、认证与历史结果保持不变。

## 来源与筛选

沿已有来源的 45 个 GitHub 维护者检查各自首 100 个公开仓库，按缓存、非 fork、许可证元数据、仓库大小和关键词粗筛出 25 项。重点检查相关作者的其他项目和已有向量引擎尚未覆盖的模块。以下两个项目在各自筛查时均为 0 星，社区验证有限。逐文件从固定 Git 对象读取，保留 MIT 全文、修改说明、作者、行号和 SHA-256（含引擎与许可文件）。

* ludoonchart 的 [quant-backtest-strategies](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/LICENSE) 共有 28 个公开策略函数。排除常见重复交叉、反转和用整个样本日期推断年频的波动目标等，9 个进入对照。momentum_skip 与 StockForge_momentum_12_1 都是跳月后两点正动量；rsi_trend 与 HK_BandRSI 共用双阈值强弱锁存；aroon 在 Saraid_AroonIndicator 高低点先后上增加近期高点阈值。三者保守排除并记入[同文件拒收、变更待复核清单](../tools/near_duplicates.json)。保留的 ma_slope 每日按斜率切换，变平或转负即清仓，已有 Lean_RollingSlope 只有入场条件，未定义该退出。
* mangalvinayak13-vin 的 [Backtest-lab](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/LICENSE) 另查 6 条。EquityCurveFilter 趋势行情有 1/768 个目标不符，暂缓。DrawdownBrake、TimeExit、ChandelierExit 三组 10 万探针均无成交，分别拒单 14、30、29 次，未改仓位重试。保留周五目标及海龟分层。后者按首次突破时的波幅锁定单位，每涨半单位才加一层，权重按收盘重算并封顶，退出只看收盘。与已有 Jesse_TurtleS1 依赖真实仓位及日内低点不同。

与[第 42 批的 QuantSim_QTurtleStrategy](oss-round42.md)另作对照。旧规则双向突破收盘通道，按相对初始入场的总距离重算层数，可跳层或降层，止损锚不跟随最近加仓。新规则只做多，收盘突破前高才开仓，每日最多加一层，止损锚随最近加仓上移，跌破前低或止损才退出。StocksXSignal_XTurtleTrading 则仅在突破当日给方向，无此状态。按冻结的两批原始目标，趋势、周期、冲击的正/负目标天数分别为 QuantSim 的 320/357、257/309、226/322 与本批的 208/0、180/0、203/0。目标变化次数分别为 691、604、579 与 42、102、166。

## 回放口径

* [Ludoon 原引擎](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/backtest/engine.py#L68-L80) 用前一日目标乘收盘到收盘的收益，按换手扣 10 基点费和 5 基点滑点。逐日对照持有权重、换手、净收益、累计权益，另跑零成本。原版没有整股订单。平台每天按目标再平衡，即使目标不变也可能重新委托。追踪退出是收盘信号，不是盘中保护单。
* [LabGuards 原引擎](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/vectordriver.py#L14-L52) 复用[第 45 批](oss-round45.md)原账户对照。次开按当时权益和开盘价定股，买入缩量至可付，默认佣金 0.1%、不利滑点 0.05%。1 万、10 万默认与 10 万零成本逐日核对账户及订单。平台保留仅目标变化时委托，拒单后不补单。
* 两套目标均由历史行情独立生成，不用实际成交反馈。平台统一收盘权益定整股、次开市价、单边 0.05% 且无额外滑点。只对照原版目标与各自账本，不主张原收益等价或可投资。两档演示及三组探针的成交、拒单、最低权益写入各条说明。满仓时拒单可显著多于成交，例 trend_with_stop 在 10 万演示成交 30 笔、拒单 304 次。ma_slope 在周期探针最低约 17,759，在冲击探针只成交 3 笔。五组中未见非正权益。

## 逐项成交 / 拒单

| 原始源码行 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [Ludoon_Qma_slope](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L59-L62) | 12/2 | 14/18 | 15/6 | 32/22 | 3/125 |
| [Ludoon_Qhigh_proximity](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L147-L150) | 31/9 | 17/136 | 20/32 | 9/42 | 8/33 |
| [Ludoon_Qvol_expansion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L133-L137) | 19/10 | 21/42 | 13/48 | 6/47 | 8/98 |
| [Ludoon_Qtrend_low_vol](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L191-L196) | 86/26 | 42/186 | 20/31 | 22/22 | 15/46 |
| [Ludoon_Qtrend_with_stop](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L88-L106) | 54/29 | 30/304 | 33/42 | 50/64 | 40/57 |
| [Ludoon_Qsell_in_may](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L205-L208) | 11/3 | 15/15 | 12/9 | 12/25 | 11/27 |
| [LabGuards_BWeekdayEffect](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/seasonal.py#L43-L66) | 264/71 | 52/177 | 76/115 | 58/124 | 46/130 |
| [LabGuards_BTurtle](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/turtle.py#L28-L91) | 47/1 | 48/5 | 39/2 | 92/4 | 149/3 |

两档演示合计 524/151、239/883，三组探针合计 789/1154。目录合计 799 条可运行（10 万演示 699 条有成交、100 条无成交），796 组保守独立（696 组有成交、100 组无成交），另有 52 条已记录排除。本轮初选未通过者没有写入目录。

## 验收

候选正式验证 10.0 秒，全新隔离重放 70.7 秒，含 24 次 768 根行情、48 次截断。原版完整与 257、513 根截断逐日目标和成本对照、独立账本与完整成交权益证据比对 12.6 秒。原始目标冻结在 [batch46_orders.txt](../tools/web/tests/batch46_orders.txt)。两仓库审计覆盖 6 和 11 条（含上批 9 条）。标准四槽清单摘要 `88eecd59e64caaab903f56b44ec38407d0dd3446e9ddac40ea78d98f98dc6680`。HTTP、Chromium、V2 各两路，共 122.127 秒，10 万演示各 8 个 ID、各 239 笔。Chromium 两档资金。V2 在隔离的临时 HTTPS 站点和认证拉取进程上每条运行 6 个场景，未接触部署环境。

另用同一清单执行 1 万 HTTP 及 V2，合计 184.9 秒。HTTP 逐条校验成交、拒单与说明相符，V2 核验实际计划本金和 48 个场景，首场景成交与 HTTP 每条相符。两档原版演示与平台独立账本对照 32.7 秒。策略管理详情和 Studio 均逐条核对风险提示。81 项核心测试、命令行复现与 72 项定向回归通过。

## 复现

A、B 分别指上述固定版本的 4realinsane300/quant-backtest-strategies 与 mangalvinayak13-vin/Backtest-lab Git 目录，D 指临时目录。

```sh
python tools/import_daily46.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 715822d tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily46.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-055.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk46
```
