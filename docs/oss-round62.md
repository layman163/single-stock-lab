# 第 62 批 · 按上游记录计数

以 526467a 为基线，882 条可回测开源记录新增 8 条至 890 条，离 1000 条还差 110 条。29 条原生另计。此次按已发布源码中的实际入口计数，不主张 8 个独立逻辑族。既有分片、策略 ID、历史报告和共享引擎不变。

## 收录口径

历史相似清单的 11 项中，8 项有现成的三种可对照的日线目标接口。另两项 Rust 和一项波动目标记录未在此批复验。历史相似判断保留为说明；同文件摘要允许按真实定义导入，源文件改变仍需人工复核。新记录使用原始上游类或函数、源码文件及行范围、固定版本、作者与许可，不生成参数组合。导入和发布检查来源身份，带行号的同仓库、同路径、同文件摘要和同定义行范围不会因适配器换名重复进入。旧记录缺少行号时退回原类、函数或入口名，不能仅凭旧元数据识别所有别名。稳定 ID 和同名入口保护仍生效。相同指纹、规则或三行情方向轨迹不再单独阻止发布。无探针成交、篡改回放或不符合许可仍不通过。历史报告中按独立性剔除的判断只适用于当时口径。

## 许可和原始执行

- [StocksX Team · MIT](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/LICENSE) 的 StrategyScorer 用方向乘次日收盘收益，不扣费，不调用波动仓位函数。VWAP 只用日线代理。两条沿用第 42 批候选 ID，未改变原类。
- [Devin Liang · MIT](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/LICENSE) 筛查时 1 星。simulate_strategy 单股手工权重 1、每日固定敞口，收盘兼作调整收盘，禁杠杆，按前日权重乘收盘间收益。原默认零佣金和零滑点，另核验 0.1% 佣金及 0.2% 滑点。两种波动降仓规则演示成交与拒单相同，分别来自真实函数。
- [ludoonchart · MIT](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/LICENSE) 筛查时 0 星。逐日目标按次日收盘收益结算，核验默认换手费 0.1% 加滑点 0.05% 及零成本。社区验证有限。

原目标与流式目标逐日对照。平台收盘按实际权益折整股，次开市价、单边 0.05%、无额外滑点，不模拟借券和强平。原版没有等价整股委托，平台订单、费用、权益和拒单用独立账本校验，收益不可与原版直接比较。拒单可能使实际仓位持续偏离目标。

## 成交 / 拒单

| 原入口 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StocksXSignal_XVWAPReversion](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/trend/trend_complete.py#L497-L539) | 140/2 | 123/23 | 157/33 | 80/36 | 94/78 |
| [StocksXSignal_XWedgePattern](https://github.com/iiooiioo888/StocksX_V0/blob/21220e21bffb47e314da01924db0138f076b1afd/src/strategies/pattern/pattern_strategies.py#L284-L340) | 33/3 | 32/11 | 0/0 | 0/0 | 9/0 |
| [LiangDaily_Latr](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L98-L106) | 1/3 | 2/11 | 8/2 | 3/1 | 6/4 |
| [LiangDaily_Lannual_std](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L120-L126) | 1/3 | 2/11 | 60/8 | 282/26 | 351/11 |
| [Ludoon_Qmomentum_skip](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L141-L144) | 22/3 | 22/51 | 16/6 | 9/172 | 24/76 |
| [Ludoon_Qrsi_trend](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L153-L156) | 32/17 | 18/298 | 6/197 | 61/47 | 40/73 |
| [Ludoon_Qaroon](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L109-L114) | 48/30 | 43/245 | 12/173 | 52/50 | 40/91 |
| [LudoonCalendar_Qibs_reversion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L183-L187) | 141/22 | 134/213 | 115/95 | 101/34 | 74/177 |

8 条均有演示成交。两档共计分别 418/83 和 376/863，三行情 1600/1390。IBS 反转在 1 万演示最低约 501，周期探针 10 万最低约 4212。RSI 趋势在 10 万演示仅 18 笔成交，298 次拒单。各策略都在目录说明中列出样本风险。

## 解耦范围和代价

- 目录提交 96217fd。单独的适配器提交 1c57ad5 把 39、44、45、46、47 五个导入器的下单生成逻辑移到 `tools/daily_target_adapter.py`。每个来源仍负责固定 Git 对象、许可、真实定义行及原框架对照。仅把人工审阅的本地公式交给 DailyTarget.build，不执行上游入口。原类、向量引擎及评分器在隔离验证进程内运行。报告和实际撮合不作为信号输入。
- DailySignal.step 仅接收当前日线和自身已积累的历史，输出收盘目标。DAILY 按实际权益逐日折股，ON_CHANGE 只在目标变化时发单，记忆的是已请求权重，拒单不导致自动重试。两者都使用现有次开市价经纪实现。新源需要先声明所需能力，例如 `DailyTarget("daily", frozenset({"minute_bars", "margin"}))` 会在构建阶段列出缺失能力。没有分钟线、跨资产、盘中路径、限价、原滑点、外部信号或保证金支持。能力声明由适配者审核，不能自动识别未声明的依赖。
- 五个导入器删除 70 行、增加 10 行，新增共享模块 64 行，合计净增 4 行，不含 77 行回归测试。相同环境固定三仓库，分别预热一次后五次构建 8 条的中位数从 228.04 毫秒变为 244.74 毫秒，未证明运行加速。没有可比较的人工工时记录。目录新增 8 条，纯重构新增 0 条。六仓库合计 119 条记录重新从源核对，未对 119 条分别跑双档网页。八条候选及库存 JSON 重建前后逐字节相同。重构后从 526467a 的静态目录全新发布，分片与清单均与重构前字节相同，原始目标文件 SHA-256 为 `dfc98390bbf062e3170cbc487810f7203390f4e9e3e1660380a3dd811b7a7067`。
- 8.221 秒隔离验证，65.246 秒发布，33.657 秒原版及双档账本检查。三组 768 根行情和每组 257、513 两个截断，24 份完整账本和 48 份前缀。冻结清单摘要 `6a4416604c25f3fbb033dcc3a367d671efdc5c9ccc7205d4573c19aeaebcae29`。
- 第一次 Chromium 在第二条 10 万档收到 400，未记录返回正文，原因未确定，整轮未采纳。增加测试错误诊断，收紧 Node 线程池和 CPU 亲和性后重跑。10 万档认证 HTTPS 拉取执行器 V2 115.308 秒、双档 Chromium 77.889 秒、10 万档 HTTP 15.433 秒。
- 1 万档补验 HTTP 和 V2 两路分别 86.828 和 80.796 秒，ID、版本、每条 6 场景和 418 笔合计一致，两档均核对全体记录。管理页和 Studio 逐字检查 8 条风险提示。云端自有子进程回收器等待了 324 个后代，串行浏览器时段未并跑其他回放。

## 复现

A、B、C 依次为上述固定版本的 StocksX_V0、quant-research-platform、quant-backtest-strategies Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily62.py "$A" "$B" "$C" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 2
git archive 526467a tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily62.py "$A" "$B" "$C" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-071.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk62
```
