# 第 29 批 · 三个研究库的日线方向

从 c019523 增加[分片 038](../tools/web/static/opensource-strategies-038.json) 五条。591 项中 472 条演示有成交、67 条无成交、52 条排除。539 条可回测，沿用历史三对合并统计为 536 组，其中 469 组演示成交。距 1000 组还差 464。源码、相关模块、许可的 SHA-256 见分片，每个适配器内含原 MIT 全文、署名、来源及修改说明。

## 筛选与执行边界

复用上一轮缓存的四个固定项目。另查看 premtej007、yeshigurmey 和 EvanCarnright 三库的仓位接口，主要为买入持有、均线、简单动量或滚动标准分策略，不把窗口和阈值变体计入。

- [xozai 的 quant_app](https://github.com/xozai/quant_app/tree/6d7296b03304d607889858bba73a549a3612cd0a/strategies) 采用 [MIT](https://github.com/xozai/quant_app/blob/6d7296b03304d607889858bba73a549a3612cd0a/LICENSE)。取跳空趋势、默认开启周线确认的通道、单标的 SPY 因子函数。无外部市场状态输入。通道按自然周日标记，将周高点前向对齐到交易日后再滞后一根，交易周首日不能提前读取刚结束一周的阈值。缺整周时重建有效窗口。前两条的 ATR 退出均按收盘与前收减前日 ATR 倍数严格比较。原函数附带的止损价和目标价不传入[向量引擎](https://github.com/xozai/quant_app/blob/6d7296b03304d607889858bba73a549a3612cd0a/engine/backtest.py#L39-L59)，没有将保护单改成收盘退出。只取独立信号，不取开盘区间、日内剥头皮、跨股轮动或前向标记模型。原引擎对方向滞后一根计算收盘收益，换仓扣佣金 0.05% 和滑点 0.1%。隔离运行原引擎，对原费率、零费用和 2% 佣金加 0.3% 滑点逐日核对方向及扣费收益。原报告在期末补记的平仓不属于信号。
- [quantbirrd 的 stratpy](https://github.com/quantbirrd/stratpy/blob/d83f6e8749855662b85c3e9a34bdf4f5c16d4275/src/stratpy/strategies.py) 采用 [MIT](https://github.com/quantbirrd/stratpy/blob/d83f6e8749855662b85c3e9a34bdf4f5c16d4275/LICENSE)。取严格突破两轨后持续持有直至反向的多空规则，区别于回归、中线离场、仅做多或逐日累积订单。跳过均线及常见 RSI 变体。运行原策略、指标、输入验证和 runstrat 的两条收益计算语句，不运行绘图和绩效显示。原版无费用输入，原收盘收益与前一方向相乘，核对计算前后方向未变。
- [bredy00 的 falsify](https://github.com/bredy00/falsify/blob/6143820fb9a3e7c44c3fd87c5d44cad68c6cf527/falsify/strategies/momentum.py) 采用 [MIT](https://github.com/bredy00/falsify/blob/6143820fb9a3e7c44c3fd87c5d44cad68c6cf527/LICENSE)。保留默认 252 根回看、额外一根决策延迟、从序号 253（起点 0）开始每 21 根重采样。非每日调仓，也不叠加可选缩放层。原版默认次开、开盘间收益，信号至收益滞后两根，首个有效收益锚点不收费用。运行原 Bars、策略及向量计算至 Result，省去外部试验登记。分别核对零、5、200 基点佣金下的权重、换手和成本。跳过滚动标准分近似重复、空白和基线策略。
- [Amir Bredy 的 quantsense](https://github.com/Metbcy/quantsense/blob/f6a48c6a1375a23b92136df541045677fc1dee82/backend/engine/backtest.py) 有 [MIT](https://github.com/Metbcy/quantsense/blob/f6a48c6a1375a23b92136df541045677fc1dee82/LICENSE)。引擎按权益 95% 计算仓位，含默认 1 基点成交滑点及可选盘中保护单。目标股数受成交路径影响，未计入。

## 标准化研究回放

仅映射方向。quant_app 为零或一股，另两库为空一股、零或多一股，直接反手差额两股。次日开盘执行，每边 0.05%，不复制上游复利、借券、强平或原成本，不能将收益直接比较。策略管理与 Studio 逐条显示差异和拒单风险。

| 原函数或类 | 方向规则 | 演示 | 趋势 | 周期 | 冲击 |
|---|---|---:|---:|---:|---:|
| trend_join | 跳空、前高、均线与量价确认，1 倍 ATR 收盘退出 |45|12|8|4|
| donchian | 日周两重突破，2 倍 ATR 收盘退出 |1|1|1|6|
| spy_factor_signal | 长短动量差超过其 63 日中位数，延后一日 |18|11|46|30|
| BollingerBreakout | 样本标准差双轨突破锁存 |12|9|31|20|
| TimeSeriesMomentum | 固定 21 根持有期的年度动量方向 |9|6|5|3|

表中为成交笔数。双通道在演示、趋势、周期中均只有一笔成交，没有完整往返，不能据此判断绩效。初验 4.22 秒，全新隔离发布及 45 次回放 31.76 秒。原版复核及 15 份独立账本 3.79 秒。三行情分别按 257、513、768 根重算原版与逐根实现，校验方向、整股差额、成交、拒单、空头天数及逐日权益。未发现结构或三行情联合方向迹线碰撞，有限样本不能证明所有行情下均不等价。

初始资金 100000 时演示共 85 笔成交，15 组合成场景合计 193 笔成交。均无拒单或负权益。双路四槽总计 51.16 秒，HTTP 11.17/9.94 秒，Chromium 39.61/32.44 秒，V2 51.15/40.38 秒。清单 1ea3ed013ef62213d3711d81f54123db45b2e2f588c50f961cb0af669d9f14d3。每入口演示合计均为 85 笔，浏览器逐条双预算、V2 共 30 个场景。另逐条打开 5 个策略管理详情和 5 个 Studio 页面，核对成本差异和风险说明全文。

## 复现

A、B、C 分别指上述固定版本的 quant_app、stratpy、falsify Git 目录，D 指临时目录。

```sh
python tools/import_daily29.py "$A" "$B" "$C" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive c019523 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily29.py "$A" "$B" "$C" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-038.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
node tools/verify_strategy_hub.cjs --risk29
```
