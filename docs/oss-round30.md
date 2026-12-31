# 第 30 批 · 日线目标权重

基于 4f67a49，[分片 039](../tools/web/static/opensource-strategies-039.json) 增加两组。593 项中 474 条演示有成交，67 条无成交，52 条排除。541 条可运行，按历史三对重复合并后 538 组，其中 471 组演示成交。距目标还差 462 组。

## 发现与排除

先查历史函数缓存，再按 generate_positions、target_weights、generate_weights 等接口、回测集合及杠杆择时关键词检索标明 MIT 的 Python 库。搜索用时 5.5 秒，获取 119 棵浅克隆树用时 42.2 秒，过滤已知作者后扫描 118 棵用时 28.1 秒。57 库命中 267 个函数，包含辅助函数，未逐个审完。Quant 100 已在第 14 批处理。命中最多的 taku629/backtest-auditor（46 个）包括刻意引入前视的测试样本。FloofyJin 依赖盘中退出，MarketSignalWorks 部分规则依赖全样本聚类，均不采用。两个入选库中跳过均线、通道、布林带等常见近似规则、跨标的和用户组合模板。两条入选规则对历史已存三行情方向签名无碰撞。仅按有证据的重复合并，无法证明历史条目间不存在更多等价逻辑。

## 来源与核验范围

- [Ivan Moyo 的 TrendVolTarget](https://github.com/ijmh2/too-good-to-be-true-backtester/blob/e3270000dbe53a38fd205808d838d3dd63d9f07f/tgtbt/strategies/trend.py)（[MIT](https://github.com/ijmh2/too-good-to-be-true-backtester/blob/e3270000dbe53a38fd205808d838d3dd63d9f07f/LICENSE)）。高于 200 日均线才按截至当天的 20 个日收益样本标准差定权，年化目标 15%，最高 100%。与第 26、27 批无趋势门控的波动率策略有不同空仓条件。只从包入口和数据模块提取原常量及 to_returns，执行原策略、基类、成本和回测模块。核对收盘间收益、权重延后一日及换手费用，分别用 0、默认 5、200 基点。
- [wrgdevs 的 RegimeSwitchingStrategy](https://github.com/wrgdevs/algorithmic-trading-backtester/blob/f3d0c8e733b0da114c3c858892fdf11eb8e14fad/src/strategies/regime.py)（[MIT](https://github.com/wrgdevs/algorithmic-trading-backtester/blob/f3d0c8e733b0da114c3c858892fdf11eb8e14fad/LICENSE)）。原函数使用第一列为基准，单列时排名自动入围，必须同时高于 200 日均线且 63 日动量为正才满仓。未复现多资产轮动。执行原基类、策略与 Portfolio.simulate，对照每日权重与换手扣费。佣金和滑点分别取零、默认 10 加 5、压力 200 加 30 基点。

分片保留逐文件 SHA-256、作者、原许可全文和修改说明。上游代码仅在隔离验证器内运行。只复用不依赖成本和成交反馈的目标权重。标准回放按实际收盘权益乘目标权重除收盘价取整，扣除持仓得到委托，次开市价执行，单边 0.05%，不模拟原版分数股或滑点。拒单可能导致实际持仓持续偏离目标，不能将回放与原收益直接比较。未修改生产撮合。

| 规则 | 演示成交 / 拒单 | 趋势 | 周期 | 冲击 |
| --- | ---: | ---: | ---: | ---: |
| TGTBT | 456 / 0 | 156 / 0 | 108 / 0 | 95 / 0 |
| WRG | 19 / 42 | 20 / 10 | 12 / 57 | 3 / 75 |

隔离初验 3.0 秒，发布重放 30.9 秒。三类行情分别检查 257、513、768 根原版权重和流式计算，执行 6 条完整回放及 12 条截断回放。重新运行原版并以独立整股账本核对逐笔方向、股数、开盘价、费用、拒单、每日权益用时 8.3 秒。WRG 冲击样本稀疏，不宜据此推断业绩。

演示最低权益分别为 93637.39、89044.13，两条演示及三行情均未见非正权益。双路四槽发布清单摘要为 `b4fa8d74aca1fa3525299d85dea4873a8705776de2ca38f19579c4ecf175eb6c`，并发阶段 62.982 秒。HTTP、Chromium（每条两档资金）、V2（每条六场景）逐条通过，各入口演示成交合计均为 475。单路耗时 HTTP 23.967 / 26.895 秒，Chromium 36.071 / 45.411 秒，V2 38.469 / 52.203 秒。

本地 81 项核心测试、14 项专项与目录测试、CLI 实验复现通过。Chromium 逐条检查管理页及 Studio 风险文案与目录完全一致，切到新建或原生策略后不残留。

## 复现

A、B 分别指上述固定版本的 too-good-to-be-true-backtester、algorithmic-trading-backtester Git 目录，D 指临时目录。

```sh
python tools/import_daily30.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 4f67a49 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily30.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-039.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk30
```
