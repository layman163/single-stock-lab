# 第 57 批 · Trade Lab 的四种日线目标权重

基线 12b2d5d，新增[分片 066](../tools/web/static/opensource-strategies-066.json)。4 条新增规则在两个演示资金档都有成交。目录 922 条，10 万演示有成交 764、无成交 106、排除 52。可回测 870 条，合并旧别名后 867 组，距目标 133 组。另有原生 29 条。未改原有分片、历史报告、共享撮合、账户、权限或隔离配置。

## 选择和排除

本轮优先复用已缓存的 Git 对象。较新缓存中 109 条项目记录命中 Strategy 类名模式，较早缓存按事件方法、信号函数密度或显式 Backtrader 类筛出 91 条待查记录。两组都有测试、框架和重复记录，非逐库验收。另针对 README 查找执行入口，补查的 QuantCode-Bench 主要是任务与生成器，未计入。跳过依赖小时期货及 VIX 的 aleksander-backtest-engine、按每年 365 × 24 根计算的 fresh_strategy、ilahuerta 的跨资产和分钟杠杆止损实例。沿用前批已知的授权、参数及元类冲突排除结论。

本批仅采用缓存中 [Aleksandr Kovalko 的 trade-lab](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/LICENSE)，MIT，筛查记录 1 星，社区验证有限。目录记录固定提交、原类行号、各模块及许可 SHA-256，适配源码保留作者、修改说明和完整 MIT 通知。

