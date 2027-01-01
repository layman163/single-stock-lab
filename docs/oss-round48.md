# 第 48 批 · 学术复现中的固定持有信号

基于 b4f139f，新增[分片 057](../tools/web/static/opensource-strategies-057.json)两条研究策略。805 条开源可运行，10 万演示中 705 条有成交、100 条无成交，52 条排除。合并历史别名为 802 组。未改动历史分片、撮合、身份认证或研究引擎。

## 筛选和来源

本轮按学术复现、交易竞赛、策略库和具体交易系统名称组合检索，缓存去重后取 53 棵明确许可候选树作静态筛查，未对全部仓库逐笔审计。采用 Adib Hossain 的 [MIT 复现代码](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/LICENSE)，筛查时 0 星。原文件、依赖和许可均固定哈希，适配器含 MIT 全文、署名与修改声明。论文提供研究背景，未将论文作者列为代码作者。

[规则族](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/src/techrules/rules.py#L43-L136)有 42 个配置。连续均线状态 VMA 与常见均线类接近，排除。FMA 和 TRB 各取预注册网格首组 (1,50,0)，其余窗口和阈值不计。前者要求上一个均线已定义且今天新越界，后者突破此前 50 根收盘区间即可触发。两者都从信号日开始锁定 10 根目标，再空一根，期间忽略新信号。三组 768 根行情中分别有 505、453、412 根原始目标不同。另测试区间内穿越和禁入结束后的连续新低。

在原隔离器用全长及两个截断样本运行完整规则文件的 positions，核对逐日目标，按[原研究](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/scripts/index_study.py#L105-L116)提取纯函数 [performance_matrix](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/src/techrules/reality_check.py#L43-L45)，用下一日收益仅检查事后无费对数收益。未运行显著性检验或独立的 VMA ETF 账户。原研究给出方向，未生成券商订单。平台逐日按收盘权益取整股、次开执行、单边 0.05%，无额外滑点，不模拟融券与强平。即使目标不变也可发生再平衡交易。以下为标准化回放的成交笔数和拒单次数。

| 原版入口 | 1 万 | 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [BLLResearch_BFMA](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/src/techrules/rules.py#L124-L136) | 82/6 | 79/46 | 49/29 | 183/138 | 147/63 |
| [BLLResearch_BTRB](https://github.com/adibhos/technical-rules-replication/blob/80d315fc01ca02a4f172b798c7bdde851f5c129a/src/techrules/rules.py#L124-L136) | 374/23 | 395/107 | 296/118 | 167/51 | 180/77 |

10 万档 TRB 最低权益约 54,996，冲击行情最低约 69,629。两策略在两档演示及三组行情中均无非正权益。详情和 Studio 披露低权益、换手、满仓拒单与偏离目标的风险。

## 后续执行模型候选（本批均不计数）

* [Day Trade 1000](https://github.com/Essa-Shakeel/daytrade-1000/tree/4247bea31f610d79c70555debb0d96d08f40fa31/rules) 为 MIT。固定树有 95 个 b 开头规则文件，缺 039–041、056、060，73 个 daily、22 个 hourly。日频上限还含多标的、VIX、日历和集成规则。045 的连续收盘反转、073 的前日振幅和收盘位置、082 的周一回落周二交易可优先研究，决策只需此前市场数据和当日日历。[原引擎](https://github.com/Essa-Shakeel/daytrade-1000/blob/4247bea31f610d79c70555debb0d96d08f40fa31/engine.py#L76-L93)用开盘到收盘权重收益，需独立模拟双边竞价费用、权重归一、卖空限制和开盘缺失。还须审查预处理以当日高低筛选开盘价的影响。001 等先观察当日开盘再以同价成交有时点冲突，不能凭增加日内数据就视为可执行。小时规则须具备对应交易时段和小时线。
* [TrendLab](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/strategy.rs) 为 MIT，筛查时 1 星。35 个公开结构体含空策略、集成和近似变体。可先研究退出后冷却的 Supertrend 和振荡器共振。需要隔离的 Rust 原版参考，比较实际持仓反馈、预热、[次开及定量或动态仓位](https://github.com/trustdan/TrendLab/blob/3d94953885d97c1f568dffda38e32fe8aecac078/crates/trendlab-core/src/backtest.rs)、加仓、手续费和滑点。尚未验证可移植数。

## 验收

全新发布 16.42 秒，6 份独立完整账本，12 次 257、513 根截断，原版对照 3.02 秒，另核两档演示 6.24 秒。四槽双路 HTTP、Chromium、V2 验收 29.65 秒，冻结摘要为 `f46c7ead9837996261dcd197e3bf7fff80c617d3861f1a1171cf88ecaad2b0a9`。
另用 36.53 秒验证 1 万档 HTTP 与 V2。每档 V2 各 12 个场景，两档 HTTP 与 V2 的演示成交总数分别为 456、474。

## 复现

A 为上述固定版本的 adibhos/technical-rules-replication Git 目录，D 为临时目录。

```sh
python tools/import_daily48.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive b4f139f tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily48.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-057.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk48
```
