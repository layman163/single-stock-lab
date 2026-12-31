# Studio 成交记录修复与兼容性

基线为 [8964a80](https://github.com/layman163/single-stock-lab/commit/8964a8029c0ba08a5c231f03f6b5f370726835ce)。本次唯一运行时代码改动在 [Studio 分析器](../tools/web/studio_worker.py) 的订单通知回调。无数据迁移。第 38 批暂缓的四条仍未入库。

## 一笔反手单为何同时有成交和拒单

回测器在前收盘做资金预检。下一开盘跳高时，先买入平掉空头，剩余现金可能不足以开多。Backtrader 1.9.78.123 此时发出 Partial，再发 Margin。原分析器只记录 Completed，遗漏平空，但平空和费用已经进入账户。新版逐个读取每条通知独有的 executed.iterpending()，保留方向、实际数量、成交日期、价格、费用和订单类型。后续 Margin 继续计一次拒单，不重复记累计成交。正常一笔同时平仓和反手的完整成交仍记一笔。输出沿用五列成交及汇总拒单数，没有新增逐单拒绝原因或关联 ID。成交与拒单不能相加推算委托总数。

初资 1,000，单边 0.05%，100 卖空 5 股后现金 1,499.75，收盘权益 999.75。随后请求买入 14 股。

| 开盘及条件 | 实际第二笔 | 第二笔费用 | 拒单 | 剩余股数 | 末日收盘 125 的权益 |
| --- | --- | ---: | ---: | ---: | ---: |
| 100 | 买 14 | 0.70 | 0 | 9 | 1,224.05 |
| 120 | 买 5 | 0.30 | 1 | 0 | 899.45 |
| 400 | 买 5 | 1.00 | 1 | 0 | −501.25 |
| 120，改买 15 股未通过前收盘预检 | 无 | 0 | 1 | −5 | 874.75 |

120 跳空例在旧版只列开空费用 0.25，新版合计 0.55。新旧每日权益均为 1,000、999.75、899.45、899.45。400 跳空例明确保留负权益。没有追加保证金、强平、仓位调整或费用减免。

## 暂缓候选的独立对照

[核验器](../tools/verify_partial_ledger.py) 从 [Finlib MIT 固定源](https://github.com/vc-tr/finlib/tree/50727aa7e103a2b01831bedcda87e816c2ddc4eb/forecast/src/strategies) 校验许可证、基类、注册器与四个原文件摘要。上游仅在隔离进程计算方向，包括 257 和 513 根截断对照。随后在两个隔离版本上逐日读同一目标方向，按实时账户价值独立算整股目标。外部现金账本按收盘资金预检、次开平空及开多检查逐日核算。回放中持股精确匹配，现金和每日权益与独立账本误差不超过 0.000001，逐笔费用误差不超过 0.0000001。两个版本返回的每日权益、空头天数、撤单和拒单完全一致。旧版成交序列也须精确对应独立模型去掉部分成交后的记录。

24 组共 9 组变化，补记 28 笔。表中费用是成交表新增显示的费用，账户早已扣除。raw-stress 是故意不折算拆股的压力样本，不是 Studio 默认演示或投资业绩。参见[原批次分组](oss-round38.md)。

| 候选 | 场景 | 初资 | 旧笔数 | 新笔数 | 拒单 | 补列费用 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| retail/gap_and_go | trend | 100000 | 254 | 255 | 118 | 50.12571051 |
| retail/gap_and_go | cycle | 100000 | 245 | 245 | 125 | 0.0 |
| retail/gap_and_go | shock | 100000 | 159 | 159 | 71 | 0.0 |
| retail/gap_and_go | demo | 100000 | 263 | 263 | 205 | 0.0 |
| retail/gap_and_go | demo | 10000 | 299 | 299 | 166 | 0.0 |
| retail/gap_and_go | raw-stress | 100000 | 260 | 260 | 202 | 0.0 |
| academic/low_vol_anomaly | trend | 100000 | 230 | 230 | 82 | 0.0 |
| academic/low_vol_anomaly | cycle | 100000 | 229 | 229 | 121 | 0.0 |
| academic/low_vol_anomaly | shock | 100000 | 184 | 184 | 19 | 0.0 |
| academic/low_vol_anomaly | demo | 100000 | 374 | 374 | 175 | 0.0 |
| academic/low_vol_anomaly | demo | 10000 | 416 | 416 | 12 | 0.0 |
| academic/low_vol_anomaly | raw-stress | 100000 | 425 | 426 | 77 | 51.064225 |
| academic/carry_trade | trend | 100000 | 420 | 420 | 59 | 0.0 |
| academic/carry_trade | cycle | 100000 | 494 | 494 | 0 | 0.0 |
| academic/carry_trade | shock | 100000 | 492 | 492 | 0 | 0.0 |
| academic/carry_trade | demo | 100000 | 335 | 335 | 324 | 0.0 |
| academic/carry_trade | demo | 10000 | 327 | 329 | 4 | 9.6959275 |
| academic/carry_trade | raw-stress | 100000 | 468 | 471 | 24 | 125.12896 |
| econophysics/hurst_exponent | trend | 100000 | 362 | 364 | 228 | 66.33183983 |
| econophysics/hurst_exponent | cycle | 100000 | 374 | 381 | 23 | 98.39461729 |
| econophysics/hurst_exponent | shock | 100000 | 289 | 289 | 174 | 0.0 |
| econophysics/hurst_exponent | demo | 100000 | 445 | 448 | 127 | 40.634395 |
| econophysics/hurst_exponent | demo | 10000 | 392 | 398 | 24 | 21.574135 |
| econophysics/hurst_exponent | raw-stress | 100000 | 449 | 452 | 120 | 56.09213 |

## 旧目录和评价影响范围

按目录当时的 10 万演示，在 685 个可运行条目中选出同时有空头日和拒单的全部 29 条，再加入第 38 批全体作为对照，去重后 37 条在新旧隔离器各跑一次。所有旧成交按原顺序保留，其他返回字段完全相同。只在 QSP_ts_momentum（99d6c54687edb6a3）发现新增成交。2024-04-15 即索引 824，平空 625 股，单价 68.61，补列手续费 21.440625。成交 308 → 309，拒单 160、空头 452 日、期末权益 39,464.2266 均不变。目录和原第 35 批验收摘要仍为历史记录 308。复现旧批严格清单应使用当时提交与执行器。新版本不能以旧笔数作为成交真值。该筛选不覆盖其他资金、标的、窗口、私有策略或任意自定义委托，无法据此判定用户历史任务的实际受影响数量。

- Studio 直接回放、图上标记、成交明细、费用汇总及导出使用同一成交列表。补列费用不能再从权益扣一次。若补列后超过既有 20,000 笔限制，回放会按原保护规则报错。
- V1 和 V2 的 Studio 案例都使用该列表。成交笔数、换手率及其汇总、最低成交次数过滤可能改变。V2 成本检查能看到平空手续费。前缀核对现在也覆盖这些成交。正常反手已有一次开空，因此补记平空不会直接改变有无成交。收益、年化、回撤、压力情景收益、空头天数、拒单和评分权重不因补列变化。评分没有直接采用成交总量或换手率，但前缀审计失败或触发笔数上限仍可能改变资格。两版原生策略不经 Studio 分析器。
- HTTPS 拉取执行器调用自己的 local_sandbox。更新前端不能修复旧执行器。协议和授权默认值不变，未新增版本握手。临时 HTTPS 站点配独立鉴权执行器完成部分反手案例的 V2 冻结、前缀、恢复链路测试。私有发送仅在临时测试显式同意，生产配置未触碰。

## 历史与发布边界

不重算、不修改旧报告、目录指纹、已冻结行情或任务。Backtrader 包版本仍为 1.9.78.123，评分版本也没有变化。旧版和修复版 worker 文件 SHA-256 分别为 `a2ce9d0bc2e33487722d0b82995e970f05a1b30c07f78820717dfcabf507689e` 和 `6cec1f38958b2fa26080cc3fa6987f7defa77d5716f5bb0d95acc35f8691500a`。只有存在可信部署记录、执行器文件摘要和结果关联时，才能在独立只读索引中标注成交记录版本。缺证据的历史应标为未知。V1 方法版本、Studio 返回的包版本和策略代码哈希都不能单独作证。

V2 任务配置的 runtime 覆盖站点 tools/web 与 stocklab 顶层 Python 文件，包含 studio_worker.py。当前云端 LF 文件集实测从 `be32afeeb916ab9a069ead3fcdab6dc6386eada38d21f6e426dda7b2b9621b85` 变为 `ded2a64b137ac2c2715bc06d5926ed721172e668c56c3b4be9b54db272ef9c3f`。它不能证明远端执行器版本。旧报告仍可读取，未完成任务跨版本恢复会被原有一致性检查阻止，包括原生任务。原生策略版本哈希也可能变化，旧私有原生副本须核对后另存。不能为了续跑覆盖任务哈希。

1. 部署前暂停新任务，先在原版本完成待续任务，保存版本、报告与快照校验值。清空在途队列并停旧轮询进程。
2. 站点和所有执行器同步切换到同一审核版本，核对实际文件摘要，重启进程，再做正常反手、120 跳空及 QSP 探针。不要让两版轮询器混接。通过后才放开新任务。
3. 回滚同样先停止接单和排空，同步恢复旧文件与进程。保留两版报告及独立版本索引。需要跨版本比较时新建独立任务，不合并新旧行。回滚会恢复旧漏记行为。

## 复现

在有原版 Linux 隔离依赖的完整 Git 仓库执行。需要基线 Git 对象与本地 Finlib 固定对象库。F 为 Finlib Git 目录，D 为本次新建的临时目录。

```sh
python tools/verify_partial_ledger.py "$F"
python tools/verify_partial_ledger.py "$F" --catalog
node tools/verify_daily_ui.cjs --partial-ledger
python -m unittest tools.web.tests.test_studio.ReversalTests tools.web.tests.test_hub_remote.RemoteTests.test_real_worker -v
PYTHONPATH=tools python - "$D/plan" <<'PY'
import sys
from pathlib import Path
from release_batch import oss_catalog, freeze, save
save(Path(sys.argv[1]), freeze(oss_catalog.load(), [
    "99d6c54687edb6a3", "96fbde454a81a8c4", "7d955a5963544779"
]))
PY
python tools/verify_daily_hub.py --manifest "$D/plan"
python -m unittest discover -s tests -v
python -m unittest discover -s tools/web/tests -v
```

独立候选新旧对照 69.516 秒，旧目录及正常对照 90.345 秒。Chromium 经本地 HTTP 上传 CSV，核对跳空与正常反手两份响应、成交表、费用与拒单提示，耗时 10.665 秒。独立 HTTPS 拉取执行器的公开三策略 V2 验证耗时 87.549 秒，共 18 个场景成功，完整区间成交各为 309、556 和 12 笔，前缀一致。以上均为临时云端测试数据，没有读取用户历史或访问线上服务。
