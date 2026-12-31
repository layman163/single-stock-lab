# 第 25 批 · 每日持仓方向与开盘反手

基于 a170c67 增加[分片 034](../tools/web/static/opensource-strategies-034.json) 四条。开源目录 567 项，449 条演示有成交、66 条演示无成交，52 条排除。共 515 条可回测，沿用历史三对合并计 512 组，其中 446 组演示成交。距离 1000 组还差 488。未接入研究撮合，未修改历史条目或默认权限。

## 来源和执行边界

[Samson Lam 的研究代码](https://github.com/Softpandaa/technical-analysis-backtest/tree/304191d9902ab6d7ced8fe2028cd4d661dc8531d) 使用 [MIT](https://github.com/Softpandaa/technical-analysis-backtest/blob/304191d9902ab6d7ced8fe2028cd4d661dc8531d/LICENSE)。四个入口中选择三个直接输出每日多空持仓的函数。EMA 入口从已完成交易重建持仓，有期末结算依赖，不移植。隔离器从固定 notebook 仅取三个函数定义，运行原策略、指标和交易表逻辑，省去联网行情模块。逐根核对的是每日持仓序列。输入的 Close 同时用作原 Adj Close，未重新构造复权因子，原最高、最低和成交量取相同输入。

沿用方向适配，将 +1、0、−1 映射成多一股、空仓、空一股。上游日收益按昨日方向乘今日收益，另按收盘全仓整股生成零费用交易表，末日统计结算。工作台按方向差在次开成交，反向两股。没有复刻上游资金复利或末日统计清仓。跟踪线仅在收盘比较，原版没有盘中保护委托。

[Constverum 的 Quantdom 示例](https://github.com/constverum/Quantdom/blob/e05304006d3805f941d5f1033135730287b447e6/examples/simple_strategies.py) 使用 [Apache-2.0](licenses/Apache-2.0.txt)。隔离器运行原 init 和 handle，给 Order 提供记录委托的接口，核对每笔时间、价格、方向、数量。反手时原顺序先平 100 股，再开 100 股，手续费按两笔计算。原软件在[汇总报表](https://github.com/constverum/Quantdom/blob/e05304006d3805f941d5f1033135730287b447e6/quantdom/lib/portfolio.py#L167)将未平仓位按最后开盘价结算，策略类本身没有该指令。平台保留实际末仓，按收盘估值。没有启动上游 GUI 或优化器。

四条均使用平台初始 100000、单边 0.05% 的演示口径，未模拟借券成本、可借量或上游收益。每条保留原作者、许可、修改说明、固定链接和源文件摘要。原版代码仅在 Bubblewrap 和 seccomp 下运行。

|规则|状态和触发|演示|趋势|周期|冲击|
|---|---|---:|---:|---:|---:|
|DailyTA_macd_rule|柱符号严格跨零，跟踪距离为历次日收益均值绝对值加样本标准差，逐日收紧|178|78|77|77|
|DailyTA_bollinger_rule|外轨越界后持续等待回穿内轨，中轨交叉退出，双侧独立记忆|27|25|73|55|
|DailyTA_confirmation_rule|Cutler RSI、累计量价、方向强度与 MACD 柱变化和日涨跌一致，量价或强度转向退出|138|54|41|61|
|Quantdom_ThreeBarStrategy|连续三根收高于开盘做多，连续三根收盘不高于开盘做空，触发即重置计数|299|73|87|119|

演示成交合计 642 次，三类合成行情合计 820 次，均零拒单。三行情各 768 根，另分别截到 257 和 513，独立验证目标、成交与权益。保存原版推导的有符号净委托，反手两笔按同价同比例费拆回逐笔核验。结构指纹和三类行情的实际成交日期及方向均通过去重。有限轨迹不能证明所有可能行情都不同。

## 发现与受阻范围

查询优先排除历史搜索缓存，再按源码路径和执行约定抽样。89 份 Git 树中 77 份标注 MIT、12 份标注 Apache-2.0，含再次出现的旧库及框架，不能当作 89 个新增来源。两套最终来源合计核查 5 个明确入口，采用 4 个。以下仅为已查看样本的上限，不外推到未读代码。

- [Vaibhav](https://github.com/Vaibhav/Quantopian-Algos/tree/0a75e33cbfe7e93bc8427c78ced39dccbc18b689) 三份 Quantopian 示例涉及多股分配或开盘后定时任务。[aaronjolson](https://github.com/aaronjolson/Quantopian-Algorithms/tree/d52ca737e7d3c2d9f07a768f4f3e59554f43dabb) 四份以双均线、杠杆或对冲为主。只扩展定时调度不能解决多股和重复，当前可直接追加 0。
- Julia [Orcus](https://github.com/Sequenzer/Orcus.jl/tree/a96d93ff8dad694917126b4b21bdfc2cc5d3bb56/examples) 动量波动预算依赖十股排序，PCA 残差依赖三股联动。多标的同步和组合账户最多解锁这 2 例的复核。[Lucky](https://github.com/oliviermilla/Lucky.jl/tree/7ee54ff5894ffc82705d2b3e4ab9a1a4cadfd420/examples) 的金叉示例不另计。
- [R 系统交易研究](https://github.com/Pierristil/systematic-trading-2005-2025/blob/970ca1dfc4b39f8753a1ed3b7fda5a2bcd95225f/systematic_trading_strategy.R#L570) 需要大盘收益与 VIX，且用全样本波动分位数。[慢动量与快反转](https://github.com/kieranjwood/slow-momentum-fast-reversion/blob/b22006066c274cd5953446baf24b99a2726068e4/src/classical_strategies.py) 对波动序列向后填充，复合信号还有跨序列汇总。不能以改写预热、删除过滤器或补充数据源直接计数。

## 验证

初验 3.94 秒，全新发布 35.46 秒，源函数与 12 份账本核验 5.04 秒，24 次截断回放通过。核心 81 项和专项 14 项通过。

清单 939735632eff14ebfb6e0170d98a5eaf3e62b4ccfb6ee5db19115dd4692d2fdd。共享四槽双路总计 53.38 秒，HTTP 12.15/15.63 秒，Chromium 37.75/35.98 秒，V2 47.35/51.84 秒。三条路径均确认全部 4 条及 642 笔演示成交。浏览器逐条双预算，V2 共 24 个场景。

## 复现

A、B 分别指上述固定版本的 technical-analysis-backtest、Quantdom Git 目录，D 指临时目录。

```sh
python tools/import_daily25.py "$A" "$B" "$D/candidates" --inventory "$D/inventory"
python tools/validate_bulk_strategy_catalog.py validate "$D/candidates" --results "$D/v.jsonl" --workers 3
git archive a170c67 tools/web/static | tar -x -C "$D"
root="$D/tools/web/static"
python - "$root/opensource-strategies.json" <<'PY'
import json, sys, pathlib
path = pathlib.Path(sys.argv[1])
base = json.loads(path.read_bytes())
base["sources"] = json.loads(pathlib.Path("tools/web/static/opensource-strategies.json").read_bytes())["sources"]
path.write_text(json.dumps(base, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
PY
python tools/validate_bulk_strategy_catalog.py publish --root "$root" --results "$D/v.jsonl" --proof-dir "$D/proofs" --workers 3
python tools/verify_daily25.py "$A" "$B" "$D/proofs"
python tools/release_batch.py freeze "$D/plan.json" "$root/opensource-strategies-034.json" --inventory "$D/inventory"
python tools/release_batch.py run "$D/plan.json" "$D/receipt.json" --workers 4 --hub 2 --ui 2 --http 2
```
