# 第 58 批 · 波动率过滤和调仓缓冲

从 f4892f7 增加[分片 067](../tools/web/static/opensource-strategies-067.json)。两条均在两档演示中有成交。目录 924 条，10 万演示有成交 766、无成交 106、排除 52。开源可回测 872 条，保守去重 869 组，距目标还差 131。另有原生 29 条。

## 筛查与边界

按许可文本、目标函数或策略函数及滞后一根共同出现筛出 225 条缓存记录。定向 README 查询得到 103 个不同项目名，补查两个列表共 28 条项目记录。清单有重叠和误报，未逐库验收。三条进入原版动态核对，保留两条。

- [Altron](https://github.com/khalidnisar/Altron/blob/d5e18f3efcd308a5828587dee2720592aa598b84/src/altron/strategies/builtins.py) 的会话 VWAP 每根日线重置，RSI 锁存与 QSP_rsi_reversion 近似。双向布林带等与现有规则未证明充分差异。
- [alpha-engine](https://github.com/RintuRifle/alpha-engine/blob/830d8de487db43f16c37331e9bedc8664dd3d30d/src/backtester/engine.py#L264-L284) 按执行日开盘价与资金算数量，还受流动性限制。auric 保证金及价差模型继续暂缓。[martex-quant](https://github.com/martex-dev/martex-quant/blob/415f89caed1f283baa30e4c9793b2a499557cd57/src/martex_quant/execution/simulated.py) 的研究假设数不能等同规则数，需先支持目标变化时的碎股委托、参与率滑点、费用和真实现金反馈。
- [QuantVol 波动率定仓](https://github.com/shreyescodes/vol-regime-backtester/blob/3fb481ccef36889db696cb0aed3d5f334bb4e231/src/quantvol/strategies/vol_target.py) 与 TGTBT_TrendVolTarget 同为收盘高于均线时按逆波动率定仓、封顶满仓。窗口、目标波动和收益定义变化不单计。已登记原文件摘要供后续拒收和变更复核。

## 原版与映射

两库筛选时各 1 星，社区验证有限。均保留 MIT 通知、固定修订、源码行号及文件摘要。只在既有隔离进程加载必要定义。

- [Shreyas 的 QuantVol](https://github.com/shreyescodes/vol-regime-backtester/blob/3fb481ccef36889db696cb0aed3d5f334bb4e231/LICENSE) 采用 [SPY 配置](https://github.com/shreyescodes/vol-regime-backtester/blob/3fb481ccef36889db696cb0aed3d5f334bb4e231/src/quantvol/assets/spy.yaml)。20 日均线高于 100 日且 20 日对数收益年化波动低于 20% 才满仓。均线关系不变时，波动进入高区也会退出，区别于上批的长均线价格过滤。原换手佣金 2 基点、滑点 3 基点。
- [Sujal6308 的 Nifty](https://github.com/Sujal6308/nifty-algo-reality-check/blob/50bf0d31c020e4d35dd939284dbb8ca234bb1f2e/LICENSE) 只取[实际调用](https://github.com/Sujal6308/nifty-algo-reality-check/blob/50bf0d31c020e4d35dd939284dbb8ca234bb1f2e/low_turnover_test.py#L297-L343)的单资产实现。12% 除以 20 日简单收益年化波动，最高满仓，零波动时空仓。相对上次保留权重变化不到 5 个百分点时继续沿用旧权重，到达 0 或 1 则立即更新。该路径依赖区别于固定一成档取整，也无趋势门槛。原换手费用 10 基点，闲置年息 6.5%。未取 VIX 及行业轮动。

原版均以 252 日年化，滞后一根权重计收盘间收益，无股数和委托。两规则 × 三行情及两档演示 × 完整与 257、513 根前缀 × 原成本及零成本共 60 次。零成本同时将闲置收益归零。核对原目标、滞后换手及每日权益。权重对截断和成本改变逐项相等。流式信号绝对容差 1e-10、相对 1e-12，映射股数完全相同。

平台将 ETF 或指数替换为单股，每日用收盘权益乘权重除收盘价向零取整，按实际持仓下差额单。次开市价、单边 0.05%，无额外滑点或现金利息。即使保留权重也可能调股。不能视为原版收益。下表为平台成交 / 拒单。

| 原定义 | 1 万演示 | 10 万演示 | 趋势 | 周期 | 冲击 |
|---|---:|---:|---:|---:|---:|
| [QuantVol_RegimeFilteredMovingAverageCrossover](https://github.com/shreyescodes/vol-regime-backtester/blob/3fb481ccef36889db696cb0aed3d5f334bb4e231/src/quantvol/strategies/ma_crossover.py#L12-L34) | 81/13 | 38/150 | 13/7 | 3/7 | 0/43 |
| [NiftyCash_run_vol_target](https://github.com/Sujal6308/nifty-algo-reality-check/blob/50bf0d31c020e4d35dd939284dbb8ca234bb1f2e/low_turnover_test.py#L153-L164) | 490/0 | 932/0 | 678/0 | 710/0 | 697/0 |

QuantVol 在冲击样本零成交、43 次拒单，10 万演示拒单超过成交。NiftyCash 在 10 万档成交 932 笔，三组探针最低权益约 64859，成本敏感。两条在详情和 Studio 列出五组成交、拒单、最低权益与执行差异。

## 验收

两条在三行情完整账本共 2101 笔成交、57 次拒单。对应每组 768 根及 257、513 根截断，另核对 1005 根演示两档。1 万档共 571 笔、13 次拒单，10 万档 970 笔、150 次拒单。原版和平台的账本分别核对，不把换手视为平台成交。

清单 SHA-256 为 `e08903e3bd1a8a0a8d892dea8e2a377ee343f22e48ba4f1db63df7e9f8d1fd05`。全新验证 2.0 秒，发布及前缀 17.3 秒，原版和双档账本 8.2 秒。首次双路及首次单路因线程不足未通过。云端用临时子进程回收器、单核亲和性及限制后台线程的 Chromium 重跑完整清单，未调整策略隔离或验收条件。串行 61.4 秒，含 HTTPS 隔离 V2 29.7 秒、双档 Chromium 24.2 秒、HTTP 7.5 秒。另两路核对 1 万 HTTP 和 V2 用时 24.1、20.9 秒。V2 每档 12 个场景。管理详情与 Studio 风险可见性逐条通过，核心测试 81 项、专项及历史回归 103 项通过。

## 复现

A、B 依次为上述固定版本的 shreyescodes/vol-regime-backtester 和 Sujal6308/nifty-algo-reality-check Git 仓库，D 为临时目录。使用本批提交及已配置隔离器的云端环境。

```sh
python tools/import_daily58.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive f4892f7 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily58.py "$A" "$B" "$D/proofs" --demo
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-067.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 1 --hub 1 --ui 1 --http 1
python tools/web/tests/verify_small_budget.py --manifest "$D/plan.json"
node tools/verify_strategy_hub.cjs --risk58
```
