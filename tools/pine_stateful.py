"""Additional reviewed Pine forms. Closed graph, no dynamic code generation from names."""

import ast
import re
from datetime import date

from pine_subset import Compiler, literal, options, require


class Stateful(Compiler):
    def __init__(self, states):
        super().__init__()
        self.states = states
        self.names.update(time=("date",), tr=("tr",))
        self.updated = set()
        self.layers = 1
        self.quantity = None
        self.bracket = None

    def expr(self, n):
        if (
            isinstance(n, ast.Subscript)
            and isinstance(n.value, ast.Name)
            and n.value.id in self.states
        ):
            require(literal(n.slice) == 1, "Only previous state")
            return ("previous", self.states.index(n.value.id))
        if isinstance(n, ast.Attribute) and ast.unparse(n) == "strategy.position_avg_price":
            return ("average_price",)
        if isinstance(n, ast.IfExp):
            # Both branches advance each bar. Reject conditional state machines.
            for expr in (n.body, n.orelse):
                require(
                    all(
                        not isinstance(x, ast.Call)
                        or ast.unparse(x.func) in ("max", "min", "math.max", "math.min")
                        for x in ast.walk(expr)
                    ),
                    "Conditional series functions",
                )
            return ("choose", self.expr(n.test), self.expr(n.body), self.expr(n.orelse))
        if isinstance(n, ast.Call) and not n.keywords:
            f = ast.unparse(n.func).removeprefix("ta.").removeprefix("math.")
            a = n.args
            if f == "timestamp" and len(a) == 5:
                y, m, d, h, minute = map(literal, a)
                require(h == minute == 0, "Midnight dates only")
                return ("num", date(y, m, d).toordinal())
            if f == "barssince" and len(a) == 1:
                return (f, self.expr(a[0]))
            if f == "valuewhen" and len(a) == 3 and literal(a[2]) == 0:
                return (f, self.expr(a[0]), self.expr(a[1]))
            if f == "nz" and len(a) in (1, 2):
                return (f, self.expr(a[0]), self.expr(a[1]) if len(a) == 2 else ("num", 0))
            if f in ("max", "min") and len(a) == 2:
                return (f, *map(self.expr, a))
            if f == "atr" and len(a) == 1:
                return (f, ("true_range",), self.period(a[0]))
            if f == "stoch" and len(a) == 4:
                return (f, *map(self.expr, a[:3]), self.period(a[3]))
            if f in ("pivothigh", "pivotlow") and len(a) == 3:
                return (f, self.expr(a[0]), self.period(a[1]), self.period(a[2]))
        return super().expr(n)

    def block(self, body, guards=()):
        for n in body:
            if isinstance(n, ast.Assign) and n.lineno in self.updates:
                name = n.targets[0].id
                require(
                    not guards and name in self.names and name not in self.updated, "State write"
                )
                self.updated.add(name)
                self.names[name] = self.expr(n.value)
                continue
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                c = n.value
                f = ast.unparse(c.func)
                if f == "strategy":
                    require(len(c.args) <= 1, "Extra broker settings")
                    for k in c.keywords[:]:
                        if k.arg == "pyramiding":
                            self.layers = literal(k.value)
                            require(
                                type(self.layers) is int and 1 <= self.layers <= 3, "Layer count"
                            )
                            c.keywords.remove(k)
                        elif k.arg in ("commission_type", "initial_capital"):
                            c.keywords.remove(k)
                elif f == "strategy.entry":
                    require(
                        len(c.args) == 2 or (len(c.args) == 3 and not self.percent),
                        "Cannot override percent sizing",
                    )
                    q = literal(c.args.pop()) if len(c.args) == 3 else 1
                    require(
                        type(q) in (int, float)
                        and q in (1, 10)
                        and self.quantity in (None, q)
                        and (q == 1 or not self.percent),
                        "Fixed quantity",
                    )
                    self.quantity = int(q)
                elif f in ("strategy.close", "strategy.close_all"):
                    if f == "strategy.close_all":
                        require(not c.args and len(self.ids) == 1, "Only single side")
                        c.func.attr = "close"
                        c.args = [ast.Constant(next(iter(self.ids)))]
                    if len(c.args) == 2 and isinstance(literal(c.args[1]), str):
                        c.args.pop()
                    for k in c.keywords[:]:
                        if k.arg == "id" and not c.args:
                            c.args.append(k.value)
                            c.keywords.remove(k)
                elif f == "strategy.exit":
                    kw = options(c, "id stop limit")
                    require(
                        not c.args
                        and self.bracket is None
                        and set(kw) == {"id", "stop", "limit"}
                        and guards == (("gt", ("position",), ("num", 0)),),
                        "Post-fill long bracket only",
                    )
                    self.bracket = (self.expr(kw["stop"]), self.expr(kw["limit"]))
                    bought = ("gt", ("lag", ("position",), 0), ("lag", ("position",), 1))
                    require(
                        all(x[:2] == ("valuewhen", bought) for x in self.bracket),
                        "Only levels frozen on fill",
                    )
                    continue
            super().block([n], guards)


def parse(source, compiler=Stateful):
    allowed = (["4"], ["5"]) if compiler is Stateful else (["4"], ["5"], ["6"])
    require(re.findall(r"//@version=(\d+)", source) in allowed, "Version")
    lines = []
    states = []
    updates = set()
    for raw in source.expandtabs(4).splitlines():
        line = raw.partition("//")[0].rstrip()
        if not line:
            continue
        if re.match(
            r"^(?:\w+\s*=\s*)?(?:plot\w*|fill|hline|bgcolor|barcolor|alertcondition)\(", line
        ) or re.fullmatch(r"\w+\s*=.*\? color\.\w+ : color\.\w+", line):
            require(
                "strategy." not in line.replace("strategy.opentrades", "") and ":=" not in line,
                "Display side effect",
            )
            continue
        match = re.fullmatch(r"(\w+)\s*:=\s*(.+)", line)
        if match:
            states.append(match[1])
            updates.add(len(lines) + 1)
            line = match[1] + " = " + match[2]
        if "?" in line:
            match = re.fullmatch(r"(\w+\s*=)([^?:]+)\?([^?:]+):([^?:]+)", line)
            require(
                match and all(x.count("(") == x.count(")") for x in match.groups()[1:]),
                "Top-level ternary only",
            )
            line = f"{match[1]} ({match[3]}) if ({match[2]}) else ({match[4]})"
        lines.append(line + (":" if re.match(r"^\s*if\b", line) else ""))
    require(len(states) == len(set(states)), "Repeated state write")
    c = compiler(states)
    c.updates = updates
    c.block(ast.parse("\n".join(lines)).body)
    if (c.bracket and not getattr(c, "fixed_exit", False)) or c.layers > 1:
        require(list(c.ids.values()) == [1] and not c.percent, "Single long only")
    if c.layers > 1:
        require(
            len(c.orders) == 2 and c.orders[0][0] and not c.orders[1][0],
            "Only one accumulation and flatten signal",
        )
    if c.bracket:
        require(c.layers == 1 and len(c.orders) == 1, "Only one bracket, no concurrent close")
    require(c.ids and (len(c.orders) > 1 or c.bracket), "Missing exit")
    return c.orders, c.percent, tuple(c.names[k] for k in states), c.layers, c.quantity, c.bracket
