# 可选的 LumiBot 复核

默认账本可以独立运行。这里的第二条执行路径在本地使用 LumiBot 4.6.144、`PandasData` 和 `BacktestingBroker`。两条路径共用信号和记账约定，复核的是执行过程的一致性。通过复核无法证明信号不存在未来信息、行情无误或实盘可以按同价成交。

## 环境

可选复核需要 [Python 配套依赖](../tools/requirements-lumibot.txt)和 LumiBot 4.6.144 的离线模块。默认测试不依赖这些包。下面在**仓库根目录**用独立环境准备可选依赖。根据平台选择合适的 Python 3.14 解释器。

1. 从 [PyPI 对应版本的文件页](https://pypi.org/project/lumibot/4.6.144/#files)下载 `.whl` 文件，存到仓库外。将下例的路径替换成实际文件。只有下载和安装依赖需要网络。
2. [提取工具](../tools/prepare_core.py)核对固定压缩包摘要，只提取允许清单中的 Python 模块和许可信息，不运行归档内的安装脚本，不安装附带的插件、代理、CLI 或券商实现。输出目录必须是新目录。不要更改摘要来跳过版本检查。

```powershell
python -m venv .venv-lumi
$py = '.\.venv-lumi\Scripts\python.exe'
& $py -m pip install -r tools/requirements-lumibot.txt
& $py -I tools/prepare_core.py '../lumibot-4.6.144-py3-none-any.whl' .venv-lumi/core
$env:STOCKLAB_LUMIBOT_CORE = (Resolve-Path .venv-lumi/core).Path
& $py -m stocklab demo --rules hold ma200 --verify-lumibot
```

Linux 或 macOS 对应的解释器为 `.venv-lumi/bin/python`，环境变量可用 `export STOCKLAB_LUMIBOT_CORE="$PWD/.venv-lumi/core"` 设置。可先用示例检查当前平台的兼容性。未设置变量时，子进程尝试从所选解释器的环境导入已安装版本。

**验收**　出现 `LumiBot verified` 说明所选主区间的逐日账本和逐笔成交与回放一致。`core` 的两个资金部分分开复核。`--rolling` 生成的窗口只运行标准账本。每个复核进程有 240 秒上限。

## 代码边界

- `stocklab/lumibot_check.py` 通过标准输入把选定区间的行情和信号传给子进程。临时目录在退出后清理。
- `stocklab/_native.py` 限定历史券商类型，禁用 dotenv、图表、通知和常见 Python 网络调用。该限制只能降低误用风险，无法隔离不受信任的代码。自定义策略在父进程运行。
- 需要正确完整的美国交易日日历。遇到缺日、引擎版本变化或回调差异，先检查首个不一致场次。不要通过禁用检查来消除问题。
- 上游 [LumiBot](https://github.com/Lumiwealth/lumibot) 由其作者维护。此仓库不分发第三方框架源码或行情。

## 复核已存档的分组

准备好上述复核环境后，可从 `results.csv` 中选择一个 `group`。先用普通命令生成实验，不需要给全部窗口启动外部引擎。

```sh
python -m stocklab experiment run examples/validation.toml --out runs/native
python -m stocklab experiment check-lumibot runs/native --config examples/validation.toml --group g0002
```

命令先核验整个存档与生效配置，再用原有行情重跑指定分组。自定义文件须再次用 `--signal` 或 `--custom` 指定并经过审阅。每条规则的逐日账本与成交经 LumiBot 复核后，还要与该组保存的输出校验值一致。返回 JSON 列明实验、分组、日期、交易日数、情景及已核对的规则。该操作不改写原存档，其他组的复核状态也不会改变。
