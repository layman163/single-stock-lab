# 第 28 批 · SysStrat 初始资金目标股数

基于 e9e1968，新增[分片 037](../tools/web/static/opensource-strategies-037.json)。**仅供标准化研究回放。原目标允许两倍敞口，平台可能拒绝买入或回补，实际仓位可能长期偏离目标。演示中 4 条、三种合成行情中 10 个场景权益曾跌破零。** 没有为增加成交改动仓位、引入借券成本或增加强平逻辑。

## 定向初筛

先按历史缓存的函数索引筛选，跳过已记录来源和明确审过的项目。对 327 棵有相关路径的树静态检查函数，147 棵命中 465 处。新检索侧重 position series、target weights、signal generators、strategy benchmark、strategy zoo 等 MIT Python 研究项目，检索合并后 255 库，排除描述中涉及多资产、分钟、模型、外部交易等方向后取得 142 棵固定树。141 棵进入函数检查，78 棵命中 319 处。获取用时 32.76 秒，新树函数检查 37.05 秒。

检查最多 4 个必需位置参数、行情输入、方向或仓位输出线索和滚动计算，排除显式负向 shift、回填、费用、交易、模型与账户等线索。仅用于排序，命中数含指标、统计量、测试及重复实现。例如旧缓存 Minhasokz2 的信号接口仍有独立止损、止盈和外部状态，未采用。集中复核新命中的 SysStrat，15 处命中还包括跨品种函数和变换。未选用普通均线交叉、固定信号、组合预测、买入持有、横截面排序或参数扫描。

## 来源与映射

[SoulDancer27/sysstrat 固定源码](https://github.com/SoulDancer27/sysstrat/tree/4ee60b96dde5f6c100d57903980f69c5dbf6182e/sysstrat/strategies)。移植代码内附 [MIT 许可](https://github.com/SoulDancer27/sysstrat/blob/4ee60b96dde5f6c100d57903980f69c5dbf6182e/LICENSE)、作者、修改说明及来源。每条记录固定策略、基础类、变换、仓位、资金、标的、结果、引擎与许可证文件 SHA-256。

原信号只取收盘序列，使用固定默认参数，不在测试数据上重新估计校准系数。采用[原默认仓位计算](https://github.com/SoulDancer27/sysstrat/blob/4ee60b96dde5f6c100d57903980f69c5dbf6182e/sysstrat/core/sizers.py)，点值 1，配置比例 1，缓冲 0。目标为初始资金乘原信号除以当日收盘价，按最近整数取整，半整数取偶。方向与强度均保留。上游不根据成交重算信号。[原引擎](https://github.com/SoulDancer27/sysstrat/blob/4ee60b96dde5f6c100d57903980f69c5dbf6182e/sysstrat/engine/vectorized.py)按收盘计价，默认无佣金、无滑点且假定可持有目标。平台按目标与实际持仓的差额下单，次日开盘市价成交，每边 0.05%，没有复制原账户收益。交易失败后下个收盘按新目标与实际持仓重算差额。

在 Bubblewrap 和 seccomp 内加载固定原模块，直接运行策略、仓位计算器、向量引擎。对每条规则和行情重复使用默认成本、0.05% 佣金、2% 佣金加 0.1% 滑点，要求原信号与仓位完全相同、逐日损益差与原换手费用一致。按 257、513、768 根重算原版并对照流式实现，信号绝对误差不超过 1e-7，目标股数完全一致。平台另执行完整与截断回放，对比成交、拒单、空头持仓天数及每日权益。独立账本使用原始目标生成的委托，初始资金 100000。方向迹线在三行情联合去重，不能证明所有市场上的独立性。

## 实测

每格为成交 / 拒单。带 † 的场景曾出现负权益。演示列仅记录成交与拒单。

| 原模块 | 规则 | 演示 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|
| ewmac | 16/64 指数价差按价格波动归一 |838/97|611/90|403/300 †|539/163 †|
| acceleration | 上述趋势强度的 16 日变化 |861/57|669/15|323/363 †|415/272|
| mean_reversion | 顺势偏离与相对波动历史分位调节 |233/377|227/77|250/377 †|328/65|
| time_series_momentum | 跳月动量按 231 日风险调整 |446/302|511/3|513/0|513/0|
| bollinger | 40 日价格标准分连续反向配置 |550/414|336/391 †|673/54|627/97|
| breakout | 通道位置经指数平滑连续配置 |917/42|654/68|436/290 †|503/224|
| donchian | 55 日直接反手，20 日退出，按可见历史启动 |747/51|450/168|232/130|294/106|
| normalised_trend | 每日价差先归一再累积计算趋势 |790/147|596/105|374/329 †|653/41|
| rsi | 两日强弱偏离连续反向配置 |482/509|471/292 †|350/414 †|540/226|
| macd | 百分比柱差按历史标准差调整 |564/413|706/33|714/26|686/54|
| skew | 负收益偏度经指数平滑配置 |935/0|438/266|703/0 †|650/56|

演示初验 13.54 秒。发布时全新隔离验证及 99 次合成回放共 96.17 秒。33 组原版和独立账本核对 8.65 秒，合成行情共 16388 笔成交、5095 次拒单。开源目录合计 586 项，467 条演示成交、67 条无成交、52 条排除。合计 534 条可回测，保留历史三对合并为 531 组，其中 464 组演示有成交，距 1000 组还差 469。

独立复跑演示，按每日收盘权益统计，负权益的规则如下。最低值保留两位小数。平台没有自动终止或调整目标股数，负权益之后的结果不宜作为可投资的业绩解读。

| 模块 | 最低权益 | 负权益日数 |
|---|---:|---:|
| mean_reversion | −165518.45 | 330 |
| bollinger | −60249.25 | 454 |
| rsi | −83885.80 | 620 |
| macd | −44127.97 | 418 |

清单 9d447ebd16cd59332fcd8ce7b1c968207fba4b82775bea61e4a66505d51a2848。双路四槽 164.21 秒，HTTP 28.92/30.33 秒、Chromium 99.03/105.12 秒、V2 164.20/138.88 秒。每入口 11 条演示成交合计 7363 笔，演示拒单共 2409 次。浏览器逐条双预算，V2 共 66 场景。

## 未审队列

保留定向检索的后续入口，未验证独立性或执行约定，不计入数量。包括 [stratpy](https://github.com/quantbirrd/stratpy/blob/d83f6e8749855662b85c3e9a34bdf4f5c16d4275/src/stratpy/strategies.py)、[quant_app](https://github.com/xozai/quant_app/tree/6d7296b03304d607889858bba73a549a3612cd0a/strategies)、[falsify](https://github.com/bredy00/falsify/tree/6143820fb9a3e7c44c3fd87c5d44cad68c6cf527/falsify/strategies)、[quantsense](https://github.com/Metbcy/quantsense/blob/f6a48c6a1375a23b92136df541045677fc1dee82/backend/engine/strategy.py)。需先核准各文件许可、订单和重复规则。

## 复现

A 指上述固定版本的 sysstrat Git 目录，D 指临时目录。

```sh
python tools/import_daily28.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive e9e1968 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily28.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-037.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
