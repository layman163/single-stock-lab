# 第 61 批 · Swing Agent 单股离线目标

从 85703d2 的 874 组独立规则新增 5 组，累计 879 组，距 1000 组还差 121。882 条开源可回测入口，另有 29 条原生。未修改共享撮合、历史分片、账户或认证。

## 来源筛选

16 组定向检索去除既有来源后有 51 个新项目，读取 42 棵 Git 树，按许可、单股输入、委托时点、目标定义与真实账户反馈检查。筛查时 RyanJHamby/stock-screener（82 星）依赖多股排名和基准，DoRmAmMu1997/My-Algo-Trading-Code（31 星）包含期权和模型输入，alfredang/algorithmic-trader-bot（5 星）存在 5 个百分点再平衡带及分数仓成本差异，本批均未采用。

选用 [zdh2292390/swing-agent](https://github.com/zdh2292390/swing-agent/tree/684a59c3ff937d2208959decdf0d21c3355a4d64)，筛查时 0 星，社区验证有限。Swing Agent authors 的 [MIT 许可](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/LICENSE) SHA-256 为 `a3dbe2e049a9f6707857d0d68034b0237d08710f4aedb34da011e50b17ee61ba`。每份适配代码保留完整声明，分片 070 记录源文件摘要、行号和依赖。排除横截面相对动量、主升浪排名及财报日历依赖。6 条单股候选中 High52Breakout 在两档演示和全部探针零成交，冻结清单标记排除。

## 执行契约与去重

沿用上游 [离线开关](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tests/conftest.py#L6) 和 [单股测试](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tests/test_reversal.py#L33)，无 SPY 时不启用大盘过滤。仅在隔离进程内去掉未用的配置、财报和股票池导入。保持原参数、五个名额只占一个，目标 0 或 20%，资金利用率有限。Wilder ATR14 日终判断先更新跟踪线再比较当日最低价，触发仅改变目标，不承诺盘中按保护价成交，同根退出后可再进。

- TrendPullback 要求双趋势确认及 RSI 上穿，失去长均线或 RSI 过热退出。
- Breakout 依据前 55 根收盘通道、均量放大和百日均线，前 20 根收盘下沿及 ATR 退出。与既有 SysStrat_donchian 的杠杆双向通道不同。
- OversoldBounce 在回撤叠加超卖后等次日收涨，固定两倍 ATR 和十根时限。
- BottomRecovery 等抬高的低点确认，再要求回撤、均线抬升和突破。
- DoubleBottom 需要低点配对和颈线突破。两种低点结构都等右侧五根数据到达后才能确认。

[原版引擎](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/backtest/engine.py#L104-L151) 次开调权，按相邻开盘收益计价，无股数。默认零佣金和按换手 2 基点滑点。最后一根缺后续开盘，未平仓交易表在倒数第二根收盘估值。平台收盘按实际权益取目标整股差，次开市价，单边 0.05%，无额外滑点，末根收盘估值。维持权重也可能发生调仓，笔数含再平衡，费用和收益不可直接比较。

## 实测成交 / 拒单

| 原类定位 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [SwingOffline_TrendPullback](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/strategies/swing.py#L213-L251) | 20/0 | 42/0 | 17/0 | 0/0 | 2/0 |
| [SwingOffline_Breakout](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/strategies/swing.py#L255-L287) | 0/0 | 0/0 | 61/0 | 35/0 | 40/0 |
| [SwingOffline_OversoldBounce](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/strategies/reversal.py#L18-L67) | 117/0 | 237/0 | 216/0 | 206/0 | 204/0 |
| [SwingOffline_BottomRecovery](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/strategies/reversal.py#L71-L136) | 102/0 | 255/0 | 71/0 | 88/0 | 81/0 |
| [SwingOffline_DoubleBottom](https://github.com/zdh2292390/swing-agent/blob/684a59c3ff937d2208959decdf0d21c3355a4d64/tradebot/strategies/reversal.py#L202-L258) | 0/0 | 0/0 | 9/0 | 23/0 | 15/0 |

两档演示分别 239 和 534 笔，各有 3 条成交，Breakout、DoubleBottom 仅探针成交。三行情共 1068 笔。上述样本无拒单，OversoldBounce 在趋势探针最低权益约 74865（初始 10 万）。各条的低点、稀疏或高换手风险、成本差异在管理详情和 Studio 均核对原文。目录累计 773 条演示有成交、109 条无成交、52 条排除。

## 检查记录

- 两次独立构建核对代码、参数与演示计数。正式隔离验证 5.764 秒，新鲜发布 46.086 秒。趋势、周期、冲击各 768 根及 257、513 两个前缀，45 次平台回放，15 份完整独立账本与前缀逐项核对。三行情方向签名去重。两档演示各 1005 根。
- 原版与独立对照 24.010 秒。Bubblewrap 和 seccomp 下执行固定源码，5 条 × 5 份输入 × 3 种长度 × 默认及零滑点 = 150 次原版执行。逐日核对目标、持仓权重、换手、收益、权益和交易表时价，验证成本不影响目标；按平台资金、股数和费用独立生成整股委托，核对两截断及平台成交权益。三行情委托文件 SHA-256 为 `2eb413e0912bfb210620461c19594cfac429f1f3dc64fbfc9891bd19ca7302b4`。
- 冻结清单摘要 `4ce033bdd746fc77ecd2f80ba950009bcf8b62796653c4acbfcb310096052093`。10 万档认证 HTTPS 拉取工作进程 V2 每条 6 场景共 63.235 秒，双档 Chromium 串行 45.960 秒，10 万档 HTTP 11.435 秒。1 万档 HTTP 和 V2 按同一清单分两路补验，各 60.0、46.1 秒，版本、ID、场景与成交总数一致。
- 额外页面风险验收首轮三条后，回环 HTTP 服务创建线程失败，整段采样任务数 31815–31945。已留存冻结清单和分段收据于临时云环境。以单核、UV_THREADPOOL_SIZE=1、Node --v8-pool-size=1 独占串行复验，五条双页面逐字通过，采样 31816–31937。子进程回收器只等待本轮后代。容器 pids.max 显示 max，未测得实际硬上限。未操作 PID 1 或其他任务。

## 复现

A 为上述固定版本的 zdh2292390/swing-agent Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily61.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 2
git archive 85703d2 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily61.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-070.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk61
```
