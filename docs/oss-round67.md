# 第 67 批 · 1,000 条开源可回测记录

基线 ad968eab83923db7ef138e42386034510b69fcef。按真实上游入口计数，不按逻辑族去重。新增 18 条，其中 16 条在 10 万元演示成交，2 条仅在合成行情成交。合计 884 条演示成交、116 条演示无成交、52 条排除。当前 evaluation.catalog() 返回 31 条原生，另计。旧口径 29 条未包含主线 2f57cdb 新增的 Chandelier 和 KAMA。目录数字不表示 1,000 种不同的交易逻辑或 1,000 条盈利策略。

## 固定来源与执行边界

全部使用缓存中已有的 MIT 版本。每条保留作者、许可全文、源文件行号、文件与执行依赖的 SHA-256、修改说明。未复查星数。按固定文件中的类或函数匹配，按上游默认值重放，不额外生成参数版本。下表列出所有原始入口。四个输入目录按以下次序提供。

- A · [ClayDong / MingCe](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/LICENSE) 8 条。原引擎按收盘价加减 0.1% 滑点，佣金 0.03%，卖税 0.05%，买入用现金 30% 向下取 100 股整手。原版逐日信号、股数、成本、现金、市值、权益独立核对。平台按其下单股数次开回放，不重复扣原费用。1 万元演示均不足一手，10 万元的 Bollinger 和 MoneyFlowIndex 也无成交。没有移植 MACD，因少于 35 根时完全跳过，达到 35 根又从索引 26 回填，短前缀可能不同。VolatilityBreakout 的 4 倍样本标准差阈值没有纳入发布。
- B · [Enes Taha Ozsoy](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/LICENSE) 7 条。原版多头或空仓，前一日目标乘收盘收益，持仓变化扣 10 基点。另验零成本与 200 基点。
- C · [ludoonchart / QSP](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/LICENSE) 2 条替补。原版多空，预热缺失记空仓，前一日目标乘收盘收益，当日目标变化计费，默认零成本，另验 10 与 200 基点。
- D · [Viprasol Tech Private Limited](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/LICENSE) 1 条。使用 signals.py 中真实的 10/30 均线函数及原引擎，前权重收益，零成本与 5 基点对照。

B、C、D 原版为向量回测，无原生整股成交。平台按每日实际收盘权益乘原目标后折整股。全部次开市价，单边 0.05%，不模拟借券、强平或另加滑点。原收益不可直接比较。满仓目标容易拒单，实际持仓可能持续偏离。QSP 均线的 1 万元演示最低权益约 676 元。Viprasol 在 10 万元周期行情最低约 7,786 元。仅作研究。逐项风险在目录和 Studio 展示。

## 成交笔数 / 拒单次数

