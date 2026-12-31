# 第 27 批 · Quant Tools 的独立仓位函数

基于 d6b8234 增加[分片 036](../tools/web/static/opensource-strategies-036.json) 三条。575 项中 456 条演示有成交、67 条无成交、52 条排除。523 条可回测，沿用历史三对合并统计为 520 组，其中 453 组演示成交。距 1000 组仍差 480。结构与三种行情方向迹线核对无新碰撞，有限样本无法证明任意市场下的独立性。

## 筛选

复用上轮 Pine 粗筛的 25 个文件，其中 4 个已发布。本批余下 21 个暂未采用。Eterna 的 6 个剩余动量文件有同根冲突、不可达分支或枢轴时点待证。另 15 个包含常见交叉、仅入场、实际持仓计时、权益比例反手等。例如 Sidechair ADX 过滤使用 95% 权益反手，不能当作独立的方向序列直接映射。未改原滑点或采用新的文件级许可。缓存中 ChonkiAI 存在未定义基类且原买入股数按成本和剩余资金递减，仍不移植。

选用 Sean Caso 的 [quant-tools](https://github.com/scaso01/quant-tools/tree/3f5c11358e542fb216d20da1b8e618db9031e6d9)，每个适配器内嵌 [MIT 全文](https://github.com/scaso01/quant-tools/blob/3f5c11358e542fb216d20da1b8e618db9031e6d9/LICENSE)、署名、源链接和修改说明。分片固定源码、原引擎、测试及许可证散列。[高级仓位模块](https://github.com/scaso01/quant-tools/blob/3f5c11358e542fb216d20da1b8e618db9031e6d9/src/quant_tools/backtest/strategies_advanced.py) SHA-256 为 efa4a988751cd84fe593b95b1e3b45f09251ed15cb7f056c34017950ebff4cdf。八个入口中，配对依赖第二资产，轮动及利差在没有外部输入时退化为常见动量，risk_parity_dynamic 与 volatility_targeting 在默认参数下重复（隔离执行两原函数，三行情各 257、513、768 根共 4614 个含重叠的权重逐项相等），趋势跟随在触及跟踪线后可当根重开、与均线方向高度重合。五个均不计入。

## 标准化研究回放

三个原函数仅接收收盘价、可选成交量及规则参数。静态复核未发现账户、交易状态、未来切片或盘中保护委托。隔离器运行原模块并检查函数签名，截取[引擎](https://github.com/scaso01/quant-tools/blob/3f5c11358e542fb216d20da1b8e618db9031e6d9/src/quant_tools/backtest/engine.py#L64-L78)的原收益和成本计算语句，分别以 0、默认 0.1%、压力 2% 核对仓位不变及收益等于前一仓位乘日收益减仓位变化绝对值乘费率。未运行上游报告模块。三种费用不新增条目。

前两条沿用第 25 批方向映射，−1、0、1 对应空一股、空仓、多一股，反手差额两股。第三条沿用 StockForge 目标权重映射，收盘按权益乘权重除收盘价取整，下单差额。统一初始资金 100000，次开成交，每边 0.05%，无借券成本。原版按收盘收益计价，无整股订单，不主张原收益或执行等价。

| 原函数 | 规则与独立性 | 演示成交 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|
| mean_reversion | 20 日样本标准分低于 −2 做多，高于 2 做空，回到绝对值小于 0.5 的中性区归零。与持仓直到反向或仅做多的规则不同 |45|34|69|61|
| breakout | 使用上游测试覆盖的量价分支，突破此前 20 日收盘极值并高于此前均量才转向，均量非正时豁免 |12|9|27|13|
| volatility_targeting | 截至昨日的 20 个简单收益样本标准差，252 日年化，目标 15%，上限 100%。保留原代码额外一日滞后，区别于当日 EWMA 递推 |965|721|737|685|

上述样本均无拒单。演示初验 2.95 秒。全新隔离回放 27 次耗时 28.47 秒。三行情 257、513、768 根分别比较原仓位和流式实现，核对前缀，独立生成整股委托并复核成交和每日权益，9 组账本共 3.30 秒。

清单 441247004d354893dce6906305f46337b3f0c422d219af36d0057e3c4c3c07f9。双路共享四槽用时 50.62 秒，HTTP 13.24/9.03 秒，Chromium 42.12/34.26 秒，V2 50.61/36.91 秒。每个入口演示合计 1022 笔，每条在浏览器回测两个预算，V2 验证 18 个情景。

## 复现

A 指上述固定版本的 quant-tools Git 目录，D 指临时目录。

```sh
python tools/import_daily27.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive d6b8234 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily27.py "$A" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-036.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
