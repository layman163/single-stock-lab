# 第 63 批 · 日线买卖事件和直接权重

基线 69cd987 的 890 条开源可回测记录增加 17 条至 907 条，离 1000 条还差 93 条。另有 29 条原生。按上游不同函数计数，允许与其他来源信号相似，未自行生成参数版本。保留旧分片、历史、认证和共享撮合。

## 接口与来源

[SignalSpec](../tools/daily_signal_adapter.py) 统一两类日线输出。9 个直接权重函数原样保留分数或方向，8 个买卖事件函数使用原持仓状态逐根更新。原来持仓时只处理退出，空仓时只处理进入，即使同时触发也不会在同一根反手。事件表示上游信号状态，不代表经纪成交反馈。流式公式只能使用已经到达的 OHLCV 和日期，编写者需声明所需能力，原始代码只在隔离参考进程运行。17 条复用 DailyTarget 的每日整股调仓，未新增撮合器。测试包括同时进出、分数权重、通道排除当前高低点和缺失能力错误。构建器面向受审的本地公式，不能自动判断未声明的数据依赖。

- [Devin Liang · MIT](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/LICENSE)，此前筛查时 1 星。新增 momentum_strategy。按原单股模拟器使用收盘兼作调整收盘、手工权重 1、默认禁杠杆，以前日权重乘收盘间收益。验证默认无成本和另加 0.1% 佣金及 0.2% 滑点。
- [ludoonchart · MIT](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/LICENSE)，此前筛查时 0 星，社区验证有限。原 library 和 more 两个文件有 28 个公开策略函数，已有 11 条，本批新增 16 条。余下 vol_target_trend 的 [infer_ppy](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/backtest/engine.py) 按整段是否含周末选择年化频率，追加周末可能改写过去目标，暂缓。原引擎以前日目标乘收盘间收益，按换手扣 10 基点费用和 5 基点滑点，同时核对零成本。
- 两个来源均按默认参数。原始目标与流式公式逐日对照，原收益及成本另外核验。原版没有平台等价的整股委托。平台按收盘实际权益取整股、次开市价、单边 0.05%、不另加滑点，不模拟借券及强平。满仓拒单可能使持仓持续偏离目标，不可将收益与原版直接比较。需要分钟、跨资产、事件回报驱动仓位、盘中保护价、特定滑点或保证金时不能套用该接口。

## 成交 / 拒单