- [年度固定组](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/backtest/yearly.py#L63-L73)中仅取 20 日均线高于 100 日均线且收盘高于 200 日均线时满仓、否则空仓的规则。现有 Huo_TripleMa 要求三均线严格排列且只按快线与中线退出，Sma3_Sma3 按快线与慢线退出。这里价格跌破长期均线也会单独清仓。排除普通双均线、单均线不同窗口、买入持有。
- [默认对照组](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/backtest/compare.py#L41-L66)中通道规则独立维护前 20、50、100 根收盘突破状态，再用 100 和 200 日均线过滤。价格均线规则计算当前收盘高于五条均线的比例，无额外趋势过滤。时间序列动量按 30、90、180、365 根正收益投票，再用 200 日均线过滤。三者使用相同的[波动率与调仓层](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/strategies/_trend_layers.py)，30 日样本标准差、365 年化、25% 目标波动、上限 100%，非进出场时权重变动至少 5 个百分点才更新。通道不启用可选 BTC 输入。零调仓阈值的通道变体不重复计入。

## 原版与平台的差异

[上游引擎](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/backtest/engine.py#L90-L149)输出向量仓位，无逐股委托、现金拒单或盘中保护单。按前一根目标乘收盘到收盘收益，按换手扣 0.1% 费和 0.05% 滑点。固定原版只在隔离器内加载必要模块。按原默认成本及 0.05% 费、零额外滑点两组独立运行，核对逐日仓位、收益、累计费用和滑点、每日权益。4 条 × 5 种输入 × 完整及 257、513 根截断 × 双费率，共 120 次。两组目标不依赖费用或账户。原始权重前缀逐项相等，逐日流式转换使用绝对容差 1e-10 和相对容差 1e-12，折算后股数须完全相同。

平台依既有目标权重口径，将每日收盘权益乘权重除收盘价向下取整，对实际持仓下差额市价单。按下一开盘、单边 0.05% 撮合，无额外滑点。拒单后按真实账户重算，未缩减目标以提高成交率。原加密日线改用单股输入，保留 365 年化，不能视作原市场收益。下表为平台成交数 / 拒单数。

| 原定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [TradeLab_RegimeSMACrossStrategy](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/strategies/regime_sma_cross.py#L9-L53) | 13/8 | 15/36 | 22/15 | 6/34 | 3/52 |
| [TradeLab_DonchianTrendEnsembleStrategy](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/strategies/donchian_trend.py#L92-L200) | 84/0 | 204/2 | 128/1 | 99/0 | 95/0 |
| [TradeLab_PriceMaRatioStrategy](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/strategies/pma_ratio.py#L41-L125) | 493/8 | 636/52 | 476/4 | 498/0 | 514/0 |
| [TradeLab_TimeSeriesMomentumStrategy](https://github.com/gistrec/trade-lab/blob/f7a29deb5b2aadc67a5acefaf7db271e68917c9e/src/trade_lab/strategies/tsmom.py#L48-L149) | 174/1 | 313/18 | 138/0 | 101/0 | 95/0 |

满仓均线规则在冲击情景只成交 3 笔、拒单 52 次，趋势探针最低权益约 73349。五票规则 10 万档换手频繁，成交 636 笔、拒单 52 次。逐条说明包括两档及三情景实测拒单、最低权益和执行偏离风险。

## 验收证据

[原版对照与独立账本](../tools/verify_daily57.py)使用[固定输入下的标准化委托](../tools/web/tests/batch57_orders.txt)。趋势、周期、冲击各 768 根，完整账本 12 份，平台截断 24 次，成交 2175、拒单 106。两档演示各 1005 根，1 万档成交 764、拒单 17，10 万档成交 1168、拒单 108。逐笔检查日期下标、数量、价格、费用和类型，另核对拒单数及每天权益。四条三情景成交方向签名互异，发布检查与已收录记录无碰撞。

冻结清单 SHA-256 为 `80fb397b4f07b4937ccf5ba8dbef7fa3c7fd4d6ebc39f71c07f03a50ec1cd8cb`。全新验证 3.5 秒，发布和前缀 26.2 秒，原版对照及两档账本 13.0 秒，四槽双路 HTTP、Chromium 和临时 HTTPS V2 隔离验证 41.5 秒（含两档浏览器）。另两路复核 1 万档 HTTP 和 V2 用时 38.6、40.8 秒。两个预算各 24 个 V2 场景。各段部分重叠。

云端核心 81 项、专项与历史回归 101 项通过。Chromium 逐条确认管理详情及 Studio 风险说明与目录一致，新建策略后清除原提示。

## 后续筛选线索

在前述 91 条缓存记录中，用信号函数和滞后一根的文本共同过滤得到 25 条线索，含本批及误命中。以下仅为静态线索，均未计入。

- [Altron](https://github.com/khalidnisar/Altron/blob/d5e18f3efcd308a5828587dee2720592aa598b84/src/altron/backtest/engine.py)需逐项核实波动率调整和成交成本是否反馈到权重。
- [alpha-engine](https://github.com/RintuRifle/alpha-engine/blob/830d8de487db43f16c37331e9bedc8664dd3d30d/src/backtester/engine.py)需核对实际日线事件、费率配置与持仓状态。
- [auric](https://github.com/TawonasheMAPAKO/auric/blob/9402effdf0a4677c275f8b76f704e494d3a336be/auric/backtest/engine.py)有独立保证金账户、价差及 ATR 滑点，不能直接套用本批映射。

## 同步主线后的复核

首轮验收后，在此功能分支合入主线 2f57cdb。用新的临时目录从该提交重建，生成的目录及 066 分片与首轮逐字节一致，重新计算的三行情委托与已提交文件相同。两次清单仅运行器摘要不同。同步后清单 SHA-256 为 `b1ce8c87d9b109e8132ebbd63a06133db241c2f1b7f90b02e5e7774db8af7e23`。演示验证 3.4 秒，发布及前缀 28.0 秒，原版和两档对照 14.0 秒，四槽三入口 39.4 秒。复现首轮应签出 995bcbc 并以 12b2d5d 为旧目录基线。

## 复现

A 为上述固定版本的 gistrec/trade-lab Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily57.py "$A" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 2f57cdb tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily57.py "$A" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-066.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk57
```
