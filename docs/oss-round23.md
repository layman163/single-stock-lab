# 第二十三批 · 逐日形态与原股数验证

基线 `7d0ce21`。新增[分片 032](../tools/web/static/opensource-strategies-032.json) 3 条，累计 559 条来源记录，441 条演示有成交、66 条演示无成交、52 条排除。507 条可运行，沿用三对合并口径保守计 504 组。原生另计。没有修改生产撮合、旧任务或授权配置。

## 复核依据

复用第十六批 AmpyFin 的 195 项清单。复查 6 条已有双向成交、但先前因相近或稀疏暂缓的形态函数。逐日对照形态原始触发集合，再对照实际委托和成交。两种比较用途不同，账户空仓时的卖出信号可能不会产生订单。另查的 10 条归档函数在趋势行情首根就发出非零股数，存在未满窗口时缺值被夹为极端评分的问题，不通过修改预热期纳入。向量版账户代码直接按同收盘价更新现金且含组合限额，也不采用。

新增的 `--candles` 模式在参考沙箱中比较 3 × 768 日的触发日。下表均省略 CDL 前缀。仅在左右各有独有触发日时保留左侧供复核。样本无法证明全市场数学独立。

|候选|比较对象|仅左|共同|仅右|
|---|---|---:|---:|---:|
|CLOSINGMARUBOZU|BELTHOLD|97|17|129|
|CLOSINGMARUBOZU|LONGLINE|65|49|213|
|SHORTLINE|LONGLINE|352|0|262|
|SHORTLINE|SPINNINGTOP|243|109|478|
|TASUKIGAP|XSIDEGAP3METHODS|11|0|22|
|HIGHWAVE|SPINNINGTOP|0|305|282|
|HARAMICROSS|HARAMI|0|55|92|
|MARUBOZU|CLOSINGMARUBOZU|0|17|97|

[Yeon Lee 原函数及 simulate_strategy](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/strategies/talib_indicators.py) 采用 [MIT](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/MIT_LICENSE.txt)。分片含原始通知、作者、源码、许可和 [control.py](https://github.com/yeonholee50/ampyfin/blob/6c324e9ae386ea59bd230ff813cc68661c95dc40/control.py) 摘要。正值买、负值卖、零等待。每次买量按净值 10% 和可用现金分别除收盘价向下取整后取小，持股时卖出一半向下取整且至少一股。信号使用已到达行情，单股日线收盘决策，下一开盘按工作台市价撮合，初始 100000，单边费率 0.05%。验证独立交易函数，不复现组合排名、账户路由或上游收益。

|规则|演示 1005 日|趋势|周期|冲击|
|---|---:|---:|---:|---:|
|收盘端短影长实体|0|39|45|29|
|双短影短实体|0|108|105|134|
|跳空后反色未补缺口|5|1|0|5|

上述演示及三类行情均零拒单。第三条成交稀疏，趋势样本只有一笔买入，周期样本没有交易。前两条在演示数据无成交。成交仅证明路径可运行，不证明交易质量。

## 新来源抽样

另定向抽样 12 个仓库，未从中新增。[AmiBroker 示例](https://github.com/NguyenDinhQuoc/algorithmicTradingStrategies_amibroker/tree/c75d5e939be55f291142e257e495692b6416ca9e) 仅 README 和许可，[TradeStation](https://github.com/VANQUOC81/TradeStationAlgorithmLibrary/tree/0e70a91df6d9dad780bad844a6ba4b516527ed7e) 只有 ELD 策略文件。[Gabriel Weich](https://github.com/gabrielweich/jesse-strategies/tree/403421bce8bb1d3610316d3b3379ca4b7b1d2b1d) 与 DLC-BZ 的 Jesse 样本提交相同，七条需核对框架 size_to_qty、交易对精度及同价下单。另两份 Jesse 样本没有形成可直接核验的日线组。四个 Freqtrade 样本含空库或分钟 ROI、固定止损及小时线，例如 [paulcpk](https://github.com/paulcpk/freqtrade-strategies-that-work/tree/1e154a2f6b9aeecbaacb7db5ed6b866603daee2c)。两份 Go 样本未找到可独立验证的兼容执行路径。保留之前三组成本模型阻塞。

## 复现

A 指固定 AmpyFin Git 目录，D 指独立临时目录。两批旧导入输出及清单与基线逐字节相同。

```sh
python tools/import_ampyfin.py "$A" "$D/candidates" --candles --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 7d0ce21 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-032.json" --inventory "$D/inventory"
python tools/verify_ampyfin.py "$A" "$D/refs" --candles --proof-dir "$D/proofs" --manifest "$D/plan.json"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python -m unittest tools.web.tests.test_release_batch
```

原版隔离取证 2.60 秒，演示初验 4.37 秒，全新隔离发布 22.53 秒，包含 9 个完整情景及 18 个成交和权益前缀。按[有符号委托](../tools/web/tests/ampyfin_candles.txt)重建独立账本，对照 9 份原版与平台成交日、股数、价格、费用、拒单及每日权益，含同源 76 条的固定源码审计共 7.84 秒。

清单 `8043f46e530823598d1b925ab305c4c62be2cf636e6e958fd4200248546ef197`。双路共享四槽 43.22 秒，含启动和校验 46.46 秒。HTTP 3 次、Chromium 两档 6 次、临时 HTTPS 与独立认证拉取执行器 V2 共 18 个场景，最长一路分别 9.23、34.21 和 43.22 秒。标准档各 5 笔，3 个 ID 覆盖一致。
