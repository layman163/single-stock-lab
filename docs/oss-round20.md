# 第二十批单股日线策略

基线 `0490cca`。[分片 029](../tools/web/static/opensource-strategies-029.json) 增加 9 条，8 条在 1005 日演示有成交，MrTrader 只在周期行情成交。目录共 548 条，433 条演示有成交、63 条无成交、52 条排除。496 条可运行，沿用旧三组合并口径保守计 493 组，其中 430 组演示有成交。原生另计。结构与三行情成交方向都做去重，有限样本无法证明全市场的独立性。

## 筛选

复用第十八批本地 Git 对象，追加[325 个固定版本和 115 处初筛命中的文件位置](oss-round20-screen.md)。GitHub 检索 README 含 backtrader，使用 MIT 许可筛选。第一组 256 库为 Python 项目后续页，检索及静态扫描 63.12 秒。第二组 69 库按仓库大小 8501–40000 KiB，耗时 30.52 秒。仅做静态分析，每库最多读取 150 个匹配的 Python 文件，单文件不超过 180000 字节。第一组按导入匹配，第二组按策略、回测或框架路径与文件内容匹配。受路径、语法及大小限制，这不是完整普查。

与缓存合并，剔除已收录作者，8.03 秒复筛 371 个有匹配类的仓库、2439 处定义。依次分流，未发现直接委托 917、分时或多标的标记 175、未在根 LICENSE 匹配 MIT 授权语句 621、需复核撮合或费用 361、测试等路径 38、自定义继承 57、复杂订单 71、依赖需审查 14、基础策略名 70。其余 115 处来自 76 库。分组只决定复核顺序，不代表这些类已通过或全部不可用。另查继承和基础策略组，尤其是具有明确独立仓位算法的策略。

- magic-alt/stock 和 wzp0514/quantp-public 的默认回测滑点为 0.1%，未改成零。Ergouduan 同样有滑点和独立仓位约束。forchain 使用额外交易路由及风险引擎。均暂缓。
- 两轮重点复核范围共 25 处定义，12 条进入原版探针验证。Compass 的 MeanReversion 在三类样本的日期与方向均与 Huo_ZscoreReversion 一致。Sapient 的 BullishHammerStrategy 和 AdvancedDualEntryStrategy 均未成交。这 3 条不计。其余 13 处为基类、近似规则、保护单、期权或多周期路径。第一轮 10 条工作台验证与原版预检分别 7.00 和 5.75 秒。补查后最终 9 条重新生成 0.33 秒、首验 6.02 秒、原版预检 6.60 秒。未做重复并行基准实验。

## 来源和差异

