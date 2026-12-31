"""Static compiler for reviewed single-assignment Pine v4/v5 market signals.

Only numeric and Boolean expressions enter the graph. No evaluation, imports,
Python identifiers or call targets from the source are emitted as instructions.
"""

import ast
import hashlib
import re

from pine_runtime_template import TEMPLATE

OPS = {
    ast.Add: "add",
    ast.Sub: "sub",
    ast.Mult: "mul",
    ast.Div: "div",
    ast.Gt: "gt",
    ast.Lt: "lt",
    ast.GtE: "ge",
    ast.LtE: "le",
    ast.Eq: "eq",
    ast.And: "and",
    ast.Or: "or",
    ast.Not: "not",
}
WINDOWS = {"sma", "ema", "stdev", "highest", "lowest", "rsi", "mom", "cci"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def literal(node):
    require(isinstance(node, ast.Constant), "Expected literal")
    return node.value


def options(call, allowed):
    kw = {k.arg: k.value for k in call.keywords}
    require(
        len(kw) == len(call.keywords) and kw.keys() <= set(allowed.split()), "Unsupported option"
    )
    return kw


class Compiler:
    allow_fraction = False

    def __init__(self):
        self.names = {k: (k,) for k in ["open", "high", "low", "close", "volume", "month"]}
        self.names.update(true=("bool", True), false=("bool", False))
        self.orders = []
        self.ids = {}
        self.percent = None

    def expr(self, n):
        if isinstance(n, ast.Constant) and type(n.value) in (float, int) and abs(n.value) < 1e9:
            return ("num", n.value)
        if isinstance(n, ast.Name) and n.id in self.names:
            return self.names[n.id]
        if isinstance(n, ast.Attribute) and ast.unparse(n) == "strategy.position_size":
            return ("position",)
        if isinstance(n, ast.Subscript):
            return ("lag", self.expr(n.value), self.period(n.slice, 0))
        if isinstance(n, ast.Call):
            f = ast.unparse(n.func)
            if f in ("input", "input.int", "input.float", "input.bool"):
                kw = options(n, "title minval maxval step defval")
                default = n.args[0] if n.args else kw.get("defval")
                require(default is not None and len(n.args) <= 2, "Input")
                return self.expr(default)
            require(not n.keywords, "Function options")
            f = f.removeprefix("ta.")
            if f in WINDOWS:
                a = list(n.args)
                if len(a) == 1 and f in ("highest", "lowest"):
                    a.insert(0, ast.Name(id="high" if f == "highest" else "low"))
                require(len(a) == 2, "Window arguments")
                return (f, self.expr(a[0]), self.period(a[1]))
            if f in ("crossover", "crossunder", "avg", "na") and len(n.args) == (
                1 if f == "na" else 2
            ):
                return (f, *map(self.expr, n.args))
        if isinstance(n, (ast.BoolOp, ast.Compare, ast.BinOp, ast.UnaryOp)):
            if isinstance(n, ast.Compare):
                require(len(n.ops) == 1, "Chained comparison")
                op, args = n.ops[0], [n.left, *n.comparators]
            elif isinstance(n, ast.BoolOp):
                op, args = n.op, n.values
            elif isinstance(n, ast.UnaryOp):
                op, args = n.op, [n.operand]
            else:
                op, args = n.op, [n.left, n.right]
            require(type(op) in OPS, "Operator")
            return (OPS[type(op)], *map(self.expr, args))
        raise ValueError("Unsupported expression")

    def period(self, n, minimum=1):
        tag, value = self.expr(n)
        require(tag == "num" and type(value) is int and minimum <= value <= 1000, "Window or lag")
        return value

    def block(self, body, guards=()):
        for n in body:
            if isinstance(n, ast.If) and not n.orelse:
                self.block(n.body, (*guards, self.expr(n.test)))
                continue
            if (
                isinstance(n, ast.Assign)
                and not guards
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
            ):
                name = n.targets[0].id
                require(name not in self.names, "Reassignment")
                if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    continue  # alert strings are never available as expressions
                self.names[name] = self.expr(n.value)
                continue
            require(
                isinstance(n, ast.Expr) and isinstance(n.value, ast.Call), "Unsupported statement"
            )
            call = n.value
            f = ast.unparse(call.func)
            if f == "strategy":
                require(self.percent is None and not guards, "Duplicate declaration")
                kw = options(
                    call,
                    "title shorttitle overlay pyramiding commission_value default_qty_type default_qty_value margin_long margin_short",
                )
                for key in ("margin_long", "margin_short", "pyramiding"):
                    if key in kw:
                        require(
                            literal(kw[key]) == (1 if key == "pyramiding" else 100),
                            "Order settings",
                        )
                self.percent = "default_qty_type" in kw
                require(self.percent == ("default_qty_value" in kw), "Sizing")
                if self.percent:
                    require(
                        ast.unparse(kw["default_qty_type"]) == "strategy.percent_of_equity",
                        "Size unit",
                    )
                    pct = literal(kw["default_qty_value"])
                    require(
                        pct == 100 or (self.allow_fraction and type(pct) is int and 0 < pct < 100),
                        "Order settings",
                    )
                    if pct != 100:
                        self.percent = pct
                continue
            require(
                f in ("strategy.entry", "strategy.close") and self.percent is not None,
                "Unsupported order",
            )
            kw = options(call, "when comment alert_message")
            cond = (*guards, *([self.expr(kw["when"])] if "when" in kw else []))
            require(cond and call.args, "Conditional orders only")
            label = literal(call.args[0])
            require(isinstance(label, str), "Order label")
            if f == "strategy.entry":
                require(
                    len(call.args) == 2
                    or (len(call.args) == 3 and literal(call.args[2]) == 1 and not self.percent),
                    "Quantity",
                )
                d = ast.unparse(call.args[1])
                require(d in ("strategy.long", "strategy.short"), "Side")
                side = 1 if d == "strategy.long" else -1
                require(side not in self.ids.values() and label not in self.ids, "Multiple entries")
                self.ids[label] = side
            else:
                require(len(call.args) == 1 and label in self.ids, "Close ID")
                side = self.ids[label]
            self.orders.append((f == "strategy.entry", side, ("and", *cond)))


def compile_signals(source):
    require(re.findall(r"//@version=(\d+)", source) in (["4"], ["5"]), "Version")
    lines = []
    for raw in source.expandtabs(4).splitlines():
        line = raw.partition("//")[0].rstrip()
        if not line:
            continue
        if re.match(r"^(?:\w+\s*=\s*)?(?:plot\w*|fill|hline|bgcolor|barcolor)\(", line):
            require("strategy." not in line and ":=" not in line, "Display side effect")
            continue
        if re.fullmatch(r"\w+\s*=\s*\d+,\s*\w+\s*=\s*\d+", line):
            lines.extend(x.strip() for x in line.split(","))
            continue
        lines.append(line + (":" if re.match(r"^\s*if\b", line) else ""))
    c = Compiler()
    c.block(ast.parse("\n".join(lines)).body)
    require(c.ids and len(c.orders) >= 2, "Incomplete")

    return c.orders, c.percent, family_key(c.orders)


def family_key(orders, extra=()):
    # Bound the expanded tree before serializing shared expressions.
    pending = [expr for _, _, expr in orders] + list(extra)
    budget = 2048
    while pending:
        budget -= 1
        require(budget >= 0, "Signal graph too large")
        pending.extend(arg for arg in pending.pop()[1:] if isinstance(arg, tuple))

    def shape(x):
        if isinstance(x, tuple):
            if x[0] == "num":
                return ("num",)
            return tuple(map(shape, x))
        return "#" if type(x) is int and x >= 0 else x

    family = tuple((entry, str(side), shape(expr)) for entry, side, expr in orders)
    if extra:
        family += tuple(shape(item) for item in extra)
    return hashlib.sha256(repr(family).encode()).hexdigest()


def render(source, row, *, stateful=False):
    notices = [
        l.strip()[2:].strip()
        for l in source.splitlines()
        if "©" in l or "Mozilla Public License 2.0" in l
    ]
    require(
        len(notices) == 2
        and "©" in notices[1]
        and "Mozilla Public License 2.0" in notices[0]
        and "mozilla.org/MPL/2.0" in notices[0],
        "Missing license",
    )
    require(
        not re.search(
            "noncommercial|all rights reserved|CC[ -]BY|GPL[- ]|copyright", source, re.IGNORECASE
        ),
        "Mixed license",
    )
    size = "目标一股。"
    if stateful:
        from pine_state_runtime import STATE_TEMPLATE
        from pine_stateful import parse

        if stateful == "daily":
            from pine_daily import DAILY_TEMPLATE, daily

            parse = daily
            STATE_TEMPLATE = DAILY_TEMPLATE
        if stateful in ("functions", "persistent"):
            from pine_functions import FUNCTION_TEMPLATE, functions

            parse = functions
            STATE_TEMPLATE = FUNCTION_TEMPLATE
        if stateful == "persistent":
            from pine_persistent import PERSISTENT_TEMPLATE, persistent

            STATE_TEMPLATE = PERSISTENT_TEMPLATE
            parse = persistent
        if stateful == "history":
            from pine_persistent import HISTORY_TEMPLATE, persistent

            STATE_TEMPLATE = HISTORY_TEMPLATE
            parse = persistent
        orders, percent, states, layers, quantity, bracket = parse(source)
        if type(percent) is int:
            require(0 < percent < 100 and layers == 1, "Equity fraction")
            STATE_TEMPLATE = STATE_TEMPLATE.replace(
                "order_target_percent(target=target)",
                f"order_target_percent(target=target*{percent / 100})",
            )

        fp = family_key(orders, states + (bracket or ()))
        template = STATE_TEMPLATE.replace("EXTRA_GRAPH", repr((states, layers, quantity, bracket)))
        if bracket and orders[0][1] == -1:
            template = template.replace(
                "self.sell(size=self.position.size", "self.buy(size=-self.position.size"
            )
        size = f"每次{quantity}股，最多{layers}笔同向持仓。"
        if bracket:
            size += "持仓确认后挂互斥止损与止盈限价单，开盘可成交者优先，开盘在两价之间且同日双触发时先检查止损。"
    else:
        template = TEMPLATE
        orders, percent, fp = compile_signals(source)
    require(re.fullmatch(r"Pine_[a-zA-Z0-9_]+", row["entry"]), "Invalid identifier")
    header = [
        "SPDX-License-Identifier: MPL-2.0",
        *notices,
        "Source: " + row["sourceUrl"],
        "Modified for StockLab daily execution. See docs/licenses/MPL-2.0.txt.",
    ]
    code = "".join("# " + line + "\n" for line in header)
    code += (
        template.replace("PineAdapter", row["entry"])
        .replace("ORDER_GRAPH", repr(orders))
        .replace("PERCENT_SIZE", repr(percent))
    )
    row.update(code=code, fingerprint=fp)
    if percent:
        size = f"目标权益{percent if type(percent) is int else 100}%，跳空或费用可能导致拒单。" + (
            "持仓确认后挂互斥止损与止盈限价单，开盘可成交者优先，开盘在两价之间且同日双触发时先检查止损。"
            if stateful and bracket
            else ""
        )
    row["note"] += size + (
        "日线收盘判断，次日开盘执行市价单，使用工作台费率。"
        if stateful
        else "日线收盘判断，下一开盘按工作台费率撮合，不复制图表或原资金设置。"
    )
    return row