| 原始定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [MingCeFinal_MMACross](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L35-L64) | 0/0 | 40/0 | 17/0 | 39/0 | 31/0 |
| [MingCeFinal_MRSI](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L67-L104) | 0/0 | 11/0 | 7/0 | 20/0 | 10/0 |
| [MingCeFinal_MBollinger](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L143-L176) | 0/0 | 0/0 | 7/0 | 4/0 | 5/0 |
| [MingCeFinal_MMomentum](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L179-L206) | 0/0 | 20/0 | 11/0 | 39/0 | 23/0 |
| [MingCeFinal_MDualThrust](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L255-L292) | 0/0 | 90/0 | 45/0 | 46/0 | 51/0 |
| [MingCeFinal_MTurtle](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L295-L337) | 0/0 | 12/0 | 13/0 | 37/0 | 27/0 |
| [MingCeFinal_MParabolicSAR](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L1386-L1447) | 0/0 | 124/0 | 75/0 | 54/0 | 64/0 |
| [MingCeFinal_MMoneyFlowIndex](https://github.com/ClayDong/MingCe/blob/72663b33c477655b760a6c71446e9dc5856c9fcc/engine/qlib_vnpy_platform/core/strategies.py#L1450-L1510) | 0/0 | 0/0 | 14/0 | 41/0 | 13/0 |
| [OzsoyFinal_Egenerate_ema_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/ema.py#L4-L45) | 23/16 | 17/221 | 7/187 | 54/29 | 35/51 |
| [OzsoyFinal_Egenerate_macd_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/macd.py#L4-L70) | 102/25 | 100/219 | 45/229 | 29/229 | 38/214 |
| [OzsoyFinal_Egenerate_moving_average_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/moving_average.py#L4-L38) | 17/3 | 17/159 | 12/73 | 50/31 | 29/50 |
| [OzsoyFinal_Egenerate_momentum_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/momentum.py#L4-L31) | 28/8 | 15/137 | 10/24 | 47/36 | 37/62 |
| [OzsoyFinal_Egenerate_bollinger_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/bollinger.py#L4-L70) | 12/3 | 15/85 | 16/1 | 44/96 | 12/190 |
| [OzsoyFinal_Egenerate_donchian_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/donchian.py#L4-L59) | 12/3 | 15/148 | 12/76 | 20/27 | 14/24 |
| [OzsoyFinal_Egenerate_rsi_signals](https://github.com/enesozs/Quant-Strategy-Research-Platform/blob/eb73920f54009b55947ecd50c3912a823232fbeb/strategies/rsi.py#L4-L72) | 14/4 | 14/72 | 14/5 | 18/203 | 12/165 |
| [QSPFinal_Qma_crossover](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/trend.py#L26-L37) | 229/1 | 345/213 | 385/2 | 470/96 | 477/88 |
| [QSPFinal_Qmacd_trend](https://github.com/4realinsane300/quant-strategies-playbook/blob/eac8e05b11e05d162dc55dfb67da5ee932bef9bb/qsp/trend.py#L65-L75) | 443/21 | 511/405 | 339/361 | 387/291 | 389/350 |
| [ViprasolTargetsFinal_Vmoving_average_crossover](https://github.com/Viprasol-Tech/backtesting-python/blob/4f62d22c64978929913def8df14fb6208713358d/src/backtesting_python/signals.py#L19-L52) | 24/10 | 14/290 | 8/162 | 52/25 | 40/55 |

两档各 1,005 根，分别 904 / 94 和 1,360 / 1,949。三行情每条 768 根，合计 3,795 / 3,432。每条每行情再核前 257、513 根，共 54 份完整账本和 108 次截断。隔离原版用相同前缀检查。冻结文件 batch67_orders.txt 的 A 为原委托股数，B、C、D 为目标权重。逐笔成交、费用、拒单、空头天数和每日权益由独立账本对照完整回放。

## 复现

在核验提交的隔离云环境中，使用临时基线目录与独立验证输出。需要原有 Bubblewrap、seccomp、Python 回测依赖和 Chromium。浏览器独占运行。

```sh
set -e
T=$(mktemp -d)
git archive ad968ea tools/web/static | tar -x -C "$T"
root="$T/tools/web/static"
python tools/import_daily67.py "$A" "$B" "$C" "$D" "$T/batch"
python tools/validate_bulk_strategy_catalog.py validate "$T/batch/candidates.json" --results "$T/v.jsonl" --workers 2
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$T/v.jsonl" --proof-dir "$T/proofs" --workers 2
cmp "$root/opensource-strategies-076.json" tools/web/static/opensource-strategies-076.json
python tools/verify_daily67.py "$A" "$B" "$C" "$D" "$T/proofs" --demo
python tools/release_batch.py freeze "$T/plan.json" "$root/opensource-strategies-076.json" --inventory "$T/batch/inventory.json"
python tools/web/tests/verify_small_budget.py --manifest "$T/plan.json"
python tools/release_batch.py run "$T/plan.json" "$T/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
node tools/verify_strategy_hub.cjs --risk67
python -m unittest tools.web.tests.test_daily67
```
