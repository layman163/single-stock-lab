# 第九批 · 限价与移动止损

从 6d04198 的独立分支追加，和策略管理 V2 可分开核查。新增 2 条，累计 365 个来源，313 个可回测，270 个演示成交、43 个无成交、52 个排除。按第八批口径合并后为 310 条独立规则，其中 267 条演示成交、43 条无成交，距 1000 仍差 690 条。

[原文摘要、署名、许可通知及成交证据](../tools/web/static/opensource-strategies-017.json) 均固定至 [FMZ 7853bb2](https://github.com/fmzquant/strategies/tree/7853bb2bf262c4567ac238d3552d97f0e50cb801)。仅适配逐文件明确 MPL-2.0 且正文 SHA-256 与人审白名单一致的源码。没有改动底层 broker。静态筛查限定含 entry、exit 且没有显式时段、做空、平仓等特征的文件。FMZ 18 个、存档 9 个命中，属于文本初筛，含重复及其他不符合语义的候选。未把编译通过计为执行通过。

| 策略 | 来源 | 演示 1005 根成交 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|
| DirectionalStop | @caddjax、© jrregencia，1 日 | 110 | 42 | 48 | 88 |
| MFIRecoveryLimit | © traderhub，3 小时改按日线 | 0 | 36 | 34 | 38 |

- 正负 DI 共用同一个非负波动分母，使用六期 Wilder 方向分量比较交叉。单股持仓确认后按上一日高点乘 0.97 单向提高止损，撤换旧单。若新止损在挂出时已被收盘价穿过，下一开盘以市价退出。否则下一交易日起按真实 Stop 委托撮合。演示 243 次撤单，均为调整保护价。零拒单。
- MFI 采用 14 根收盘价与成交量，先低于 20 再高于 20，收盘价乘 0.999 限价入场。信号日即计第一根，四个后续交易日可成交。取消到期未成交单。持仓确认后按最近入场信号价设置上下各 1% 互斥单。开盘可成交者优先，开盘在区间内且两价同时触及时先止损。原代码默认禁止加仓，仍更新信号参考价。演示零成交，保留无成交分类。日线没有日内路径，无法复刻原三小时收益。

两条实测工作台 HTTP 200，三种 768 根合成行情与 257、513 根前缀共 12 组权益及成交一致。独立订单模拟核对 286 笔的成交日、方向、价格、类型和手续费。专门构造限价单在第四个交易日触价和第五个交易日才触价的镜像，验证前者成交、后者撤单。所有 134 个有来源哈希的适配器重新生成一致。

## 额外来源筛查

| 固定树 | 处理 |
|---|---|
| [Backtrex](https://github.com/LePotoRico2105/pine-script-strategies/tree/e8bb2935b98ca446ad1063fb75a500410d344c5a) | 5 个带价格退出脚本，涉及入场即挂保护单、双向或点值，未用持仓后挂单替代 |
| [TradingSignalBot](https://github.com/TradingSignalBot/tradingview-strategies/tree/431040f88dd5f42aca041a64ab49ef06bfc3324b) | 未找到 strategy.entry |
| [hirawatt](https://github.com/hirawatt/pineScripts/tree/c2848e3da7c386c4d3c99dcb40d3786981a6d23d) | 3 个含入场文件，涉及双均线重复或按跳数退出 |
| [Marketshree](https://github.com/Marketshree/pinescript/tree/0594fabdc95d0a4b67e69e3086d5f858afd0f531) | 3 个文件涉及多路反向或持续双向限价单 |
| [howtrader](https://github.com/51bitquant/howtrader/tree/fcad8e2d86825506b9d33441ab78be853c2c3bdd) | 示例含分钟聚合、分层停止单及既有 vn.py 相似逻辑 |
| [AlphaSuite](https://github.com/rsandx/AlphaSuite/tree/842344db29c38a93be8d2c32ebdb0eff2f000290) | 根许可署名为占位符，不采纳 |
| [askcharts](https://github.com/realgrapedrop/askcharts/tree/d6b0ac3d0ee722b86d95419b12e528134a737e27) | 10 个含 entry 的 Pine 文件，属于第三方转载，需先追溯原始仓库 |

## 复现

沿用第八批固定源码路径和隔离环境。

```sh
python tools/scan_pending_orders.py "$FMZ" "$ARCHIVE" /tmp/orders9.json --candidates /tmp/c9.json
python tools/validate_bulk_strategy_catalog.py validate /tmp/c9.json --results /tmp/demo9.jsonl --workers 2
python tools/verify_causal_ports.py /tmp/demo9.jsonl
python tools/verify_fmz_http.py --pending
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE"
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```
