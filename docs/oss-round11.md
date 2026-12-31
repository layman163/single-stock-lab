# 第十一批单股研究规则

基线为 `5a3b962`。15 个候选经 Studio 隔离执行，12 个在 1005 根演示行情成交，3 个无成交。其中 `PTS_StrengthRecovery` 在趋势、周期和冲击三组行情也都没有成交，保留在候选生成器中供复查，未收入目录。其余 14 个以新分片加入，未修改旧分片和历史报告。

|目录口径|有成交|演示无成交|可运行合计|
|---|---:|---:|---:|
|来源记录|291|45|336|
|保守去重规则|288|45|333|

另有 52 个历史排除条目。29 个原生条目另计。以上仅为执行覆盖，不能从成交次数推断策略质量。

## 来源与适配

- [Yi Li（charliedream1）和贡献者的 ai_quant_trade](https://github.com/charliedream1/ai_quant_trade/tree/a74136f52631936665865433f4e5e785c4ddb3ed) 采用 [Apache-2.0](licenses/Apache-2.0.txt)。前五个来自 `egs/examples/strategy_examples`。按原引擎对已有多仓忽略重复买入，空仓买入 100 股，卖出数量 0 表示清仓。ETF 趋势规则的输入改为所选单股。另五个来自 `egs_skill/vibe_trading_skills`，只保留原多、空、观望信号。平台映射为目标 +1、−1 股和不发新单，反转时一次交易两股。云图不使用未来移位线，蜡烛形态中两种中性模式不投方向票。
- [bbeale 的 py-trade-signal](https://github.com/bbeale/py-trade-signal/tree/d43fc119a223b3bba301c66c640bf689996b2754) 采用 MIT，各适配器保留完整许可通知。仅移植默认单数据输入下成对的 buy/sell 判断，平台映射为买一股、清仓。根据 [Finta 指标定义](https://github.com/peerchemist/finta/tree/af01fa594995de78f5ada5c336e61cd87c46b151) 独立计算，不加载上游模块。VZO 按实际布尔表达式判断阈值与前置趋势，卖出端采用 ADX 小于 20 或负向 DI 占优。
- [分片 020](../tools/web/static/opensource-strategies-020.json) 每条保留作者、固定文件链接、源文件与许可 SHA-256、改写说明、代码和验证摘要。前五条另存原引擎哈希。生成器只读取 Git 对象。信号、成交和权益参考测试不执行外部代码。

日线收盘计算、次日开盘市价成交。目录采用初始资金 100000、单边费率 0.05%。没有复刻上游账户、滑点、卖空借券成本或交易所规则，也不宣称复现原收益。Sidechair 固定滑点策略仍未纳入。工作台会把资金设置传给 Studio。使用初始资金 10000 时，SimpleStrength 在同一演示行情成交 10 笔，拒单或资金不足 92 次。资金 100000 时成交 11 笔、无拒单。保留原数量，不按资金缩小订单。

## 逐项证据

表内为成交笔数。后三列各 768 根日线，分别从第 257 和 513 根截断重放，逐笔成交与逐日权益必须和长序列的相同前缀完全一致。独立 pandas 参考和单独的现金账本另核对全部 42 组行情的方向、数量、价格、费用与权益。

|规则|演示|趋势|周期|冲击|
|---|---:|---:|---:|---:|
|AQT_VolumeHigh|0|24|26|20|
|AQT_UpperBand|16|15|35|29|
|AQT_SimpleDif|52|41|37|41|
|AQT_SimpleStrength|11|10|40|22|
|AQT_DelayedTrend|10|9|27|15|
|AQT_CloudCross|2|1|5|3|
|AQT_Seasonal|9|7|7|7|
|AQT_VolRank|106|17|22|13|
|AQT_TrendVolume|12|25|34|22|
|AQT_CandleVote|68|109|118|127|
|PTS_DivergingMacd|11|8|1|11|
|PTS_ObvDivergence|14|25|28|48|
|PTS_FlowRecovery|0|2|1|0|
|PTS_VolumeZone|18|9|37|25|

按交易条件审查近似项，如 SimpleDif 使用简单均线差及其简单均线，SimpleStrength 使用有限窗口涨跌和而非 Wilder 递推，UpperBand 以中轨退出，Seasonal 包含独立空头方向。除结构去重外，对已有三组轨迹的条目比较成交日期与方向组合。有限行情不能证明全部历史来源在所有输入上都不等价。

## 复验

使用有 Bubblewrap、seccomp 和 Studio 依赖的 Linux，另需 pandas、Playwright 和 Chromium。前七个上游目录沿用第十批，AI 和 PTS 使用本页固定提交。验证结果写到新路径。

```sh
out=$(mktemp -d)
python tools/import_research_signals.py "$AI" "$PTS" "$out/candidates.json"
python tools/validate_bulk_strategy_catalog.py validate "$out/candidates.json" --results "$out/all.jsonl" --workers 2
grep -v PTS_StrengthRecovery "$out/all.jsonl" > "$out/selected.jsonl"
python tools/verify_causal_ports.py "$out/selected.jsonl"
# NAMUAN、CRYPTO49ER 见第十二批固定来源。
python tools/audit_port_sources.py "$PYNE" "$VNPY" "$TA4J" "$FMZ" "$ARCHIVE" "$GEKKO" "$QUANTSTRAT" "$AI" "$PTS" "$NAMUAN" "$CRYPTO49ER"
python -m unittest discover -s tools/web/tests -p test_research_signals.py -v
python tools/verify_fmz_http.py --research
node tools/verify_daily_ui.cjs --research
python tools/verify_daily_hub.py --research
```

浏览器从工作台策略库打开真实 Studio 链接。V2 使用回环 HTTPS、临时会话与独立拉取进程，检验版本哈希、六个场景、前缀审计和滑点缺失标记，私有远端保持关闭。
