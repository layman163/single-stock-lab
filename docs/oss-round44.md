# 第 44 批 · Devin Liang 单股日线目标

基线 66799c1。新增[分片 053](../tools/web/static/opensource-strategies-053.json)的 5 条规则，合计 782 条可运行、779 组保守独立。演示有成交 683 条，未成交 99 条，另排除 52 条。旧分片和历史报告不变。

## 来源及筛选

按历史仓库缓存去重后取 52 棵新树，31 棵命中 175 个函数，22 棵命中 71 个事件方法，两组可重叠。筛查时 [Spectre](https://github.com/Heerozh/spectre) 有 986 星，样例为双 EMA 和组合，未选。QuantJourney 的目标波动趋势样例需要多资产风险模型。fresh_strategy 的小时模型不适用，DOGE 日线模拟器将零信号处理为继续持有，直接当成目标仓位会改变交易。

采用 [244196806qq/quant-research-platform](https://github.com/244196806qq/quant-research-platform/tree/19c49e186681201bd5efc6616d0bda997f9b904b)，筛查时仅 1 星，社区验证有限。[MIT](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/LICENSE)，版权 Devin Liang，保留许可全文、修改说明、固定文件 SHA-256 和源码行号。11 个注册函数中，跳过持有、普通价格均线分档、年化波动近似、需另配组件的组合及学习占位。6 个实跑中 ATR 异常减半和 EWMA 的两档演示均为 1/3 和 2/11，尽管冲击行情有差异，保守舍弃 ATR。保留的规则分别依靠三均线覆盖优先级、价格标准分清仓、涨跌均值保留底仓、固定波动四档、指数波动相对自身长均值降仓。

## 口径与风险

隔离加载原始 strategies、indicators、position_sizing 和 backtest 模块，仅用空模块满足未调用的 Streamlit 导入。调用 [simulate_strategy](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/backtest.py#L181-L344)，单股手工权重 1、默认 fixed 每日调仓、无入金，收盘直接映射 Adj Close，不做二次复权。原默认禁杠杆，标准分和 RSI 超卖的原始两倍信号经 clean_signal 裁到一倍。预热期默认满仓。原版按前日权重乘当日收益，分别核对默认零成本及换手费用 0.1% 加滑点 0.2% 的逐日权益，确认成本不改变目标。每个样本还在 257 和 513 根重新计算，与完整目标前缀及逐根适配器对照。

平台以当日权益乘目标权重除以收盘价，向零取整股，次开市价，单边 0.05%，不另模拟滑点。独立账本据此对照成交、拒单、权益，不能据此声称复现原收益。标准分策略 10 万演示拒单 358 次，RSI 趋势样本最低权益约 23708，EWMA 两档演示成交稀疏。所有 5 条均有演示成交，实测未出现非正权益。

| 原函数 | 1万演示成交/拒单 | 10万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [LiangDaily_Lma](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L42-L54) | 262/4 | 648/17 | 545/4 | 567/9 | 559/9 |
| [LiangDaily_Lzscore](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L57-L65) | 64/12 | 52/358 | 63/34 | 58/37 | 53/34 |
| [LiangDaily_Lrsi](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L77-L84) | 67/4 | 229/31 | 206/21 | 243/35 | 172/38 |
| [LiangDaily_Lrolling_std](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L87-L95) | 392/3 | 918/11 | 653/4 | 683/2 | 671/0 |
| [LiangDaily_Lewma](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L109-L117) | 1/3 | 2/11 | 3/0 | 3/1 | 126/19 |

## 发布验证

* 两档演示共计 786/26 和 1849/428 笔成交/拒单。三行情 15 组完整 768 根、30 组截断，完整成交 4605、拒单 247。发布前新鲜回放 28.0 秒，原版目标与账本验证 5.2 秒，两档演示独立对照 12.9 秒。
* 冻结清单摘要 `e3754df157e19e1ce050c9ec67edd933ed4b6b1809caa7688240df2f95058eae`。四工作槽、各阶段双路，合计 48.552 秒。HTTP、Chromium、V2 各 5 个 ID 覆盖完整，10 万演示各汇总 1849 笔。Chromium 逐项运行两档预算，V2 每项 6 个场景。另在策略管理详情和 Studio 比对实测风险原文。
* [持久近似拒收记录](../tools/near_duplicates.json)按原仓库、路径、类和原始文件摘要继承[第 42 批](oss-round42.md)判定。本轮重新读取固定对象核对 VWAPReversion 第 497–539 行和 WedgePattern 第 284–340 行。候选验证时输出 reject 或 manual-review 并跳过，发布再次检查并拒绝混入的记录。变更或缺失摘要需要人工复核。新适配器应提供 sourceClass，旧 StocksX 支持 X 前缀。文件或类改名仍须人工检索。清单纳入运行器摘要，未改历史分片。
## 复现

A 指上述固定版本的 244196806qq/quant-research-platform Git 目录，D 指临时目录。

```sh
python tools/import_daily44.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 66799c1 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily44.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-053.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk44
```
