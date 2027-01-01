# 第 59 批 · 单股日线的两种形态状态

基线 dab0085，新增[分片 068](../tools/web/static/opensource-strategies-068.json)。926 条目录记录中，10 万演示有成交 767、无成交 107、排除 52。可运行 874 条，保守去重 871 组，距目标还差 129 组。另有 29 条原生策略。新增两条中只有一条在演示有成交。

## 环境和来源

云端 cgroup CPU 配额为 4 核，pids.max 为 max，pids.events 的 max 为 0。用户进程软上限 71955，内核 threads-max 为 143911。起始 pids.current 为 31815，PID 1 已接管的僵尸进程有 31736 个，不能从这些读数推断上批线程耗尽的确切上限。未操作 PID 1 或无关进程。

在独立测试进程内使用 Linux PR_SET_CHILD_SUBREAPER 和 wait 回收本次任务派生的孤儿进程，限制为两核亲和性，数值计算后台线程设为 1，Chromium 限制后台渲染并串行运行。先做第 58 批 Chromium 风险展示回归，回收 6 个子进程，采样 pids.current 31810 至 31940，前后 PID 1 僵尸数均为 31736。未修改策略隔离或生产服务。

复用上轮 225 条缓存记录按策略函数分组，另通过 8 组关键词筛出 174 个新项目名，定向查看 39 棵 Git 树。名称含策略不等同可执行交易规则，未逐库验收。FINSABER-market_impact 依赖滚动流动性与冲击费用反馈，nohavy 的突破持有规则默认 0.002 单位，均不能简化为整股次开。不再重扫已排除的 Altron、alpha-engine 和 auric。

采用 [Quant Research Contributors](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/LICENSE) 的 MIT 代码，筛选时 0 星，社区验证有限。源码和辅助文件摘要、原函数行号见分片，适配代码保留完整通知和修改说明。[原版调度](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/src/strategies/rules.py#L213-L240) 共 14 个入口。EMA、RSI、布林、通道、ATR、MACD、随机指标、一目、超级趋势、VWAP 和 CMF 均保守暂缓，未证明与历史同类规则存在充分结构差异。特别是一目与 Monagan_IchimokuCloudStrategy 的入场过滤和破云退出一致。机器学习入口按总长度切训练集并生成下一期标签，无法保证固定历史前缀。

## 两条保留规则

- 长影线只看影线相对实体的长度。下影至少两倍实体且上影短于实体时满仓，反向时空仓，不依赖阴阳或趋势。原版实体下限 1e-9。两档演示均无成交，只有三个合成探针成交，不能据此判断实盘适用性。
- 异色实体放大要求反色且本根实体严格大于前根的 1.2 倍，阳线转满仓、阴线转空仓。原名 engulfing，但不要求几何包含，允许跳空不重叠。区别于 MiniBT 的实体覆盖与均线过滤和 Ampy 的 TA-Lib 模式。两个规则均在无事件时保留上次目标。测试覆盖边界相等、反色跳空和状态保持。

[原版报告入口](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/src/analysis/global_report.py#L101-L110) 允许日线。按原版日线 365 年化、只做多、固定滑点、无资金费，直接在隔离器调用原始调度函数及[向量引擎](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/src/backtesting/engine.py#L54-L82)。信号延迟一根形成仓位并按换手扣 10 基点佣金和 2 基点滑点，仓位再滞后一根乘收盘间收益。另以零费用和零滑点对照。核对逐日仓位、净收益及权益。两条 × 三行情及两档演示 × 完整及 257、513 截断 × 两成本共 60 次原引擎执行。

原版输出权重，不给委托股数。平台将加密行情换为单股，收盘权益乘目标权重除收盘价向零取整，对实际仓位下差额单，次开市价、默认单边 0.05%，不另模拟滑点。实际持仓可持续偏离目标，收益不可等同。下表为平台成交 / 拒单。

| 原定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [QRDaily_hammer_pattern](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/src/strategies/rules.py#L499-L517) | 0/0 | 0/0 | 25/24 | 15/116 | 24/13 |
| [QRDaily_engulfing](https://github.com/0xh0551/Quant_research/blob/0218f55de06d24ce389a2fc1c2f9ff504d52dbee/src/strategies/rules.py#L520-L537) | 22/8 | 21/66 | 52/141 | 70/122 | 70/145 |

三行情 6 份完整独立账本共 256 笔成交、561 次拒单。长影线在冲击行情最低权益约 29921，异色实体最低约 57899，初始 10 万。目录逐条显示样本稀疏、低权益和拒单风险。未为提高成交率调整满仓目标。

## 实测验收

冻结清单 SHA-256 为 `4e113b22ec872c5daa36ab9c88cacc896cf14b40a3903ff951e80fd3470060a4`。全新验证 2.6 秒，发布及前缀 20.8 秒，原版及双档账本 11.1 秒。串行三入口 62.4 秒，其中 10 万临时 HTTPS 隔离 V2 27.8 秒、双档 Chromium 26.5 秒、10 万 HTTP 8.1 秒。另两路核对 1 万 HTTP 和 V2 用时 32.1、30.3 秒，每档各 12 个 V2 场景。管理详情和 Studio 逐条验证风险可见。浏览器运行期间另一个检查命令曾因进程资源不足自动重试，未影响正式验收。建议后续仍采用子进程回收器，浏览器独占测试时段。

正式发布验收及回归进程共回收 93 个后代进程，采样 pids.current 31811 至 31947，PID 1 僵尸数前后均为 31736。核心 81 项、专项及历史回归 105 项通过。未操作其他进程，既有僵尸进程仍在。

## 复现

A 为上述固定版本的 0xh0551/Quant_research Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily59.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 2
git archive dab0085 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily59.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-068.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk59
```
