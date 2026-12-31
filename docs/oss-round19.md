# 第十九批日线策略复核

从 `4488704` 的[上一轮固定清单](oss-round18-screen.md)与云端本地 Git 对象中选取，不重复克隆。新增 [028 分片](../tools/web/static/opensource-strategies-028.json) 13 个规则。累计 539 个来源条目，425 个演示有成交，62 个无成交，52 个排除。可运行 487 个，按旧三组合并口径为 484 组，其中 422 组演示有成交。原生另计。源码结构与三行情交易方向签名都需去重，样本间可区分不能证明所有市场上的独立性。

## 候选与执行边界

优先检查同一仓库是否有多个不同的策略类，再比对注册、参数、实际委托类型与数量。Sugarplum1827 的七条策略同时下独立止损及限价卖单，不能按单一市价委托回放。linynx 的 muce 默认滑点 5 个基点。judokin 示例使用 15 分钟，PcityB 依赖外部模式库，Devang-Mulye 的 SwingStrategy 没有清除挂单标记。这些暂不移植。未改动生产撮合、认证、远端或行情快照。

六个来源的固定范围含 20 个类。排除 5 个基准、示例或重复逻辑、1 个依赖外部信号数组的包装类、1 个在演示及三个原版探针均不成交的 MeanReversionStrategy。13 个进入发布，其中 11 个在工作台 1005 日演示中成交。HighWinRateStrategy 和 VolumeShockerStrategy 演示无成交，三组探针均有成交，保留无成交标签。演示总计 1365 笔，零拒单，其中 991 笔来自每天增减一股的 FiboRange。交易笔数不衡量策略质量。

