"""Mac 本地试用菜单。所有回测均调用项目原有的 stocklab 命令行入口。"""

import json
import shlex
import subprocess
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unicodedata import east_asian_width

from stocklab.cli import main


LABELS = {
    "hold": "买入持有",
    "w50": "月调仓 50%",
    "w75": "月调仓 75%",
    "w90": "月调仓 90%",
    "stage": "分批投入",
    "core": "持有＋趋势",
    "month": "月均线",
    "market": "基准趋势",
    "mom": "年度动量",
    "vol": "目标波动率",
    "trendvol": "趋势＋控波",
    "cross": "双均线",
    "ma200": "200 日均线",
    "macd": "MACD",
    "channel": "通道突破",
    "rsi": "RSI",
    "band": "布林带",
    "pullback": "回调买入",
}


def cell(value, width, left=False):
    spaces = " " * (width - sum(2 if east_asian_width(c) in "WF" else 1 for c in value))
    return value + spaces if left else spaces + value


def row(*values):
    print(
        "".join(
            cell(v, w, i == 0)
            for i, (v, w) in enumerate(zip(values, (20, 14, 11, 10, 11, 7), strict=True))
        )
    )


def run(args, capital, save=False):
    out = Path("runs") / datetime.now().strftime("trial-%Y%m%d-%H%M%S-%f")
    flags = ["--out", str(out)] if save else []
    with redirect_stdout(StringIO()) as captured:
        main([*args, "--capital", str(capital), "--json", *flags])
    meta = json.loads(captured.getvalue())
    source = "合成行情" if meta["demo"] else "本地 CSV"
    print(
        f"\n{source}  {meta['symbol']}   {meta['start']} 至 {meta['end']}   每策略 {capital:,} 美元"
    )
    if meta["scenario"] == "combined":
        print("压力测试  单边费率 0.25% · 交易多延迟一天 · 股息折减 30%")
    row("策略", "期末美元", "累计收益", "年化", "最大回撤", "成交数")
    print("─" * 73)
    for rule, m in meta["results"].items():
        annual = "—" if m["cagr"] is None else f"{m['cagr']:.2%}"
        row(
            f"{LABELS.get(rule, '')} {rule}",
            f"{m['terminal_usd']:,.2f}",
            f"{m['ret']:.2%}",
            annual,
            f"{m['dd']:.2%}",
            str(m["orders"]),
        )
    if save:
        print(f"汇总、每日账本和成交明细已保存到 {out}")


def menu():
    capital = 10_000
    print("Single Stock Lab  /  单股回测    ·    离线模拟，无实盘交易")
    run(["demo"], capital)
    while True:
        print("\n1  全部 18 条策略并保存结果    2  压力测试    3  更改模拟本金")
        print("4  用自己的 CSV 回测          5  打开结果目录    0  退出")
        choice = input("输入数字后回车，直接回车重跑默认示例 > ").strip()
        try:
            if choice == "0":
                return
            if choice == "1":
                run(["demo", "--rules", "all"], capital, save=True)
            elif choice == "2":
                run(["demo", "--scenario", "combined"], capital)
            elif choice in ("", "3"):
                if choice == "3":
                    value = input(f"每条策略的美元本金（当前 {capital}）> ").strip()
                    if not value.isascii() or not value.isdecimal() or int(value) < 1:
                        print("请输入正整数。")
                        continue
                    capital = int(value)
                run(["demo"], capital)
            elif choice == "4":
                print("按默认四条策略回测。CSV 格式见 README.md，金额以美元计。")
                value = input("拖入一个 CSV 文件，回车确认，留空取消 > ").strip()
                if not value:
                    continue
                path = Path(value).expanduser()
                if not path.is_file():
                    parts = shlex.split(value)
                    if len(parts) == 1:
                        path = Path(parts[0]).expanduser()
                if path.suffix.lower() != ".csv" or not path.is_file():
                    print("找不到 CSV 文件，请检查路径。")
                    continue
                run(["run", str(path.resolve())], capital, save=True)
            elif choice == "5":
                Path("runs").mkdir(exist_ok=True)
                subprocess.run(["/usr/bin/open", "runs"], check=True)
            else:
                print("请输入 0 到 5 之间的数字。")
        except SystemExit as exc:
            if exc.code:
                print("本次回测未完成，请检查上面的提示。")
        except (ValueError, OSError, ArithmeticError, subprocess.CalledProcessError) as exc:
            print(f"操作未完成，{exc}")


if __name__ == "__main__":
    try:
        menu()
    except (EOFError, KeyboardInterrupt):
        print()
