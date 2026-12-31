# 第二十二批 · MiniBT 双向信号

基线 `a3772a7`。[分片 031](../tools/web/static/opensource-strategies-031.json) 增加 5 条，演示全部成交，零拒单。总计 556 条记录，440 条演示有成交，64 条无成交，52 条排除。可运行 504 条，按旧三对合并为 501 组，原生另计。未变更既有条目、生产撮合、行情快照或授权设置。

## 选择与独立性

复用[第十四批](oss-round14.md) 7 个后端待核配方，5 个通过。rank_extreme 的实现实际是 RSI20 对 20/80，按普通阈值变体排除。psar_trend 是收盘穿越抛物线，已有 QT_PSAR 和 Benchmarking 同类逻辑，保守排除。完整三行情成交日期与方向相同、结构指纹重复或三个情景都无成交的规则不能发布。有限样本不保证全部市场都不同。

其他抽样没有计数。[LEAN](https://github.com/QuantConnect/Lean/tree/ea76fb1daa8687c7ea61be6a4dbef8e83d1b4827/Algorithm.CSharp) 的 MovingAverageCross、Bubble 仍用分钟订阅，DailyAlgorithm 混用股票与小时线。DisplacedMovingAverageRibbon、MACDTrend 依赖 SetHoldings 的购买力计算，FuzzyInference 还需独立执行模糊推理和核对仓位。[QuantForge](https://github.com/QuantForgeHQ/pinescript-portfolio/tree/2500e3c186b7de3975d5c9210c0175a12f93e30c) 两份 Pine 脚本均有双向保护单。quant-100 的月末、周末及节日前交易涉及下一交易日，无法由任意单股历史前缀推知停牌与未来交易日。magic-alt、QuantP、Sidechair 继续保留[成本模型阻塞](oss-round21.md)，未以默认费率替代。

### 原版对照

[owen9527 和 minibt 贡献者的 SYSTEMS 配方](https://github.com/MiniBtMaster/minibt/blob/fa765e1c89568f8dba9747487265f73bd2c75dce/minibt/tradingsymtem/tradingsystem.py) 与 [VectorAlpha 的 vector-ta v0.2.8](https://github.com/VectorAlpha-dev/VectorTA/tree/bc3d292bdd8cdd00b44443a0a31a95f4826ac409/src/indicators) 均为 [Apache-2.0](licenses/Apache-2.0.txt)。各条保留署名、适用 NOTICE、修改说明、源链接和配方、基类、许可等 SHA-256。参考后端 wheel SHA-256 锁定为 `921947f1755cb1cac754729ca093452b92a1a04fa29bddbd457d7043db44ee7e`。工作台只运行逐根 Python 适配代码。

原系统输出多空信号，没有股数。沿用该库的正负一股目标，零信号保持，反向成交两股。日线收盘计算、下一开盘市价成交，演示初始 100000，单边费率 0.05%。未模拟借券成本或上游账户收益。

|配方|执行口径|演示|趋势|周期|冲击|
|---|---|---:|---:|---:|---:|
|adx_trend|ADX14 超过 20 时按 DI 大小双向持有。DI 和 ADX 分别从 13、14 次变化起算，无均线过滤|40|23|42|44|
|trix_signal|对数收盘三次指数平滑再差分，穿越自身均线。原 cross_ma 用 length 10，忽略声明的 signal 9|146|42|39|45|
|supertrend_follow|按趋势线数值升降交易，横向保持。翻色时线值可能向相反方向跳变|41|12|40|22|
|kama_trend|第 11 根以当日收盘初始化，按十期效率比平滑。穿越才反手。已有 Ampy_KAMA 按持续强弱和账户下单|139|64|67|97|
|keltner_break|EMA20 上下两倍 Wilder ATR20，收盘越界持有突破方向。通道内不平仓，无盘中挂单|12|9|32|18|

## 复现

Q、M 是第十四批的固定 quant-100 与 MiniBT Git 目录，W 指上文 wheel，D 为独立临时目录。参考执行需 Linux CPython 3.12 和原隔离环境。

```sh
python tools/verify_system_sources.py "$Q" "$M" "$W" "$D/tapes"
cmp "$D/tapes" tools/web/tests/daily_tapes.txt
PYTHONPATH=tools python - "$M" "$D" <<'PY'
import json, sys
from pathlib import Path
from import_daily_systems import EXTENDED, collect
m, d = map(Path, sys.argv[1:])
rows = [r for r in collect(m, "MiniBtMaster")["entries"] if r["entry"][7:] in EXTENDED]
assert len(rows) == 5
(d/"candidates").write_text(json.dumps({"entries": rows}))
records = [dict(id=r["id"], entry=r["entry"], source=r["sourceSha256"], reason="reviewed") for r in rows]
records.extend(dict(id=None, entry="MiniBT_"+k, reason="near_existing") for k in ("rank_extreme","psar_trend"))
(d/"inventory").write_text(json.dumps({"records": records}))
PY
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive a3772a7 tools/web/static | tar -x -C "$D"
python tools/validate_bulk_strategy_catalog.py publish --root "$D/tools/web/static" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/web/tests/test_daily_systems.py --proof-dir "$D/proofs" --extended-only
python tools/release_batch.py freeze "$D/plan.json" "$D/tools/web/static/opensource-strategies-031.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```

## 实测

原版参考 3.54 秒，Bubblewrap 和 seccomp 内对比 768 根的每一根信号，另验 257、513 根上游前缀。旧信号记录逐项一致。演示初验 5.44 秒，全新发布 31.69 秒，15 个完整情景与 30 个截断回放成交和权益一致。按原始信号独立重建 15 份账本 1.96 秒，核对股数、开盘价、费用、拒单和逐日权益，三行情均零拒单。共 325 条有完整方向记录的策略通过跨条目方向核对，旧库中缺这类记录的条目未作此项全覆盖断言。

清单 `b16ebaef56873b0fdc3231f549a66b53322e284f0f52003aa79ccc9a5d6ec23d`。双路共享四槽，工作池 53.48 秒，含启动与校验 56.85 秒。工作台 HTTP 5 次，Chromium 两档共 10 次，临时 HTTPS 与独立认证拉取执行器 V2 共 30 行。最慢一路分别 10.73、37.73、53.48 秒。各入口覆盖 5 个不同 ID，标准档各 378 笔，无重复或遗漏。