- [krunlp/AlgoT](https://github.com/krunlp/AlgoT/tree/47996da9ca8bccfc530bfa0ebaaf42227a91e238)，krunlp (Krunl)，[MIT](https://github.com/krunlp/AlgoT/blob/47996da9ca8bccfc530bfa0ebaaf42227a91e238/LICENSE)，8 条。
- [QU3B1M/python-backtesting](https://github.com/QU3B1M/python-backtesting/tree/6eec21c8b73d1b5b3f0dc5a002a2fab1a3d3352f)，Kevin Ledesma，[MIT](https://github.com/QU3B1M/python-backtesting/blob/6eec21c8b73d1b5b3f0dc5a002a2fab1a3d3352f/LICENSE)，1 条。
- [ohmura39/BackTrader](https://github.com/ohmura39/BackTrader/tree/5225a577946485a96b02a570c08c770496dd73e0)，ohmura39，[MIT](https://github.com/ohmura39/BackTrader/blob/5225a577946485a96b02a570c08c770496dd73e0/LICENSE)，1 条。
- [ran803/MACD_EMA-analysis-easy-](https://github.com/ran803/MACD_EMA-analysis-easy-/tree/d01999a88b63ecd9e89f68d2fd738086f8b7b3a0)，ran803，[MIT](https://github.com/ran803/MACD_EMA-analysis-easy-/blob/d01999a88b63ecd9e89f68d2fd738086f8b7b3a0/LICENSE)，1 条。
- [KevyQuant/RsiMacdLongTerm](https://github.com/KevyQuant/RsiMacdLongTerm/tree/5a0c537424069116cfc6d1d2f1a37b35296dc53f259837ce5a2c43ba03c2cbf9)，KevyQuant，[MIT](https://github.com/KevyQuant/RsiMacdLongTerm/blob/5a0c537424069116cfc6d1d2f1a37b35296dc53f259837ce5a2c43ba03c2cbf9/LICENSE)，1 条。
- [xiaxiaxiamagic/msb](https://github.com/xiaxiaxiamagic/msb/tree/083bdebfeafddee194161819cc7e32296663fbca)，xiaxiaxiamagic，[MIT](https://github.com/xiaxiaxiamagic/msb/blob/083bdebfeafddee194161819cc7e32296663fbca/LICENSE)，1 条。

每条附许可证、固定链接、原始文件和必要引用文件 SHA-256。统一使用现金 100000、单边费率 0.05%、已到达日线收盘判断、下一开盘市价。原版类也以同样现金与费用回放。未复刻上游收益、融资成本、税费或实盘环境。

- AlgoT 使用 backend/engine.py 注册表中的独立 Backtrader 类。项目根 MIT 通知署名 Jesse.Trade，完整保留，项目提交作者为 Krunl。其 run_backtest 对六个入选键优先走共享向量化内核，本次仅对照各独立类，另两条为 SqueezeMomentum 和 SmartMoneyConcepts。按现金 90% 向下取整，退出按收盘和实际成交价判断。双指数交叉同时有比例风控，超级趋势仅做多且有止盈止损，区别于既有双向逐股交易。动量保留原 SMA 近似。使用原默认零滑点分支。部分原始 RSI 计算遇极端单边行情可能除零。
- QU3B1M 保留原三蜡烛判断、计数器和默认一股。以信号日开盘为上下限基准，收盘检查高低后发次开市价单，传入价格不构成盘中保护单。原判断依赖 Python 断言，需保持默认解释器模式。
- ohmura39 对日线 CSV 使用原分支优先级，收盘高于区间 23.6% 即买一股，否则低于 61.8% 卖一股。始终允许叠加与净空头，无持仓上限。
- ran803 保留 EMA 趋势过滤及出场，显式每笔 100 股。MSB 按现金 10% 买小数股，无加倍，保留原未使用参数，移除停止时的 CSV 日志。
- KevyQuant 的注释称小时线，实际下载参数为 interval="1d"。保留前两根 MACD 柱的符号判定、RSI 锁存、每次 50 单位、均价加 0.24% 的清仓门槛。将原 ETH 单位映射为股数，门槛与实际工作台收费分别计算。去除 JSON 日志。原库采用 SHA-256 Git 对象格式，已核实固定 raw 文件内容，工作台只额外放行其精确文件链接。

## 核验与复现

| 入口 | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|
| AlgoT_HighWinRateStrategy | 0 | 10 | 4 | 16 |
| AlgoT_MACrossStrategy | 14 | 8 | 37 | 19 |
| AlgoT_SupertrendStrategy | 38 | 10 | 40 | 21 |
| AlgoT_VolatilityBreakoutStrategy | 60 | 37 | 45 | 32 |
| AlgoT_MACDConfluenceStrategy | 40 | 22 | 22 | 20 |
| AlgoT_VolumeShockerStrategy | 0 | 6 | 14 | 2 |
| AlgoT_SqueezeMomentumStrategy | 78 | 49 | 63 | 39 |
| AlgoT_SmartMoneyConceptsStrategy | 40 | 27 | 34 | 39 |
| ThirdCandle_TheThirdCandle | 13 | 19 | 26 | 22 |
| FiboRange_FibonacciStrategy | 991 | 754 | 754 | 754 |
| RanMACD_MacdEmaStrategy | 52 | 19 | 4 | 12 |
| KevyQuant_KrakenWilderRsiMacdStrategy | 29 | 17 | 31 | 13 |
| MSB_MartingaleStrategy | 10 | 6 | 1 | 1 |

表内为成交笔数，括号为拒单。原始策略在 Bubblewrap 与 seccomp 隔离下执行，禁用预加载，去掉外部入口和日志。按[原始有符号委托](../tools/web/tests/selection_orders.txt)重建独立现金账本，核对实际开盘价、股数、费用、拒单、空头天数与逐日权益。三类完整行情各 768 日，另对每个策略每类行情回放 257 与 513 日截断，共 78 次成交与权益前缀核对。

A、Q、O、R、K、X 依次为上列六个固定 Git 仓库路径，D 为私有临时目录。候选分流清单 SHA-256 为 `e2b979356e96daeec2150319974684155e57e4f4597386b870df9a880e20c928`。在本提交使用基线静态副本和本批来源声明重新发布。

```sh
python tools/import_bt_selection.py "$A" "$Q" "$O" "$R" "$K" "$X" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 4488704 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_bt_selection.py "$A" "$Q" "$O" "$R" "$K" "$X" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-028.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

固定候选生成 0.39 秒，最终 Studio 验证 8.69 秒，发布全新隔离回放 74.71 秒，原版独立账本复核 11.35 秒，39 份完整行情合计 3049 笔、零拒单。冻结清单摘要 `a2621ea0c1af12efb14a2a3973f319147dc090be0b53a3e97322a83cf36ef6c7`。双路共享四个工作槽，HTTP 13 次、Chromium 实跑两档各 13 次、临时 HTTPS 与独立认证拉取执行器 V2 共 78 个场景，最慢一路分别为 19.42、74.92、118.19 秒。工作池总计 118.20 秒，含启动和清单校验 121.30 秒。三个阶段均覆盖 13 个不同 ID，标准档各 1365 笔，核对版本与场景数。
