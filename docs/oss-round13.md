# 第十三批单股票日线规则

基线 `998f4fc`。15 条审阅候选通过隔离执行。Maverick 的收盘价通道和已有 Hikyuu 海龟收盘通道接近，未因窗口、比较边界和仓位差异计为新增。选入 14 条，其中 11 条在演示行情成交，3 条仅在其他测试行情成交。

目录现有 406 个来源记录，52 个排除，354 个可运行。按既有结构和人工合并口径计 351 个独立规则，其中 303 个演示成交、48 个演示无成交。原生策略另计。既有分片、报告和策略 ID 不变。

## 授权和规则映射

三个项目均使用 MIT。每条记录保留原许可通知、作者、固定 GitHub 文件链接、源码和许可 SHA-256、平台代码、参数及合成回放摘要，见[分片 022](../tools/web/static/opensource-strategies-022.json)。导入端仅读取固定 Git 对象。策略运行通过隔离 Studio，不在导入进程中加载上游模块。

- [Fary Huo / backtrader](https://github.com/faryhuo/backtrader/tree/57d7d8a08edc2732bc1ca92b5908a709194ac292/backend/resources/strategy/templates) 提供可独立执行的 Backtrader 类。选取 10 个包含实际下单和退出分支的实现。按白名单提取类，改成唯一入口名，单数据流使用固定内部键。在首次有效指标值缺少完整历史时等待，避免负索引触及未到达的值。通道参照此前高低价，成交量均值含当日。ATR 两条按原收盘条件退出，不模拟盘中触发。海龟按权益 2% 除以两倍 ATR20 向下取整，先按旧线判定退出，再更新跟踪线。网格使用固定 90–110 价格区间，每格 11 股，跨多格逐笔申报。区间外可能长期不交易，原规则按申报维护格位，拒单后可能偏离真实仓位。其余未指定数量的订单采用工作台默认股数。
- [Seth Hobson / Maverick](https://github.com/wshobson/maverick-mcp/blob/a6e17ace7cbbe30c3663623e47f6e710dc0425d3/maverick/backtesting/strategies/signals.py) 同一文件中选用三组独立的成对信号函数。Momentum 按 20 日收益越过正负 5% 买卖，VolumeMomentum 加入放量门槛和独立缩量退出，MeanReversion 按相对均线的非对称偏离进出。仅移植方向条件，平台映射为一股做多和清仓。按 ID 逐项验证，避免按文件链接合并测试。另记录模板参数定义及项目作者元数据文件的哈希。
- [Francisco Solano / AI-Strategies-StockMarket](https://github.com/Solano96/AI-Strategies-StockMarket/tree/092d4c2add39d5c34c628391d88b157fb04c61bb/src) 保留 9/14 简单均线方向与 RSI14 回穿 50 的联合条件。依照执行入口的风险比例 1 和 MaxRiskSizer，买量为可用现金除以收盘价乘双边费用因子后的价格，向下取整。卖出全仓。跳空可导致资金不足，未调整仓位或重试规则。执行器和数量计算文件的哈希另存。

均采用工作台日线收盘决策、下一开盘市价撮合，单边费率 0.05%。没有复现原账户、滑点或原收益。没有接入 Sidechair。滤除纯指标、跨标的对冲、需要模型训练、只改均线参数或许可无法核实的候选。

## 复验数据

以下列出 1005 根演示行情及三种 768 根合成行情的实际成交笔数，初始资金 100000。每种行情在 257 和 513 根处重跑，分别核对完整成交与权益前缀。独立 pandas 计算与现金账本核对每笔日期、方向、数量、成交价、费用、拒单数和每日权益。

|入口|演示|趋势|周期|冲击|
|---|---:|---:|---:|---:|
|Huo_AtrTrailingStop|60|23|55|39|
|Huo_DonchianBreakout|12|13|37|27|
|Huo_GridTrading|0|80|118|55|
|Huo_KeltnerChannel|27|10|40|22|
|Huo_RsiDivergence|10|8|14|8|
|Huo_StochasticStrategy|15|10|40|28|
|Huo_TripleMa|16|11|31|25|
|Huo_TurtleTrading|48|15|37|29|
|Huo_VolumeBreakout|0|6|16|2|
|Huo_ZscoreReversion|11|12|38|26|
|Maverick_Momentum|20|11|39|23|
|Maverick_VolumeMomentum|0|36|28|26|
|Maverick_MeanReversion|31|12|40|34|
|Solano_TrendStrength|2|3|12|11|

Chromium 经工作台目录逐条打开 Studio，在 10000 和 100000 两种资金下运行。初始资金 10000 时 Solano 成交 3 笔、拒单 1 次，其余规则的成交笔数与表中演示列相同。

初始资金 100000 时，Solano 的演示、趋势、周期和冲击分别有 3、3、3、2 次拒单。其余规则在这四组输入未发生拒单。覆盖检查不能证明未来收益或排除所有历史实现之间的经济等价性。按已有方向轨迹检查的范围为具有三组前缀摘要的 175 条移植记录。

## 其他来源核查

[dsinyakov 的 BollingerBandsStrategy](https://github.com/dsinyakov/quant/blob/21d05c56ef614be8140ead54d0d3107c2d9d0d96/src/main/java/io/codera/quant/strategy/meanrevertion/BollingerBandsStrategy.java) 需要两个标的。[SoftAlgoTrade](https://github.com/SoftAlgoTrade/TradingStrategies/tree/1bdc87c1ad15ea57cc964b31a45d2f83fc105b10) 含报价和套利逻辑。[Manudecara](https://github.com/Manudecara/Algo-Trading/tree/6a465fc3421351080d0048d919f63ce849effbbd) 的量化示例涉及固定千股反向单和附加退出条件，尚未验证同日执行顺序。这些来源本轮均未计入。

## 复现

沿用第十二批的固定仓库并追加上面三个 Git 仓库，使用 Python 3.12 生成及审计 AST 文本。需要支持 Bubblewrap、seccomp、Studio、pandas、Playwright 和 Chromium 的隔离环境。V2 使用临时回环 HTTPS 服务和独立拉取进程，私有代码远端执行保持关闭。

```sh
out=$(mktemp -d)
python tools/import_user_rules.py "$HUO" "$MAVERICK" "$SOLANO" "$out/candidates.json"
python tools/validate_bulk_strategy_catalog.py validate "$out/candidates.json" --results "$out/all.jsonl" --workers 3
grep -v Maverick_Breakout "$out/all.jsonl" > "$out/selected.jsonl"
python tools/verify_causal_ports.py "$out/selected.jsonl"
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE" "$GEKKO" "$QUANTSTRAT" "$AI" "$PTS" "$NAMUAN" "$CRYPTO49ER" "$HUO" "$MAVERICK" "$SOLANO"
python -m unittest discover -s tools/web/tests -p test_user_rules.py -v
python tools/verify_fmz_http.py --users
node tools/verify_daily_ui.cjs --users
python tools/verify_daily_hub.py --users
```
