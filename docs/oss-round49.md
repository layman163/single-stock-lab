# 第 49 批 · TrendLab 固定股数日线回放

从 94d197a 开始，[分片 058](../tools/web/static/opensource-strategies-058.json)收录 9 条，累计 814 条开源可回测，811 组独立，另有 29 条原生。10 万演示中开源 714 条有成交、100 条无成交，另有 52 项排除。未改原撮合、原始分片、历史报告、认证或在线执行协议。

[TrendLab Contributors 的 MIT 文件](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/LICENSE)及四份源码的 SHA-256 在[离线参考执行器](../tools/trendlab_oracle.py)逐一锁定。仓库筛查时 1 星。分发的每份 Python 移植保留许可全文、署名、固定链接、行号与修改声明。没有打包第三方二进制文件。

## 原版与平台边界

[原版 run_backtest](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/backtest.rs#L264-L444)用已到达的历史切片和实际持仓计算信号，按下一根开盘价成交。采用九个原版 standard() 构造器，只做多、固定一股、不加仓。没有选用波动仓位或金字塔账户。原账户可透支，平台可因现金不足拒绝，故只声明已核验资金和行情范围。小额盈亏是单股持仓的自然结果，不能与满仓收益直接排名比较。

在无网络、无凭证、无仓库挂载的 Bubblewrap 中以 rustc 直接编译锁定片段，不运行 Cargo 构建脚本。编译仅挂载系统工具链、拼接源码、临时输出和系统库，限制 CPU、地址空间和文件大小。运行另起只读沙箱，先装 Studio 的 seccomp 和资源限制，再加载临时动态库。保留原策略、指标、固定股数撮合及费用计算函数。去掉序列化派生与未用模块，以行号替换纯记账时间戳，替换错误类型；未包含需要真实日历的开盘区间和依赖 sweep 的投票模块。没有运行整套上游应用或 GPU 版本。

[逐笔核验](../tools/verify_daily49.py)记录 Rust 原信号，按成交持仓复核 Python 增量实现。核对逐日现金、股数、权益、成交方向、价格与费用。原默认零费用零滑点、平台口径单边 5 基点零滑点、压力对照单边 7 基点加逆向滑点 3 基点，原版信号一致。压力配置只用于 Rust 和手工账本对照，平台没有额外滑点。三行情各 768 根及 257、513 根截断，27 份完整、54 份截断；两档演示另逐条核对。保留[原始委托序列](../tools/web/tests/batch49_orders.txt)。

## 35 个结构体分流

[固定策略文件](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs)逐项静态复核，22 项运行 Rust，只有下表 9 项完成发布验收。列值为成交笔数 / 拒单次数。

| 规则与原行号 | 1 万 | 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [TrendLab_STARCBreakout](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L624-L721) | 12/0 | 12/0 | 9/0 | 37/0 | 19/0 |
| [TrendLab_LarryWilliams](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L2093-L2211) | 128/0 | 128/0 | 57/0 | 47/0 | 73/0 |
| [TrendLab_HeikinAshiRegime](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L2221-L2308) | 148/0 | 148/0 | 143/0 | 86/0 | 172/0 |
| [TrendLab_Ichimoku](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L4466-L4603) | 2/0 | 2/0 | 3/0 | 35/0 | 17/0 |
| [TrendLab_DmiAdx](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L1258-L1371) | 36/0 | 36/0 | 23/0 | 43/0 | 35/0 |
| [TrendLab_MACDAdx](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L4125-L4272) | 90/0 | 90/0 | 41/0 | 33/0 | 29/0 |
| [TrendLab_OscillatorConfluence](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L4285-L4445) | 50/0 | 50/0 | 28/0 | 38/0 | 28/0 |
| [TrendLab_DarvasBox](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L1983-L2083) | 26/0 | 26/0 | 2/0 | 0/0 | 0/0 |
| [TrendLab_RSIBollinger](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L3975-L4111) | 11/0 | 11/0 | 8/0 | 26/0 | 20/0 |

两档各 503 笔、三行情共 1052 笔，均无拒单或非正权益。Darvas 在周期与冲击零成交，趋势仅两笔；Ichimoku 两档各两笔。界面逐条列出低水位与稀疏风险。

* STARC 入出场分别越过简单真幅上下轨，和 Keltner 的中线退出不同。Larry Williams 用当日开盘加前一日半幅与收盘比较，离场基于近五日最高价和真幅，原版就是收盘条件，不是盘中保护单。Darvas 在突破重置后还查前一箱体。
* 平均蜡烛要求严格阴转阳，与 Xiao 的连续三根和 OrchDaily 的影线与均线过滤不同。一目使用当日未平移云层和当日上穿事件，区别于 Monagan、LabTargets 的滞后云层以及 XiaoDaily 的持续状态。
* DMI 强度下降单独触发退出，MACD 配 ADX 只在入场交叉时要求强度，退出依反向交叉。振荡共振以 RSI 恢复和随机状态入场，退出检查两个事件。RSI 布林以中线或 RSI 恢复任一条件离场，与 FT_BbandRsi 仅凭 RSI 离场不同。

其余运行过的 13 项均未计入。

* KeltnerBreakout 近似 Saraid 的上轨入、中线出。AroonCross、ParabolicSAR、RSI、MACD、WilliamsR、CCI、ROC 都是常见单交叉或阈值切换，未证明有足够独立性。Stochastic 虽额外检查 D，也与 Huo 的极值区交叉过近。
* BollingerSqueeze 三行情没有委托。FiftyTwoWeekHigh 年度配置三行情只有一笔入场，留待补证。
* Supertrend 与 SupertrendCooldown 在三行情均无信号。[冷却计数](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs#L1156-L1240)初始化和重置均为最大值，退出时没有更新。独立极端反转控制样本中，冷却设为 5 根，零基下标 22、23、24 仍连续买卖买，现金与基础版相同。样本只验证控制流，不用于策略质量或成交数。

另 13 项只作源码审查。

* DonchianBreakout、MACrossover、Tsmom 与已有通道、均线、动量逻辑高度相近。Null 是空模板。
* SupertrendVolume、SupertrendConfirmed、SupertrendAsymmetric 分别需量能、连续确认、双倍数构造。未找到可直接复用的 standard() 方案，不凭自选参数制造成交。
* FiftyTwoWeekHighMomentum 需自定动量门槛。FiftyTwoWeekHighTrailing 按历史接近度倒推进入点，不能当作实际成交以来的追踪止损。
* ParabolicSarFiltered 与 ParabolicSarDelayed 需另定均线长度和延迟，尚未核实独立性。OpeningRangeBreakout 需要真实日历分段或滚动窗口选择。Ensemble 依赖子策略与投票组合，未作为独立规则。

## 最终验收记录

拒收清单加入 SupertrendCooldownStrategy 和 KeltnerBreakoutStrategy 后，从基线在另一临时目录重建目录和分片，两个文件均逐字节一致。冻结摘要为 `101f3fae5a7f319df193c79162e76e3b4be86857d8eff65cf974d713b3f4e71e`。隔离验证 4.90 秒，发布与前缀 36.19 秒，Rust 编译、参考回放和演示独立账本 20.35 秒。四槽双路 HTTP、Chromium 双资金档和 V2 用时 69.03 秒，小资金 HTTP 和 V2 另用 118.08 秒。V2 每档 54 个场景。9 条风险文本在管理详情和 Studio 实测可见。核心测试 81 项、CLI 和专项回归 81 项通过。CI 使用冻结委托复核，Rust 源码对照须在上述云端离线环境执行。

## 复现

仅需已配置 Studio 测试依赖与 Bubblewrap 的 Linux 云环境及可信 Rust 工具链。本轮使用 Debian 13 签名索引下经 SHA-256 校验的 rustc、libstd-rust-1.85、libstd-rust-dev 1.85.1+dfsg1-1+deb13u1，提取至临时目录。R 指包含 bin/rustc 和 lib/rustlib 的前缀，A 是上述固定提交所在的 Git 库，D 是新临时目录。全套查询、编译与参考执行只在离线验收中使用，网站不需要 Rust。

```bash
set -euo pipefail
git archive 94d197a805692c88edc6da93020d6be9bdb0dfc8 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/import_daily49.py "$A" "$D/candidates" --inventory "$D/inventory"
time python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
time python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
for f in opensource-strategies.json opensource-strategies-058.json; do cmp "$root/$f" "tools/web/static/$f"; done
python tools/verify_daily49.py "$A" "$R" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-058.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk49
```
