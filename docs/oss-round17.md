# 第十七批单股 Backtrader 策略

从 `b6f9f71` 新增[分片 026](../tools/web/static/opensource-strategies-026.json)，7 个新规则，演示 1005 日、初始资金 100000，全部成交，合计 159 笔、零拒单。目录 508 个来源，排除 52 个，可运行 456 个。按旧三组合并口径保守计 453 组，其中 393 组演示有成交，60 组无成交。原生另计。方向迹线覆盖三个样本，不能证明所有可能行情上的独立性。

## 固定来源与执行差异

- [KingOfNight / solo-quant](https://github.com/KingOfNight/solo-quant/tree/251cf665c49c1b21f2efa70363518411636e6710/em-backtrader/backtests) 的 [MIT 许可](https://github.com/KingOfNight/solo-quant/blob/251cf665c49c1b21f2efa70363518411636e6710/LICENSE)。由 [framework.py](https://github.com/KingOfNight/solo-quant/blob/251cf665c49c1b21f2efa70363518411636e6710/em-backtrader/framework.py#L231) 注册参数和 95% 现金仓位。三条默认保留小数股，持仓时按全部股数卖出。两条自带显式股数，优先使用原委托数量。原油主题规则只使用当前标的行情，原版普通 RSI 在连续无跌幅时有除零风险。剔除需现金分红入账的股息策略、开盘区间日内策略和简单均线。
- [IvanVenkov712 / Hypothiq](https://github.com/IvanVenkov712/Hypothiq/tree/fe424b4ca9b1389631f0288f966654c2a743b632/backend/src/precoded_strategies/single_asset) 的 [MIT 许可](https://github.com/IvanVenkov712/Hypothiq/blob/fe424b4ca9b1389631f0288f966654c2a743b632/LICENSE)。匹配[服务入口](https://github.com/IvanVenkov712/Hypothiq/blob/fe424b4ca9b1389631f0288f966654c2a743b632/backend/src/services/backtest_service.py)及[默认配置](https://github.com/IvanVenkov712/Hypothiq/blob/fe424b4ca9b1389631f0288f966654c2a743b632/backend/src/dto/backtest_request.py)。固定一股，无额外滑点。独立命令行示例的百分比股数及滑点不在本次移植范围。排除基准、双均线、RSI、通道及简单布林突破。均线折价按固定一股进出，与已收录的偏离分档反复调仓不同。
- 都在当日收盘判断、下一开盘市价执行。费用由工作台统一设置，验收为单边 0.05%，上游两个入口的默认佣金分别为 0.1% 和 0%。验证原版程序时也用相同工作台费用和初始现金。没有复刻上游收益、实盘或证券整手限制。参数、函数、代码和原始通知随条目提供，另存许可、原文件、仓位及辅助文件 SHA-256。新条目使用自身仓位设置，工作台通用 stake 不替代原始股数。

| 入口 | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|
| solo-quant · 双指数交叉与强弱否决 | 16 | 7 | 34 | 17 |
| solo-quant · 空仓跟高与后进先出补仓 | 53 | 35 | 80 | 44 |
| solo-quant · 低强弱下轨反转与双出口 | 11 | 8 | 26 | 20 |
| solo-quant · 二十日收益双向阈值持仓 | 40 | 11 | 39 | 31 |
| solo-quant · 上轨突破与真实波幅定量 | 16 | 15 | 35 | 29 |
| Hypothiq · 带宽分位收缩后的扩张突破 | 6 | 7 | 8 | 4 |
| Hypothiq · 均线折价买入与回归清仓 | 17 | 12 | 40 | 28 |

## 复核

两个固定目录共 15 个策略类。首次 Studio 验证 6.73 秒，全新发布回放 72.31 秒，含三组 768 日全程与 42 次 257、513 日截断。另在 Studio 同等隔离下加载原始策略类及必要函数，solo-quant 还执行原 Param 与装饰器。仅去掉运行入口、文件访问及日志。通过 Backtrader 分析器逐日读取待执行委托，独立现金账本重建下一开盘成交、股数、价格、费用、拒单和每日权益，核对全部 21 份回放，耗时 8.22 秒。[原委托](../tools/web/tests/daily_bt_orders.txt) 每行依次为 ID、行情和 768 个有符号股数，空字段表示零。

在此提交的工作树，K、I 分别为两份固定 Git 仓库路径，D 为空的私有临时目录。用基线副本验证发布，补入两项来源声明。分流清单由导入器生成，SHA-256 为 `86c9045eccefaaed601866e562955b49b5244e42d5084afef89be13bfa78710d`。

```sh
python tools/import_daily_bt.py "$K" "$I" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive b6f9f71 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily_bt.py "$K" "$I" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-026.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

双路清单验收共用四个工作槽，未重复基准测试。HTTP 7 次，最慢一路 17.19 秒。Chromium 实跑 10000 和 100000 两档共 14 次，最慢一路 60.79 秒。V2 使用临时 HTTPS 服务和独立认证工作进程，共 42 个场景，最慢一路 86.35 秒。工作池总耗时 86.35 秒，计入清单校验和进程启动为 90.83 秒。三个入口均覆盖 7 个 ID，标准档各 159 笔。

## 后续筛查

另外发现 [QuantFlow 的 Apache-2.0 策略库](https://github.com/mz2586/quantflow/tree/127831439c8b57ae4b1001dadec327ec1f12f0ea/src/quantflow/strategy/library) 有 46 个 Python 文件，含初始化与保护单辅助文件。[默认撮合](https://github.com/mz2586/quantflow/blob/127831439c8b57ae4b1001dadec327ec1f12f0ea/src/quantflow/exchange/simulator.py#L69) 包含基础滑点、成交量冲击和参与率上限，且需要匹配交易品种的数量精度与保护单。全部留在研究队列，不计入本批。Pine 存档镜像与已有来源存在大量重复，未再导入。
