# Contributing · 参与开发

Start with Python 3.11+ and a clean checkout. There is no need to create a trading account, connect a data provider, or install LumiBot for the default tests.

使用 Python 3.11 或更新版本。在仓库根目录执行以下命令，默认测试只用标准库。

```sh
python -m unittest discover -s tests -v
python -m stocklab demo --rules all
python -m stocklab demo --custom examples/ma200.py --rules w75 ma200
python -m stocklab experiment run examples/validation.toml --out runs/check
python -m stocklab experiment verify runs/check --config examples/validation.toml
python -m stocklab experiment reproduce runs/check --config examples/validation.toml --out runs/replay
python -m stocklab experiment diff runs/check runs/replay --check
```

Expect 288 unchanged accounts in the same environment. Keep SQLite indexes, comparison reports and ledger files local. / 同一环境复算应有 288 对账户完全一致。索引、差异报告和账本都应保留在本机。

## Start small · 从一个可验证的改动开始

1. Open an issue with a minimal reproduction or a hypothesis. State the failure criterion before selecting parameters. / 先写复现步骤或假设，提前约定什么结果算失败。
2. Make one focused change on a branch. For a new signal, copy [the sample](examples/ma200.py), choose a unique filename and use `--custom`. / 在独立分支修改，每次聚焦一个问题。新规则先用自定义文件验证。
3. Test both favorable and unfavorable cases with synthetic data, including the first possible trade and a price gap. For timing changes, compare signals on truncated prefixes. / 用合成数据覆盖有利和不利情况，检查首笔成交、跳空和截断历史后的信号。
4. Submit a pull request with the command, results, assumptions and limitations. Mention prior parameter searches and whether the test period has already influenced the design. / 提交改动、命令、假设、局限和已试过的参数，说明哪些区间已经用于调参。

## Accounting contract · 保持可比性

- Each rule starts with an independent cash balance. Benchmark series provide signals only. Never sum the balances of separate comparisons.
- Make decisions at the close. Never size a larger buy because tomorrow's open is cheaper. Include unsettled cash and outstanding dividends in equity, but wait for settlement before spending.
- Keep money in cents in the ledger. Add a regression case whenever fees, settlement, dividend timing, or split handling changes.
- 每条规则独立起算。收盘决定意图，下一交易日开盘模拟成交。未交收资金和应收股息计入净值，不能提前消费。涉及账户规则的改动请附可手算的回归样例。

## Review and privacy · 审查与隐私

Before pushing, stage specific files and review them locally. The check scans the Git index for unexpected files, common home directory paths, email addresses and credential formats. It cannot identify all personal details or examine previous commits.

推送前只暂存确定要提交的文件。以下检查读取 Git 暂存区，能发现部分私密文件和凭据格式，无法覆盖自然语言中的个人信息和过去的提交。请在本地逐行审阅，尤其留意配置、日志、真实持仓和身份信息。

```sh
git diff --cached
python tools/check_public.py
```

`--custom` and `--signal` execute Python with your permissions. Read code before running it. Never post broker exports, tokens, credentials, raw vendor prices, identifiable screenshots, caches, or logs containing home directories. Use the generated DEMO data in issues and tests. Report any potential credential exposure privately to the maintainer.

自定义策略具备当前用户的 Python 执行权限。运行前先读代码。公开讨论请使用合成数据，检查路径和截图，避免提交账户信息、第三方原始行情、缓存或密钥。