- [anson940315/naive-trading-strategy-backtester](https://github.com/anson940315/naive-trading-strategy-backtester/tree/fd1e0ccc701fde0740e221d39d41574d5bc8cec9)，Anson，[MIT](https://github.com/anson940315/naive-trading-strategy-backtester/blob/fd1e0ccc701fde0740e221d39d41574d5bc8cec9/LICENSE)，3 条。
- [samrendra-singh/Cross-PlatformBacktestingApplication](https://github.com/samrendra-singh/Cross-PlatformBacktestingApplication/tree/ea7ddf5c580b11960a1cd1b902529d7d660a7dcb)，solo-source，[MIT](https://github.com/samrendra-singh/Cross-PlatformBacktestingApplication/blob/ea7ddf5c580b11960a1cd1b902529d7d660a7dcb/LICENSE)，1 条。
- [Debashis7307/adaptive-regime-trader](https://github.com/Debashis7307/adaptive-regime-trader/tree/6deb3a79067f0a804a9350830ea9a971466b7bed)，Debashis7307，[MIT](https://github.com/Debashis7307/adaptive-regime-trader/blob/6deb3a79067f0a804a9350830ea9a971466b7bed/LICENSE)，1 条。
- [texmaxcode/OptionsLab](https://github.com/texmaxcode/OptionsLab/tree/9177c7740231e4f222f0fab8b5bb4449c473ebed)，Max Gorbatenko，[MIT](https://github.com/texmaxcode/OptionsLab/blob/9177c7740231e4f222f0fab8b5bb4449c473ebed/LICENSE)，1 条。
- [cpucorecore/backtrader](https://github.com/cpucorecore/backtrader/tree/0639c94fb31d35d7bef7d9467b019d047f4c84d5)，cpucorecore，[MIT](https://github.com/cpucorecore/backtrader/blob/0639c94fb31d35d7bef7d9467b019d047f4c84d5/LICENSE)，1 条。
- [iamnamja/MrTrader](https://github.com/iamnamja/MrTrader/tree/e20f2d07a7b3fe547646b994d8167148a77ab2a9)，iamnamja，[MIT](https://github.com/iamnamja/MrTrader/blob/e20f2d07a7b3fe547646b994d8167148a77ab2a9/LICENSE)，1 条。
- [Just0sAnd1s/Algo-Trader-mvp](https://github.com/Just0sAnd1s/Algo-Trader-mvp/tree/02d4ddf939376169df60edd4836aa8b3a0b6a95a)，Just0sAnd1s，[MIT](https://github.com/Just0sAnd1s/Algo-Trader-mvp/blob/02d4ddf939376169df60edd4836aa8b3a0b6a95a/LICENSE)，1 条。

条目附许可、作者、原始代码与配置文件 SHA-256、固定版本链接。只用单股已到达的日线，收盘判断、次开市价。原版类与工作台在相同 100000 初始资金、0.05% 单边费率下进行委托核对。原项目示例费用有差异，如 Anson、SoloSource、Regime 与 MrTrader 为 0.1%，部分独立示例未设置手续费。本次不复刻原账户收益或优化过程。

- Anson 三条保留原 FixedCashSizer 和配置。买入按可用现金与 10000 的较小值向下折整股，卖出数量为持仓 10% 向下取整，不足十股时可留下尾仓。允许已有仓位继续买入，均线与 MACD 为严格两侧穿越，布林叠加 RSI 按原计数器选择减仓。保留原基类，去掉独立查询函数。原版用引擎注册仓位类，移植按策略实例绑定同一个类。按每根历史现金及股数独立测试，未留额外现金规避拒单。
- SoloSource 的持有计数从信号根开始。OptionsLab 仅使用标的股票入口，进出都要通过 RSI 过滤，原固定 100 股。Sma3 多头排列时买，快线跌破慢线退出，区别于 Huo 的快线跌破中线和 Gekko 的相邻方向错位退出。
- Regime 只在成交后清除委托标志，拒单后可能停止下单。MrTrader 以信号收盘设定 ATR 价格界限，至少持有三根后按收盘检查。两者都不是盘中保护单。JustMACD 同时要求简单平均 RSI 极值与交叉事件，区别于 MSB 的柱值正负条件。部分普通 RSI 在单边或恒价序列存在除零风险。

## 三类行情与逐笔对照

表内为成交数，括号内为拒单数。演示共 243 笔、零拒单。三组各 768 日，合计 498 笔、5 次拒单。

| 入口 | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|
| Anson_BollingerRsiStrategy | 61 | 41 (2) | 34 (2) | 27 |
| Anson_SmaCrossStrategy | 10 | 7 | 25 | 17 |
| Anson_MacdCrossStrategy | 94 | 41 | 37 | 42 (1) |
| SoloSource_TimedExitSma | 16 | 10 | 39 | 29 |
| Regime_RegimeStrategy | 26 | 11 | 17 | 7 |
| OptionsLab_SmaRsiStrategy | 8 | 3 | 10 | 13 |
| Sma3_Sma3 | 18 | 11 | 37 | 25 |
| MrTrader_MrTraderStrategy | 0 | 0 | 6 | 0 |
| JustMACD_MAStrategy | 10 | 7 | 1 | 1 |

全新隔离发布 48.59 秒，逐条核对 257 和 513 日的成交、权益前缀，共 54 次。独立原版回放 8.63 秒，使用 Bubblewrap 和 seccomp，禁用预加载，屏蔽输出日志与外部入口。按[原始有符号委托](../tools/web/tests/batch20_orders.txt)重建现金账本，对照全部 27 份股数、实际开盘价格、费用、拒单和每日权益。

## 复现

A、S、R、T、C、M、J 依次为上述七份 Git 仓库路径，D 为私有临时目录。最终候选分流 SHA-256 为 `6429b1db1d77fba5887b9ade4a22f93124dd4f82795cf52db1d1c55a69ced7c1`。

```sh
python tools/import_bt_batch20.py "$A" "$S" "$R" "$T" "$C" "$M" "$J" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 0490cca tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_bt_batch20.py "$A" "$S" "$R" "$T" "$C" "$M" "$J" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-029.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

清单摘要 `2491fba692a8ff3be0de7e8cc1ac8f56cf07e558c22cb8448be3f63679ebc9e7`。每阶段双路，共用四槽。HTTP 9 次、Chromium 10000 与 100000 两档共 18 次、V2 通过临时 HTTPS 服务与独立认证拉取工作进程验证 54 个场景，最慢一路分别用时 15.70、55.88 与 94.30 秒。工作池 94.32 秒，含启动与清单校验 97.47 秒。三个入口各覆盖 9 个 ID，无重复和遗漏，标准档均为 243 笔。未调整生产执行器、费用、认证或私有远端默认。
