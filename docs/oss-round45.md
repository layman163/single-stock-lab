# 第 45 批 · Backtest-lab 独立目标接口

基于 e8a6992，新增[分片 054](../tools/web/static/opensource-strategies-054.json)。9 条规则，合计 791 条可运行、788 组保守独立。10 万演示 691 条有成交、100 条无成交，另有 52 条排除。既有分片、历史报告和共用撮合保持不变。

## 来源选择

本轮按竞赛、复现和单股框架筛查 58 棵新 Git 树，30 棵命中 117 条函数记录。第二轮针对向量化持仓和交易成本取 19 棵，18 棵进入检查，11 棵命中 76 条函数记录。这些数字含辅助函数。Ante77 的比赛通道策略需要 15 秒数据、逐笔确认和止损；IrieTrade 使用跟踪止损及组合风险限制；dac_ai_farm 的随机参数模板没有唯一默认规则。均未计入。

回到[第 39 批](oss-round39.md)暂缓的 [mangalvinayak13-vin/Backtest-lab](https://github.com/mangalvinayak13-vin/Backtest-lab/tree/4c60b846914cbfd0932e47b39f493636c8f58116)，原筛查记录为 0 星，社区验证有限。[MIT](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/LICENSE) 作者 mangalvinayak13-vin，保留完整许可、修改说明、原类行号、源码和依赖文件摘要。仅选择可独立生成目标的 [VectorStrategy](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/vectorstrategy.py)。不使用原仓库外部信号、多股、依赖成交的止损、组合及参数搜索。与已有累计 RSI、双七、Connors 回归近似的规则未再引入。12 条进入原版隔离探针。BollingerSqueeze、VolumeBreakout、MFIReversion 两档演示均无成交，三行情成交合计分别仅 2、2、4 笔，暂缓。

## 两份账本的边界

* 上游 [runVector](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/vectordriver.py#L14-L52) 先计算目标，再运行账户。目标函数仅接收行情和预热起点。隔离器内直接加载固定源码；以只含 frame、first、last 的容器代替外部行情读取和窗口构造，按原完整历史窗口从 max(warmupBars−1, 0) 开始，之前无仓位。已结束月份规则不使用本月末价。完整目标及 257、513 根截断分别比对逐日增量实现。波动中位数规则需 272 根，257 根截断全为预热，不运行空窗口账户。
* 原版分别用 1 万和 10 万默认配置以及 10 万零费率零滑点对照，独立按次开权益和开盘价向下取整，买入受可付股数限制。默认佣金 0.1%，不利滑点 0.05%。验证每日在用目标、现金、持仓、权益、成交日、股数、价格、费用及跳过订单。仅目标变化时交易，费用与成交不反馈到策略。
* 平台移植目标权重和委托时点。收盘权益定整股，次日开盘市价，单边 0.05%，不模拟额外滑点。股数、成交和收益与原账户不同。拒单后目标不变不重试，实际持仓可能长期偏离目标。另以独立平台账本比较逐日权益、完整成交及拒单。ElderRay 检查负偏离收窄与均线斜率，区别于历史高低价区间判定。一目云在任一入场条件失效即撤回目标，与 Monagan 跌破云底才退出不同。四均线表决即时重算，四通道则各自锁存，使用半窗低点退出。
* [近似拒收清单](../tools/near_duplicates.json)新增 Liang 的 atr_strategy 和 annual_std_strategy。支持带下划线的原函数名和旧适配器别名，同哈希拒收、变动或缺失哈希转人工复核，不影响同一文件中的其他函数。

## 实测成交与拒单

| 原类 | 1万演示成交/拒单 | 10万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [LabTargets_BVolatilityTarget](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/exposure.py#L14-L41) | 138/0 | 138/0 | 173/1 | 171/1 | 124/0 |
| [LabTargets_BVolatilityFilter](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/exposure.py#L46-L70) | 67/24 | 24/46 | 6/20 | 8/22 | 12/7 |
| [LabTargets_BATRSizing](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/exposure.py#L75-L101) | 609/0 | 768/0 | 514/0 | 534/0 | 527/0 |
| [LabTargets_BTrendEnsemble](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/trendrules.py#L83-L106) | 59/2 | 57/4 | 48/5 | 80/7 | 74/8 |
| [LabTargets_BBreakoutEnsemble](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/extras.py#L217-L245) | 37/0 | 33/4 | 23/0 | 40/0 | 27/0 |
| [LabTargets_BElderRay](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/extras.py#L307-L330) | 46/16 | 12/33 | 0/14 | 10/18 | 4/32 |
| [LabTargets_BFaberTiming](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/extras.py#L79-L106) | 7/1 | 3/3 | 3/3 | 0/3 | 0/4 |
| [LabTargets_BStochasticReversion](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/reversion.py#L157-L193) | 11/0 | 3/4 | 8/1 | 6/17 | 0/14 |
| [LabTargets_BIchimokuCloud](https://github.com/mangalvinayak13-vin/Backtest-lab/blob/4c60b846914cbfd0932e47b39f493636c8f58116/src/backtestlab/trendrules.py#L204-L237) | 10/2 | 0/7 | 2/7 | 8/13 | 4/12 |

两档演示成交/拒单合计 984/45、1038/101，三组探针合计 2406/209。10 万演示中一目云没有成交，1 万演示则有 10 笔。低位双慢线交叉在 1 万演示最低权益约 1998 元。波动中位数过滤在 10 万演示只有 24 笔成交却拒单 46 次。所有用户提示保留原成本差异与实际样本限制。

## 验收

发布验证 10.6 秒，新鲜重放和 27 次完整、54 次截断核对 71.8 秒，原版与独立账本对照 18.2 秒。四槽冻结验证清单摘要 `48fbfafade3b8448aa3bc6e8d9feb8efc705f721c1f5ed654ffb5dbc95f85545`。HTTP、Chromium、V2 各两路，耗时 133.105 秒，每个入口覆盖 9 个 ID，10 万演示均汇总 1038 笔。Chromium 两档资金，V2 每条 6 个场景。风险提示另在策略管理详情与 Studio 逐条比对。

## 复现

A 指上述固定版本的 mangalvinayak13-vin/Backtest-lab Git 目录，D 指临时目录。

```sh
python tools/import_daily45.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive e8a6992 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily45.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-054.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk45
```