| 固定入口 | 演示 1 万 | 演示 10 万 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [LiangTargets_Lmomentum](https://github.com/244196806qq/quant-research-platform/blob/19c49e186681201bd5efc6616d0bda997f9b904b/src/strategies.py#L68-L74) | 298/11 | 508/198 | 399/71 | 440/66 | 405/35 |
| [LudoonSignals_Qsma_trend](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L10-L13) | 16/4 | 18/114 | 17/19 | 45/44 | 39/48 |
| [LudoonSignals_Qdual_ma](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L16-L19) | 14/8 | 15/27 | 13/14 | 28/23 | 20/33 |
| [LudoonSignals_Qdonchian](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L22-L34) | 14/2 | 15/128 | 7/91 | 20/27 | 14/24 |
| [LudoonSignals_Qts_momentum](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L37-L39) | 17/5 | 20/12 | 12/15 | 37/65 | 22/43 |
| [LudoonSignals_Qrsi_reversion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L42-L58) | 15/3 | 16/83 | 15/2 | 18/195 | 12/172 |
| [LudoonSignals_Qbollinger_reversion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/library.py#L61-L76) | 12/3 | 15/85 | 17/3 | 39/145 | 12/231 |
| [LudoonSignals_Qbollinger_breakout](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L126-L130) | 20/15 | 15/231 | 12/177 | 50/83 | 17/169 |
| [LudoonSignals_Qema_cross](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L39-L42) | 23/16 | 17/221 | 7/187 | 54/29 | 35/51 |
| [LudoonSignals_Qmacd](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L45-L49) | 102/25 | 100/219 | 45/229 | 29/229 | 38/214 |
| [LudoonSignals_Qtriple_ma](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L52-L56) | 13/2 | 15/12 | 10/5 | 2/41 | 0/30 |
| [LudoonSignals_Qkeltner_breakout](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L118-L123) | 34/18 | 15/267 | 6/166 | 43/67 | 15/133 |
| [LudoonSignals_Qsupertrend](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L65-L88) | 48/24 | 24/273 | 6/178 | 56/76 | 27/60 |
| [LudoonSignals_Qadx_trend](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L91-L106) | 40/15 | 25/159 | 15/169 | 47/90 | 39/64 |
| [LudoonSignals_Qrsi2_dip](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L160-L164) | 81/14 | 40/133 | 12/23 | 13/25 | 0/12 |
| [LudoonSignals_Qstochastic_reversion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L167-L171) | 42/12 | 47/54 | 31/12 | 57/58 | 52/79 |
| [LudoonSignals_Qcci_reversion](https://github.com/4realinsane300/quant-backtest-strategies/blob/2b04fe4ebe33e971b1a8c79c54c0083927b2ff80/strategies/more.py#L174-L180) | 33/8 | 36/106 | 24/9 | 36/199 | 12/265 |

两档分别 822/185、941/2322，全部 17 条在两档有成交。三组 10 万探针合计 2421/4495。布林回归在两档演示最低权益约 2548 和 31215。Keltner 突破在 10 万演示仅 15 笔成交、267 次拒单。三均线及两日强弱在冲击情景仅有拒单。未为改善统计调整原仓位。每条的成交、拒单、低权益与执行差异均列在用户可见说明中。

## 验证

17 条隔离验证 16.544 秒；重新发布 134.372 秒；原版、独立账本与两档演示 65.054 秒。三组 768 根行情，各比对 257 和 513 两个前缀，51 份完整账本、102 份截断。两档演示各 1005 根。目标文件 SHA-256 为 `230c87a59ae3d96993748eb7e54253c7516a8ac573269ff6d1bc933450d5a53b`。冻结清单摘要 `f7fd0013911326d80ee827091c01199c745510c965bb1192053404c3327ada01`。

10 万档认证 HTTPS 拉取执行器 V2 229.428 秒，双档 Chromium 133.274 秒，10 万档 HTTP 25.018 秒。1 万档另跑 HTTP 和 V2 两路 151.299 和 135.008 秒。所有入口覆盖 17 个 ID，V2 每档每条六场景；浏览器始终单路。首次额外风险文字检查在第四条出现 HTTP 线程创建失败，峰值采样 31947 个任务，未测得实际硬上限。已保存本轮清单和分段收据。进一步限制 V8 仍失败。改用单标签页，先核对管理详情及原生无风险说明，再依次进入 Studio 逐字比对显示并检查新建后隐藏。17 条全部通过，采样峰值 31939。仅回收本轮测试后代。

## 仓库导入

[仓库工具](../tools/repository_intake/registry.py) 对固定 Git 对象执行静态注册表发现。只读取许可、受审模块和依赖，无需安装上游包或将仓库、行情、模型加入生产 Git。用下面两个命令重建候选，A、B 为上述两个仓库的固定 HEAD，D 是空的临时目录。

```sh
git archive 69cd987 tools/web/static | tar -x -C "$D"
python tools/repository_intake/registry.py build "$A" "$B" --base "$D/tools/web/static" --output "$D/intake"
```

生成的 repositories.json 逐项记录原函数、签名、行范围、版本、哈希、许可、已适配依赖及执行契约。两个注册表来源分别是 11 条和 28 条。原目录已有 18 条，待验 17 条。剩余 4 条包括年化频率前视风险、缺少组合指标配置、学习占位实现和买入持有基准。candidates.json 按 ID 与正式回测输入逐字段一致。对新目录重跑返回零条待验。仅注册且已审的本地适配器可以生成 pending，仍须完成下述所有验收。该工具本身不增加可运行记录，未测量人工节时。

其他同框架仓库可先用 scan 生成审查清单。以 spec.json 指定仓库、完整提交、已核对的 LICENSE 摘要及路径和注册表名。例如

```json
{
    "repository": "4realinsane300/quant-backtest-strategies",
    "commit": "2b04fe4ebe33e971b1a8c79c54c0083927b2ff80",
    "licenseSha256": "69cac9c2ef642afe94fbe2e10c32fe205faa02b818d39f4734f2d09ef1689d8a",
    "modules": {
        "strategies/library.py": "STRATEGIES",
        "strategies/more.py": "MORE"
    }
}
```

```sh
python tools/repository_intake/registry.py scan "$B" spec.json > "$D/review.json"
python tools/repository_intake/registry.py scan "$B" next-spec.json --before "$D/review.json" > "$D/next.json"
```

仅识别顶层字典直接引用的本地函数，动态工厂、别名、许可变更需人工核查。增量按函数 AST 给出新增、删除、变化；外部依赖、辅助函数、通知、默认成本和时点必须重新审核，不能据 AST 相同沿用旧验证。新仓库和新提交默认待审。下一批 QuantJourney 缓存已核实提交 7f130a9854e924caa6f179a5bedda97d03f85b27，W01、W21、W22、O01、O02 为 notebook。未执行、未计数。组合投影与依赖挂单、账户反馈的订单不能直接导入本批目标接口。

## 复现

A、B 依次为上述固定版本的 quant-research-platform、quant-backtest-strategies Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily63.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 2
git archive 69cd987 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 2
python tools/verify_daily63.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-072.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk63
```

线程受限时额外风险检查使用以下临时差异，不更改应用或已冻结的回测脚本。将下列补丁应用到临时副本并用同一 Node 模块路径执行 `node --v8-pool-size=1 /tmp/oneTab63.cjs --risk63`。

```diff
--- verify_strategy_hub.cjs
+++ oneTab63.cjs
@@ -99,3 +99,3 @@
       }
-      const studio = await p.context().newPage();
+      const studio = p, notices = new Map();
       for (const row of rows) {
@@ -116,2 +116,10 @@
         await p.click("#dismiss");
+        notices.set(row.id, shown);
+      }
+      await p.fill("#query", "native:w75");
+      await p.click(".item button");
+      await p.waitForSelector("#editor[open]");
+      assert.equal(await p.locator("#fields .oss-risk").count(), 0);
+      for (const row of rows) {
+        const shown = notices.get(row.id);
         await studio.goto(new URL("/studio?opensource=" + row.id, url).href);
@@ -133,6 +141,2 @@
       }
-      await p.fill("#query", "native:w75");
-      await p.click(".item button");
-      await p.waitForSelector("#editor[open]");
-      assert.equal(await p.locator("#fields .oss-risk").count(), 0);
       return;
```
