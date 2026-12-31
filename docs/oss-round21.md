# 第二十一批日线仓位策略

从 `4457484` 新增[分片 030](../tools/web/static/opensource-strategies-030.json) 三条。551 条来源记录中 435 条演示成交、64 条演示无成交、52 条排除。499 条可运行，沿用三对合并计 496 组。原生另计。结构与有限行情成交方向核对无法证明所有市场上的独立性。

## 筛选

[598 份固定树与三组受阻候选](oss-round21-screen.md)。GitHub 搜索 Python、MIT，跳过 fork、部分旧来源和大小不在 6–10000 KiB 的库。第一轮 README 含 backtesting.py、vectorbt、pandas trading strategies 或 TA-Lib strategies，453 库用时 162.09 秒。第二轮按名称 trading strategies 和 README 中 50 strategies、100 strategies、strategy library 等组合补 145 库，50.05 秒。耗时包含发现、浅克隆和文件初筛，后续 AST 分类与人工复核未计时。

读取不超过 300000 字节的 Python 文件，搜索 self.buy、from_signals、from_orders 或 buy 和 sell 同现。2937 个命中文件按原文 SHA-256 合为 2770 个。200 库未命中，139 库未命中后续 AST 调用或配对函数，259 库可进一步查阅。1044 处函数、427 处买入、167 处向量信号、19 处向量订单均包含重复或测试。选入 1 库，其他 258 库包含下述已查阻塞和未审条目，不能视作全部已排除。动态注册、解析失败、别名、纯权重函数可能漏检。

- ChonkiAI 的 99 处配对函数命中存在未定义基类，执行器用当日收盘加滑点，且含独立交易成本。sniperx-19 为已有 AmpyFin 同系。两份 hdwallet-generator 各有 46 份命中文件与 howtrader 哈希重合。
- quantwright 12 条调用无显式数量，backtesting.py 按撮合时可用保证金计算。anveshK-9632 指定 trade_on_close。mailtokamalnayan 多条按期货时刻下单。bforecast 的向量组合设置 0.001 滑点，vivaanjv-lab 开盘下单仍有滑点参数与组合执行分支。未将这些改成零滑点、固定一股或收盘估算仓位。

## 原版与验证

[samLeung24，MIT，固定源](https://github.com/samLeung24/alpaca-market-data-terminal/blob/decf24cc717288eade686f13155ba4bcb54b8976/src/strategies.py) 的三条 pandas 函数明确产生每日 0/1 多头目标。指标、回测定义、许可和策略源码 SHA-256 以及 MIT 通知见分片。原参考收益按滞后一日的目标乘收盘收益，未给出真实股数。平台沿用满仓目标适配，空仓时按现金除收盘价向下取整，下个开盘市价，费率 0.05%，目标为零清仓。未预扣费用或缩量，拒单后仍为一则重试。拒单可能持续，结果不代表原收益或实盘可成交性。

- trend 使用 MACD 12/26 高于 9 日信号且收盘高于 SMA200，任一反向退出。以代码中的 OR 为准。
- mean_reversion 使用简单滚动 RSI14 和样本标准差布林带 20，低于 30 且低于下轨进入，高于 70 且高于上轨退出。
- custom 结合长均线、EMA20 与 SMA50、MACD、50–70 的 RSI 和上轨突破。跌破 EMA20 或中轨、MACD 转弱、RSI 低于 45 任一即退出。

下表为成交笔数（拒单）。演示 1005 根，其余各 768 根。

|入口|演示|趋势|周期|冲击|
|---|---:|---:|---:|---:|
|trend|46 (44)|19 (22)|9 (44)|0 (61)|
|mean_reversion|9 (102)|8 (2)|12 (231)|8 (212)|
|custom|0 (0)|4 (2)|0 (0)|0 (2)|

初验 3.86 秒。全新隔离发布 20.30 秒，含 18 次成交和权益截断验证。隔离参考对照 3.12 秒，Bubblewrap、seccomp 内合并加载固定指标与策略模块，对 768、257、513 根逐日比较原版目标与递推输出，再按平台整股约定构造[有符号委托](../tools/web/tests/batch21_orders.txt)，独立重建 9 份现金、股数、成交价、费用、拒单和权益账本。

清单 `cdcf790ba0d3ef0e8ead30a559bceaf98b1f9659b01cafd9c89b8d8b98c3ea36`，双路共享四槽。HTTP 3 次、Chromium 两档 6 次、V2 临时 HTTPS 与认证拉取执行器 18 场景，最长一路分别 11.29、32.75、41.32 秒。工作池 41.33 秒，含校验启动 45.43 秒。各入口标准档 55 笔，签名和覆盖吻合。

## 受阻来源上限与可选设计

仅估计本次保留范围内可能独立的最大数量。尚未完整验证其许可链、重复、可交易性和账本，三个上限不能直接相加作增量预测。未改变撮合、认证、历史 ID 或默认值。

- [magic-alt](https://github.com/magic-alt/stock/blob/c58679562aba64613efe06d6015de0be0d234a44/src/backtest/engine.py) 49 类扣除模板或缺单 3、多标的或模型 9、期货或日内 8、普通交叉阈值 4，余至多 25。需支持默认 0.001 比例滑点及 Backtrader 开盘高低裁剪、cn_stock 佣金与卖出印花税、cn_lot100 和显式数量优先级。
- [QuantP](https://github.com/wzp0514/quantp-public/blob/14d936e12bfc232db6fa2d8864a2f374c55ae6bc/backtest/engine/bt_runner.py) 20 类扣除模板 3、多标的或模型 2、常见或重复 3，余至多 12。MaCross 和 VnpyDoubleMa 都按双均线交叉和现金除收盘价下单。先与上一组共用比例滑点模型，再核对资产配置、佣金下限、过户费、卖出税、逐类下单限制。
- [Sidechair](oss-round8.md) 67 个脚本仅 34 个通过研究回放，合并布林、金叉和 RSI2 近似各一对，暂缓常见规则 9 个，余至多 22。需要按标的冻结最小跳动，按方向加减原固定跳数，允许超日内范围，支持原保证金、数量取整、强平。价格保护单另需可验证盘中路径。

建议优先做前两组共用的独立研究执行配置。仅显式选择时绑定策略、成本模型版本、行情、标的元数据和参数哈希。缺配置拒绝运行，旧任务固定旧引擎，V2 不混排异口径。上线前逐单对照上游跳空、极窄振幅、双触发、资金不足和部分退出，保留完整前缀与旧结果回归。

## 复现

A 指上述固定版本 Git 目录，D 指临时目录。

```sh
python tools/import_pandas21.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 4457484 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_pandas21.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-030.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
