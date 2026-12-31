# 第 24 批 · StockForge 日线权重

以 5e03296 为基线，新增 4 条，演示行情全部成交。开源目录 563 项，445 有成交、66 无成交、52 排除。511 条能运行，保守合并后 508 组，其中 442 组有演示成交。距 1000 组还差 492。原分片已用完 32 个名额，改为最多 128 片，单片仍限 1 MB，所有分片合计仍限 32 MB，旧片及哈希未动。

## 来源与差异

[localghosters/StockForge 的注册表](https://github.com/localghosters/StockForge/blob/4a534c0d00f61c04b41af397ebd878810d097f2a/strategies/registry.py) 共 13 个入口。作者署名和 MIT 许可全文随每条移植代码保留。第 033 片逐条固定注册表、各模块、配置、引擎与许可的 SHA-256。保留波动预算版投票，基础投票与 live_rule 不另计。另暂缓 2 个涉及借券的入口、5 个常见基线或独立子信号（双均线、单均线、买入持有、通道、RSI2）。

原版在收盘后给出目标权重，不给整股订单。采用引擎明确支持的 next_open，默认下一收盘未采用。平台每个收盘按当日权益乘权重除收盘价取整，提交与持股的差额。次日开盘撮合，满仓可能因费用、跳空拒单，下个收盘重新算目标。无额外成本模块，平台每边 0.05%，原配置每边 0.1%。本次对照原始信号及目标权重，独立账本对照平台映射，不主张原账户收益或成交等价。

|规则|逻辑|演示成交 / 拒单|趋势|周期|冲击|
|---|---|---:|---:|---:|---:|
|momentum_12_1|21 日前相对 252 日前动量为正|20 / 27|6 / 0|0 / 9|0 / 28|
|trend_filter_vol10|50/100/200 均线投票，60 日年化波动率按 10% 目标缩放|569 / 0|331 / 0|318 / 0|321 / 0|
|sma_crossover_filtered|20/50 均线配合 ADX、ATR 间距、RSI、MACD、成交量确认，仅均线反向离场|15 / 156|11 / 40|6 / 50|15 / 50|
|regime_long|趋势和区间两条持仓状态持续递推，按 ADX 与历史波动排名切换|31 / 168|9 / 68|27 / 42|9 / 125|

三行情共 1053 次成交、412 次拒单。演示共 635 次成交、351 次拒单。满仓拒单多、跳月动量两组没有实际成交，不能据此推断实盘质量。

## 发现与研究边界

GitHub MIT Python 检索用 next open、daily、QuantConnect 等词排除既往搜索命中，215 个仓库中抽取 78 个，与 598 个缓存仓库一起按函数搜索。要求价格、技术运算、入场、出场线索共存，排除明显前视、盘中、成本与保护单关键字，按函数名筛选。272 个仓库命中 1215 个函数，含同策略多实现、辅助函数和模板，不能据此估算独立策略总量。查询约 16 秒，下载约 26 秒，新库和缓存扫描分别约 33、136 秒。

按注册表、配置或算法文件抽查如下。计量单位不同，不混算接受率。

- StockForge 4/13 入库。其余 9 个无可直接追加的独立规则。
- [peymanhc 的配置](https://github.com/peymanhc/bitcoin-trading-strategies/tree/d9c159b5332ba685f56f6e1b110a632353089399/configs) 28 份中 3 份为四小时，25 份日线里 24 份有显式止损，28 份文档均标明 5 bp 滑点和 10 bp 费用。当前直接可用 0，单扩成本后最多 1 份值得再查，不能把币种仓位直接当整股。
- [Quant-WorkBench](https://github.com/vaughanf1/Quant-WorkBench/blob/ab1aa567ec81798a0c1060085bf47983022daec2/backend/app/backtest/engine.py) 15 个内置信号，筛股及组合执行，默认 5 bp 滑点和 1 bp 佣金，直接可用 0。
- QuantConnect 抽查 WQU-MScFE-Capstone-MGS、jingkailai、austinbyersking 的 4 个算法文件，2 个多标的或选股，2 个分钟期权，直接可用 0。

这些样本中预计剩余可直接追加 0，未审函数没有可靠外推依据。优先研究[第 21 批](oss-round21.md)的 magic-alt 与 QuantP，两个上限合计 37，仍须排重。建议独立离线验证器显式选择版本，锁定上游、报价精度、股数手数、滑点裁剪、最低佣金、税费、行情和参数摘要。先仅支持次开市价单，逐笔对照跳空、窄幅、整手、资金不足和卖出税费，不支持的保护单或盘中路径直接拒绝。前缀对照通过前不入库，不与默认报告混排。本批未实施研究撮合。

## 验证

隔离器内仅从固定模块提取函数及必要常量，不加载外部初始化代码。三行情各 768 根并分别截到 257、513，逐日对比原函数权重，绝对容差 1e-10。按原始权重另算有符号订单，核对 12 份完整账本、24 次截断成交与权益。初验 4.2 秒，首次发布因旧分片上限停止，调整后全新发布 30.6 秒，原版对照 2.9 秒。核心 81 项、专项 14 项通过。

固定发布清单 2417326954c43a39383da936e38584b2964a9075b9c5bed720983a26848748ff。四槽双路总计 44.4 秒，HTTP 两路 10.3/8.9 秒、Chromium 33.9/35.0 秒、V2 40.3/44.4 秒。各入口均覆盖 4 条和 635 笔演示成交，浏览器双预算，V2 共 24 个场景。

## 复现

A 指上述固定版本 Git 目录，D 指临时目录。

```sh
python tools/import_stockforge.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 5e03296 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_stockforge.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-033.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
