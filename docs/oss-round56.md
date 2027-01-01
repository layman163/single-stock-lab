# 第 56 批 · 从固定笔记本单元和 Python 原类复核日线委托

从 94717dd 新建[分片 065](../tools/web/static/opensource-strategies-065.json)。新增 5 条，10 万演示均有成交。目录 918 条，演示有成交 760 条、无成交 106 条、排除 52 条。可回测 866 条，保留旧别名后保守计 863 组独立规则，距目标 137 组。另有原生 29 条。本次未改动历史分片、报告、账户、共用撮合、认证或隔离器。

## 来源与适用范围

四轮检索缓存 274 个不同仓库的固定树，127 棵有函数或事件文本命中。另从已有缓存寻找笔记本中实际交给 Cerebro 的类。树数和命中数均不代表可运行规则数。四个入选库的社区认可有限，星数为筛查时记录。表中链接指向固定提交和原始文件行，笔记本行号按原始 JSON 计算，单元从零开始。目录记录整个文件、许可证、所选单元文本或辅助配置的 SHA-256。MIT 通知随源码提供，Apache 作品保留署名、修改声明和[完整许可](licenses/Apache-2.0.txt)。

- [Amelia Dolinska · Apache-2.0](https://github.com/adolinska/Stock-market-analysis/blob/98d1883bcedd91c121f9a0217c1b217cd380cb1e/LICENSE)，1 星。TA 单元 23、26 分别由 24、27 调用，取逐股路径。前者在任一 RSI 极端按均线顺序双向开仓，中线或趋势反转退出。后者要求 MACD 顺序与 RSI 逆向极值同时成立，按 MACD 顺序反转退出。原佣金为零，每次一股，交易成本对频繁交易影响大，未模拟借券和强平。RSI 在单边窗口可能除零。
- [Vamshi Krishna Emmadi · Apache-2.0](https://github.com/vamshikrishna-1234/Algorithmic_Trading_Vamshi_Krishna/blob/25929ea25d3bdfa42e38a63a7d3ebdf4ddd92f62/LICENSE)，0 星。单元 10 的执行计数早于单元 9 注册。Sar_ichi 用 SAR 与简单均线交叉锁存，再根据 SAR 相对价格反向触发，未使用一目云。原佣金 0.01%，现金除收盘乘 85%，保留小数股。结束时发出的平仓委托无下一根可成交。周期样本 10 万按平台成本最低约 5060，末值 5113.49，原费率末值 5186.42。演示仅 8 笔，不能据此推断实盘表现。
- [Dimitar Stoymirov · MIT](https://github.com/Stoymirov/Raven_internship_task_2025/blob/20531dbdf8de073482cbc710235238634830cb4b/LICENSE)，0 星。单元 53 策略、34 执行器、77 日线数据、79 日线参数，跳过小时实例。20/50 日均线交叉加 20 日动量确认，股数受 ATR、动量超额、前期均量、权益峰值及回撤影响，保留小数股，原佣金为零。每档费率按自身现金与回撤重新计算。
- [CancerHenry / ytliu74 · MIT](https://github.com/ytliu74/Strategy_Optimizer/blob/8c5bcd68a9c021fd0d5a7a468718c76488a9cbcd/LICENSE)，2 星。采用[原优化入口](https://github.com/ytliu74/Strategy_Optimizer/blob/8c5bcd68a9c021fd0d5a7a468718c76488a9cbcd/Sculping_MACD/main.py)范围内的原类默认 13/26/9，未择优。金叉入场，按入场时所处零轴区间及当前区间决定等死叉或柱体缩短退出。原佣金为零，现金 90% 折算整股向下取整。发单更新状态，跳空拒单可能令状态偏离实际仓位。10 万演示原费率末值 76883.62，平台费率末值 73945.24。

全批按收盘计算、次开市价，无额外滑点。平台默认单边 0.05%，以同费率原版作平台对照，不主张复制原成本下的收益。小数股未必可实盘成交。

## 分流与验收

沿用 JLLNANA、trading-pipeline、Qbot 的排除决策。跳过 tiantianlaolao 当日涨跌幅参与开盘过滤、linusqzdeng 分钟期货、zenoftrading 保护单、ashwani 小时规则及外部状态输入。JLVanin 与 alteregocamila 的课程样本归属未确认。另排除 Dolinska 的 MacdStrategy，内部 ATR 数量及空头收益计算与实际一股委托不一致。不修正源逻辑后入库。

[导入器](../tools/import_daily56.py)静态定位唯一原类，校验单元类型及原始行。仅在隔离进程执行提取的类，跳过笔记本下载、展示和安装代码。[对照器](../tools/verify_daily56.py)关闭预加载与批算，5 条 × 5 组输入 × 2 档费率 × 完整及 257、513 根两截断，共 150 次原类回放。收盘捕获在途市价委托，发现多单或未支持状态即失败。逐日复核数量、现金、持仓、成交价、费用、拒单及权益。三组 768 根行情保留[原版委托](../tools/web/tests/batch56_orders.txt)，15 份独立账本，30 次平台截断，合计 1142 笔成交。下表各格为成交笔数 / 拒单数。

| 原始定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [Dolinska_MaRsiStrategy](https://github.com/adolinska/Stock-market-analysis/blob/98d1883bcedd91c121f9a0217c1b217cd380cb1e/TA.ipynb#L685-L718) | 445/0 | 445/0 | 430/0 | 258/0 | 172/0 |
| [Dolinska_MacdRsiStrategy](https://github.com/adolinska/Stock-market-analysis/blob/98d1883bcedd91c121f9a0217c1b217cd380cb1e/TA.ipynb#L800-L836) | 72/0 | 72/0 | 30/0 | 2/0 | 7/0 |
| [Emmadi_Sar_ichi](https://github.com/vamshikrishna-1234/Algorithmic_Trading_Vamshi_Krishna/blob/25929ea25d3bdfa42e38a63a7d3ebdf4ddd92f62/Backtesting_Quant_strategy_Vamshi.ipynb#L354-L438) | 8/0 | 8/0 | 9/0 | 39/0 | 27/0 |
| [RavenDaily_MomentumStrategyWithSMApositionSizing](https://github.com/Stoymirov/Raven_internship_task_2025/blob/20531dbdf8de073482cbc710235238634830cb4b/02.Momentum%20strategy.ipynb#L1389-L1452) | 10/0 | 10/0 | 7/0 | 29/0 | 15/0 |
| [LiuDaily_SculpingMACD](https://github.com/ytliu74/Strategy_Optimizer/blob/8c5bcd68a9c021fd0d5a7a468718c76488a9cbcd/MyStrategies.py#L176-L230) | 86/0 | 86/0 | 41/0 | 37/0 | 39/0 |

同名指标复核中，NexusDaily 的 RSI 超卖与均线多头同时成立才开多，反向两个条件同时成立才平仓。OptionsLab 以均线交叉为触发。Dolinska 的均线规则在两种极端均可开多和开空，平仓只需满足一个条件。Pine_FMZ_MacdRsi 要求价格、MACD 和 RSI 各自同向偏离 EMA，Dolinska 的 MACD 规则要求逆向 RSI 极值。五条三行情方向签名各异。

冻结清单 SHA-256 为 `d155cce3315fc880a6508ada85338013e3c4798056457009e61859d43d67a2e2`。新鲜演示验证 4.2 秒，发布与前缀 27.2 秒，原版及双预算对照 25.3 秒。四槽双路 HTTP、Chromium 与临时 HTTPS V2 隔离执行器用时 50.0 秒，含两档浏览器回放。另分两路复核 1 万档 HTTP 和 V2，用时 55.2、42.2 秒。两个预算各 5 条、每档 621 笔成交、零拒单，V2 各 30 个场景，ID 和版本均与清单匹配。各阶段部分重叠。

本地云端核心 81 项、目录及历批抽取回归 99 项通过。Chromium 逐条核对策略详情、Studio 与目录中的风险说明一致，切换新策略后旧提示消失。

## 复现

A、B、C、E 依次指向上述固定版本的 adolinska、vamshikrishna-1234、Stoymirov、ytliu74 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily56.py "$A" "$B" "$C" "$E" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive 94717dd tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily56.py "$A" "$B" "$C" "$E" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-065.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk56
```
