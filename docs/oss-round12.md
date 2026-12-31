# 第十二批用户策略

本批从两份 MIT 仓库移植四条日线订单或信号规则。目录共 392 条，52 条排除。340 条可运行来源中 295 条在演示行情成交。按现有结构与成交方向去重口径共 337 条规则，292 条演示成交，45 条演示无成交。29 个原生条目另计。

## 来源和边界

- [namuan / trading-utils](https://github.com/namuan/trading-utils/tree/595361fb2444660b19715144860f093686038e77) 的 MovingScale 用剩余现金的 50% 向下取整，收盘高于百日线且百日线高于两百日线时连续加仓。StrengthScale 采用非优化入口指定的 RSI10、20/90 和四档剩余现金比例，按申报量推进。若有拒单或拆股，累计申报量可能偏离实际仓位。两条都沿用 Backtrader 下单逻辑，行情与费率采用工作台设置，不沿用 Yahoo 复权源与上游 0.1% 费率。
- 同一作者的 Ladder 从第 201 根起逐档判断 20 至 200 日均线，每 20 日一档，各自锁存上次买卖方向并共用零至十股信号仓位。逐笔保留同日指令顺序，不合并成净仓。原文用当日收盘记账，移植保留买卖指令序列，改由工作台下一开盘撮合。未成交不会回写原信号账本。
- [Jack Crypto49er / Gekko-Strategies](https://github.com/crypto49er/Gekko-Strategies/tree/653ec5df3a57b751716856a5f9c2c19e6cfa53c3) 的 Fibonacci Trendlines 按 JS 实际条件与同名 TOML 移植。8、21、55 期 EMA 由各自简单均值初始化，多头排列时发出买入建议，中线低于慢线发出退出建议。平台以一股做多和清仓执行。未复现 Gekko 账户和实时历史缓存。
- [目录分片 021](../tools/web/static/opensource-strategies-021.json) 包含逐文件固定链接、源文件、配置与许可摘要、MIT 通知、执行代码与三行情轨迹摘要。仅从 Git 对象读取源数据，不启动其下载器、策略程序或交易接口。没有模拟原收益、滑点或借券成本。

## 逐项证据

工作台初始资金 10000 和目录资金 100000 的成交笔数分别列示。单边费率 0.05%，演示行情 1005 根，无拒单。后三列各 768 根，在第 257、513 根另截断重放并比对权益、成交前缀。独立 pandas 参考和账本对照方向、日期、数量、价格、费用、逐日权益。

|规则|工作台 1 万|目录 10 万|趋势|周期|冲击|
|---|---:|---:|---:|---:|---:|
|Namuan_MovingScale|47|64|7|34|12|
|Namuan_StrengthScale|14|14|15|9|4|
|Namuan_Ladder|200|200|94|110|93|
|Crypto49er_EmaStack|12|12|9|29|19|

三组交易方向摘要与有同期验证的旧记录无完全重复。有限样本无法证明所有市场上逻辑独立。本轮另查的 StockSharp 自定义许可、需要额外新闻信息的形态说明、依赖未核实 Vivace 实现的研究笔记，以及存在初始化前视风险的 ATR 示例均未纳入。

在第十一批相同环境另准备上述两个固定仓库，分别设置 NAMUAN 和 CRYPTO49ER。

```sh
out=$(mktemp -d)
python tools/import_scale_signals.py "$NAMUAN" "$CRYPTO49ER" "$out/candidates.json"
python tools/validate_bulk_strategy_catalog.py validate "$out/candidates.json" --results "$out/results.jsonl" --workers 2
python tools/verify_causal_ports.py "$out/results.jsonl"
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE" "$GEKKO" "$QUANTSTRAT" "$AI" "$PTS" "$NAMUAN" "$CRYPTO49ER"
python -m unittest discover -s tools/web/tests -p test_scale_signals.py -v
python tools/verify_fmz_http.py --scale
node tools/verify_daily_ui.cjs --scale
python tools/verify_daily_hub.py --scale
```
