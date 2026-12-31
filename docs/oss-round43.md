# 第四十三批 · MingCe 原账户委托股数

基于 [925f5b0](https://github.com/layman163/single-stock-lab/commit/925f5b038ac4620f1ce3728d749d898463c3b109)。[分片 052](../tools/web/static/opensource-strategies-052.json) 新增 12 条，累计 777 条开源可回测，678 条在 10 万演示成交，99 条演示无成交。另有 52 条此前未兼容。按原三组重复合并口径，累计 774 组独立，距 1000 组差 226 组。

**资金限制**　1 万演示全部无成交。原账户每次只分配 30% 现金、每手 100 股。首次买入含滑点价格超过 30 元时，1 万初资算出的买入手数为零。10 万演示中 9 条共成交 454 笔，双向量门通道、方向线交叉日强度过滤、价量增长加速与衰减仅合成探针成交。两档演示及三行情无平台拒单。不能把原账户未发单当作拒单或成功交易。三组探针共 1124 笔，标准分两侧回归状态在周期行情最低约 56078 元。样本中未出现非正权益。

## 筛选与归属

两轮以历史 Git 目录去重后的新样本为 52 和 55 棵树，静态筛选分别命中 148 和 235 个函数、121 和 183 个事件方法。索引交叠，含同源副本、辅助代码和指标。优先检查了 [je-suis-tm](https://github.com/je-suis-tm/quant-trading/tree/611b73f2c3f577ac5b28aaa19ac8c43d3236c7a5) 的形态样本和 [QuantJourney](https://github.com/QuantJourneyOrg/quantjourney-bt/tree/7f130a9854e924caa6f179a5bedda97d03f85b27) 的权重及订单。前者 Shooting Star 有负向移位，Dual Thrust 依赖分钟线。后者的波动目标示例依赖多资产风控，多类委托不兼容。没有按单列近似或用同名副本补数量。

最终选用 [ClayDong / MingCe · MIT](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/LICENSE)，固定 72663b33c477655b760a6c71446e9dc5856c9fcc。检索时为 0 星，采用依据是可独立执行的原始单股账户和明确授权，不代表社区背书。每条保留原类链接、起止行、MIT 全文、版权和修改说明。[原策略文件](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py) SHA-256 为 `b653077cabab8fdb9a9dbd0e9422f19223625b85c16e689637d37cb12fbe095f`，[原回测器](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/backtest.py#L22-L182) 为 `fe6928918385ae47fb5c93e9d47166a898e1b5db2938bd03e533ac423283dd65`。

[构建器](../tools/import_daily43.py) 清点原文件的 29 个策略类，生成含每个类行号、文件摘要、结论的 inventory。跳过 9 个常见或无法证明独立的规则、1 个扩展布林阈值、1 个非负量下条件不可达的 OBV、2 个依赖情绪数据、1 个缺财务数据、1 个假设涨停门槛的规则。其余 14 个进入原版隔离初验，Gap 三行情零成交，SentimentCycle 仅一笔，均剔除。未重复采用同源 optimized 文件。

## 独立性及执行

检索往批报告的排除、近似及暂缓记录，复核目录已收录的信号和状态，并用三行情成交日期及方向联合签名去重。没有以整手、成本、参数差异作为独立性依据。

* 本批量权中枢采用顺向上穿入场、下穿或负偏离退出。与第 42 批剔除的 VWAPReversion 及 Xiao 的带外逆向、带内清仓不同。重复触及后破位需要前窗至少两次接近极值，无 WedgePattern 的滞后盘整。DualThrust 和 Turtle 均未计入。
* 双向量门的卖出也须放量，Huo_VolumeBreakout 卖出只检查破低。方向线采用互斥方向移动，只在交叉日检查强度，区别于 StocksX 的连续方向目标。三线排列买卖均需首次形成严格排列，Sma3 快线低于慢线即可卖。三根实体同时要求实体幅度与收盘阶梯，没有五日最高收盘条件。
* 标准分规则内部记录正、负、零三个状态，负状态回归可转为开多信号。分位规则有持有期、获利与到期退出。KDJ 要求极端 J 和 K/D 同时交叉。两组指数差均在日线计算。SectorRotation 按原版单股 OHLCV 缺省值取固定 PE、PB，实际做扩展动量评分择时，不使用真实估值或板块排名。ProsperityInvestment 只用价量增长，不读财报。

[验证器](../tools/verify_daily43.py) 在原有 Bubblewrap、seccomp 及资源限制内载入固定源，未使用外部行情。仅为未调用的日志接口提供空占位。实际执行原策略及 BacktestEngine.run，以各次指定初资比较每根原始信号、买卖方向、整手股数、成交价、佣金、税费、每日现金、持仓市值及权益。原账户空仓买入，持仓中忽略重复买入，卖出全平。按收盘价不利滑点 0.1%、佣金 0.03%、卖出税 0.05% 更新原账户，继续用其现金决定后续委托。

平台独立按原委托股数次开成交、单边 0.05%，不再扣原账户费用，未模拟原收盘收益。若平台拒单，不追补，卖单限实际持仓，可能持续偏离。三组 768 根行情各追加 257 和 513 根截断，双预算演示也逐档独立运行原版及平台账本。[冻结委托](../tools/web/tests/batch43_orders.txt) 记录每日有符号股数。平台成交价格、股数、费用、拒单和每日权益另用独立账本对照。

## 成交 / 拒单

| 原版类 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [MingCe_MMeanReversion](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L340-L381) | 0/0 | 33/0 | 26/0 | 38/0 | 44/0 |
| [MingCe_MMAAlignment](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L384-L415) | 0/0 | 12/0 | 9/0 | 25/0 | 17/0 |
| [MingCe_MVolumeBreakout](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L418-L441) | 0/0 | 0/0 | 6/0 | 14/0 | 2/0 |
| [MingCe_MTrendFollowing](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L478-L519) | 0/0 | 0/0 | 15/0 | 39/0 | 39/0 |
| [MingCe_MThreeSoldiers](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L561-L584) | 0/0 | 150/0 | 11/0 | 41/0 | 24/0 |
| [MingCe_MSupportResistance](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L587-L619) | 0/0 | 12/0 | 9/0 | 37/0 | 23/0 |
| [MingCe_MSectorRotation](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L770-L838) | 0/0 | 64/0 | 23/0 | 43/0 | 57/0 |
| [MingCe_MProsperityInvestment](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L841-L907) | 0/0 | 0/0 | 66/0 | 68/0 | 70/0 |
| [MingCe_MBandOperation](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L910-L986) | 0/0 | 39/0 | 22/0 | 40/0 | 38/0 |
| [MingCe_MMACDMultiTimeframe](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L1276-L1336) | 0/0 | 80/0 | 38/0 | 39/0 | 39/0 |
| [MingCe_MVolumeWeightedAveragePrice](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L1339-L1383) | 0/0 | 54/0 | 23/0 | 39/0 | 65/0 |
| [MingCe_MKDJ](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L209-L252) | 0/0 | 10/0 | 8/0 | 24/0 | 3/0 |

## 验证证据

* 候选验证 6.2 秒，重新发布 52.3 秒，含 36 组完整及 72 组截断。再次运行原版并比对独立账本 12.9 秒。
* 冻结清单 SHA-256 为 `edf747634a7704c4c0e1e0987d07ec313de1230aab3f817bc101b6ceab6146db`，冻结委托文件 SHA-256 为 `3b8bba113364d3eb40d70ead22fc0f1e0f5ffa1d4c54a082e9455cb423c75b43`。四槽并行 88.8 秒，两路 HTTP 用时 12.7、15.6 秒，两路 Chromium 用时 53.2、55.1 秒，两路 V2 用时 86.3、88.7 秒。每个入口均覆盖 12 条，浏览器覆盖两档资金，V2 共 72 个场景，各入口的 10 万演示合计均为 454 笔。
* 双预算原版与独立账本对照耗时 33.0 秒，12 条风险说明在管理详情及 Studio 逐一验证可见。81 项核心测试、命令行实验与 60 项专项回归通过。

## 复现

A 指上述固定版本的 ClayDong/MingCe Git 目录，D 指临时目录。

```sh
python tools/import_daily43.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 925f5b0 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily43.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-052.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk43
```
