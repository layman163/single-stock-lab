# 第 26 批 · Pine 动量订单与波动率目标

从 a4496b7 增加[分片 035](../tools/web/static/opensource-strategies-035.json) 五条。572 项中 453 条演示有成交、67 条无成交、52 条排除。520 条可回测，沿用历史三对合并统计为 517 组，其中 450 组演示有成交。距离 1000 组还差 483。结构和三行情方向迹线未发现新碰撞，这不证明所有可能行情下均不等价。

## 预筛与来源

复用早期清单排除已查项目。123 个 Pine 仓库中 65 个有下单代码匹配，共 336 文件。109 个有 Mozilla 与署名标记，标记本身不足以确认授权。静态许可与执行特征粗筛剩 25 个文件。本批仅采用核对过 MIT 的两个来源，均在适配源码保留原版权、授权全文、来源链接与修改说明，分片保存文件 SHA-256。未用 StockSharp 或任何 MPL 候选。

[Eterna Hybrid Exchange](https://github.com/EternaHybridExchange/tradingview-strategies/tree/882564096838e7a449d4666dd9f8771891b293ae/strategies/momentum) 的 [MIT](https://github.com/EternaHybridExchange/tradingview-strategies/blob/882564096838e7a449d4666dd9f8771891b293ae/LICENSE) 项目有 20 个下单文件。10 个趋势文件含特定佣金等约定，未移植。动量组中 Chaikin 在趋势样本出现同根多空冲突，未指定优先级。Williams 和 Awesome 存在不可达条件，组合信号冲突和两种枢轴策略的时点尚未证明。仅采用下表四条，均从空仓按权益 100% 开仓，持仓反向信号仅平仓。警报中的杠杆和数量不参与 Pine 策略订单，不发送警报。原初始资金 1000，未指定佣金。平台按信号收盘折整股，次开市价，可能因手续费和跳空拒单，空头不模拟借券。

另抽查 11 个研究及交易项目。[Swing 10000](https://github.com/Essa-Shakeel/swing-10000/tree/ee825bd78a0bf8fb3fa53a61d27bd40f15ae7cdf) 的 43 个入场族组合过滤和退出条件，存在收盘当日退出、外部序列和非对称成本，不能按组合数计入。即使另行支持这些约定，也应从 43 种入场逐一查重并验证完整交易逻辑。未修改撮合。

[Carlos del Río Tarque](https://github.com/carlosrtarque-arch/spy-volatility-targeting/tree/d3116ae320a240136b2c1be2f75d1ccb8dbd14a3) 的 [MIT](https://github.com/carlosrtarque-arch/spy-volatility-targeting/blob/d3116ae320a240136b2c1be2f75d1ccb8dbd14a3/LICENSE) 研究取 20 个简单收益的样本方差初始化，EWMA 衰减 0.94，按 252 日年化，15% 除以波动率并限制在零至一，预热期空仓。不使用前向估计。输入 Close 同作 Adj Close。上游按次开分数权重调整，初始 10000，成本 0.1%。平台移植目标权重，按收盘权益计算整股目标差，次开成交。五条均采用平台演示资金 100000 和 0.05% 费用，不能当作原软件收益。

## 实测

每格为成交笔数 / 拒单笔数。

| 规则 | 演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|
| CCI 双区间回归 |21/5|21/0|39/12|29/34|
| TSI 信号线及零轴 |11/10|10/7|34/3|18/3|
| MFI 极值背离 |0/0|15/7|24/55|14/15|
| 随机 RSI 双线 |21/6|31/3|39/20|37/16|
| EWMA 波动目标 |974/0|741/0|739/0|739/0|

隔离器内对 Pine 固定源码按白名单 AST 解析表达式，用独立 pandas 序列实现及订单分支检查对照，未运行 TradingView。研究项目直接运行固定 Python 的波动率、目标与次开回测函数，检查每根开盘目标等于前收盘权重。三行情分别核对 257、513、768 根原信号与逐根移植，权重绝对容差 1e-10。按平台约定独立生成整股委托，核对实际成交、拒单及逐日权益。首次演示 3.97 秒，全新隔离回放 45 次用时 34.72 秒，原版对照和 15 组账本 3.87 秒。

清单 2d14b68ea5138198e0c8b41487222757fee087b0c37303dbf3835f47e939a05d。四槽双路耗时 67.22 秒。HTTP 两路 15.52/10.80 秒，Chromium 51.28/37.19 秒，V2 67.22/46.86 秒。各路径均覆盖同一批五条、演示成交合计 1027 笔。浏览器每条两个预算，V2 共 30 个场景。

## 复现

A、B 分别指上述固定版本的 tradingview-strategies、spy-volatility-targeting Git 目录，D 指临时目录。

```sh
python tools/import_daily26.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive a4496b7 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily26.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-035.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
