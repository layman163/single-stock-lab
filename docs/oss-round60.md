# 第 60 批 · Stock Daily 的三条单标的方向规则

从 3998e43 增加[分片 069](../tools/web/static/opensource-strategies-069.json)。新增三条在两个资金档均有成交。目录 929 条中，10 万演示有成交 770、无成交 107、排除 52。开源可运行 877 条，保守去重 874 组，距目标还差 126 组。另有 29 条原生策略。

## 筛选

按择时、交易规则、季节性、策略对照等 8 组关键词查找 MIT 项目，剔除本地缓存命中后得到 145 个不同项目名。其中 60 棵 Git 树用于静态筛选，未逐库验收。WalkForward 的大幅波动动量需要收盘前定时下单和日内平仓，横截面反转依赖其他资产。whitelight 合并跨资产信号和 VIX。street-smarts 的触发价和日内路径无法忠实映射。OpenFinStrat 的策略目录未发现可验证的运行入口。均未计入。

采用 [yudabitrends/stock-daily 的 MIT 版本](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/LICENSE)。筛查时 1 星，社区验证有限。适配器保留完整许可、作者及修改说明。分片记录原函数行号、许可、策略和报告模块 SHA-256。[上游调用](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/scripts/strategies.py#L410-L425) 对 SPY、QQQ 分别计算三个独立状态。未运行外部扫描器、网络、持仓或新闻入口。跳过依赖 QQQ、TQQQ 的多标的规则以及外部组合文件。

## 语义和独立性

按[原报告](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/scripts/report.py#L118-L129)的 signal 状态取值。action_today 在内部状态更新后计算，可能仍为 HOLD，不能代替方向。未就绪时平台空仓，内部按原逻辑累积状态。原函数没有股数、成本、经纪账户或权益曲线。只将 LONG 映射为多一股，FLAT 映射为空仓，按实际持仓提交差额，次开市价、单边 0.05%，无额外滑点。资金利用率极低，收益不可与上游或满仓策略直接比较。

- S1 在收盘低于 7 日均线且该线低于 20 日均线时退出。入场还要求 10 日正动量和上次退出后至少 7 根。均线交叉本身不足以决定调仓。第 26 根起内部判断，第 30 根首次可见。
- S2 综合均线排列、MACD 柱、200 日线、21 和 63 日动量、简单均值 RSI、布林下轨和对数波动率。5 分入场、退出后冷却 3 根。持有至少 3 根且当日分数非正即可退出，无需连续三天低分。另有空头排列加 RSI 条件和基于信号日收盘的亏损、获利退出，均在收盘判断。第 253 根起内部判断，第 260 根首次可见。
- S3 仅在月份变化的首根切换状态，分别测试 252 根前至 21 根前以及最近 21 根的两段收益。入场需两项同时达标，任一跌破独立退出线则离场，中间区域持有旧状态。区别于 StockForge 每日只判断前段正负和 Falsify 每 21 根采样单一收益。第 253 根起内部判断，第 260 根首次可见。

## 回放核对

在既有隔离器内仅加载固定源的函数定义和必要计算依赖。每个交易日都重新调用原函数，只传截至当天的历史。三条 × 三行情的 768、257、513 根及两档演示的 1005、257、513 根，合计 24492 次原函数调用。逐日比对流式状态，复核截断委托一致性。九份完整行情独立账本核对后共 190 笔成交，零拒单。下表为平台成交 / 拒单。

| 原定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [StockDaily_s1_trend_signal](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/scripts/strategies.py#L65-L131) | 44/0 | 44/0 | 19/0 | 39/0 | 43/0 |
| [StockDaily_s2_score_signal](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/scripts/strategies.py#L151-L266) | 56/0 | 56/0 | 25/0 | 27/0 | 31/0 |
| [StockDaily_s3_momentum_signal](https://github.com/yudabitrends/stock-daily/blob/a7d08b0cb0f7da3290d3510afe151a39bb4896f0/scripts/strategies.py#L272-L316) | 7/0 | 7/0 | 4/0 | 0/0 | 2/0 |

每档 107 笔成交、零拒单，S3 每档仅 7 笔，周期情景无成交。用户可见说明包含一股映射、低资金利用率、费用、信号口径及稀疏样本限制。

## 验收证据

冻结清单 SHA-256 为 `15ca5204502c4155d2e9e527f2b21a329631031c1ec81a9617d77de672e84d4d`。全新演示验证 3.5 秒，发布及前缀 28.9 秒，原函数及双档对账 50.6 秒。串行实测 82.9 秒，含临时 HTTPS 隔离 V2 42.0 秒、双档 Chromium 31.9 秒和 HTTP 9.0 秒。另两路验证 1 万 HTTP 及 V2 各用 45.2、32.0 秒，两档各 18 个 V2 场景。管理详情与 Studio 逐条显示风险说明。独立测试另核对入场预热、退出冷却、信号价退出和跨月状态。

云端核心 81 项、专项与历史回归 109 项通过。使用独立子进程回收器、两核亲和性和 Chromium 独占时段。正式验收回收 133 个后代进程，pids.current 采样 31813 至 31947，PID 1 已接管的僵尸进程数前后均为 31738。未操作这些进程。

## 复现

A 为上述固定版本的 yudabitrends/stock-daily Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily60.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 2
git archive 3998e43 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily60.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-069.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk60
```
