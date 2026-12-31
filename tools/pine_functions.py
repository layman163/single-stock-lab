"""Bounded inlining into the existing numeric graph. Never execute a source function."""

import ast
import re

from pine_daily import DAILY_TEMPLATE, Daily, conditional, normalize
from pine_stateful import parse
from pine_subset import require


def triple(call):
    """Exact three-series decompositions for the ordinary MACD and BB calls."""
    f = ast.unparse(call.func).removeprefix("ta.")
    a = list(map(ast.unparse, call.args))
    require(not call.keywords, "Tuple keywords")
    if f == "macd" and len(a) == 4:
        x, fast, slow, n = a
        line = f"(ema({x},{fast})-ema({x},{slow}))"
        signal = f"ema({line},{n})"
        return line, signal, f"{line}-{signal}"
    if f == "bb" and len(a) == 3:
        x, n, m = a
        mid = f"sma({x},{n})"
        dev = f"({m})*stdev({x},{n})"
        return mid, f"{mid}+{dev}", f"{mid}-{dev}"
    if f == "dmi" and len(a) == 2:
        n, smooth = a
        return f"_plus({n})", f"_minus({n})", f"_adx({n},{smooth})"
    raise ValueError("Unsupported tuple")


def frozen_pair(lines):
    """Recognize two immutable-on-fill long levels, each reset to na while flat."""
    for i, line in enumerate(lines):
        if not line.startswith("float ") or i + 12 > len(lines):
            continue
        loss, profit = lines[i : i + 2]
        if not all(re.fullmatch(r"float \w+ = na", v) for v in (loss, profit)):
            continue
        if lines[i + 2] != "if (strategy.position_size > 0)":
            continue
        names = [v.split()[1] for v in (loss, profit)]
        levels = []
        for j, (name, op) in enumerate(zip(names, ("-", "+"), strict=True)):
            k = i + 3 + j * 4
            require(
                lines[k] == f"    if (na({name}[1]))"
                and lines[k + 2 : k + 4] == ["    else", f"        {name} := {name}[1]"],
                "Level persistence",
            )
            prefix = f"        {name} := strategy.position_avg_price {op} "
            require(
                lines[k + 1].startswith(prefix)
                and re.fullmatch(r"\w+ \* \w+", lines[k + 1][len(prefix) :]),
                "Price offset",
            )
            levels.append(lines[k + 1].split(":=")[1].strip())
        require(
            re.fullmatch(
                r'    strategy.exit\("[^"]+", limit = ' + names[1] + ", stop = " + names[0] + r"\)",
                lines[i + 11],
            ),
            "Frozen exit binding",
        )
        return (
            lines[:i] + [lines[i + 2], f"    _frozen({levels[0]}, {levels[1]})"] + lines[i + 12 :]
        )
    return lines


def prepare(source):
    require(not re.search(r"\b_(plus|minus|adx|frozen)\b", source), "Reserved name")
    versions = re.findall(r"//@version=(\d+)", source)
    require(len(versions) == 1 and versions[0] in ("4", "5", "6"), "Version")
    lines = [l.partition("//")[0].rstrip() for l in source.expandtabs(4).splitlines()]
    lines = [l for l in lines if l]
    require(
        not re.search(
            r"\bsecurity\s*\(|request\.|lookahead|\b(hour|minute|session|timeframe|second|timenow|barstate|import)\b",
            "\n".join(lines),
            re.IGNORECASE,
        ),
        "External or intraday",
    )
    lines = frozen_pair(lines)
    defs = {}
    out = ["//@version=" + versions[0]]
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        m = re.fullmatch(r"(\w+)\s*\(([^()]*)\)\s*=>\s*(.*)", line)
        if re.fullmatch(r"window\(\)\s*=>\s*true", line):
            out.append(line)
            continue
        if m:
            name, args, value = m.groups()
            params = [a.strip() for a in args.split(",")] if args.strip() else []
            require(
                name not in defs
                and len(set(params)) == len(params)
                and all(re.fullmatch(r"\w+", x) for x in params),
                "Function declaration",
            )
            body = [value] if value else []
            if not value:
                while i < len(lines) and lines[i].startswith(" "):
                    body.append(lines[i].strip())
                    i += 1
            require(
                1 <= len(body) <= 10
                and not re.search(
                    r"strategy\.|:=|=>|\b(var|for|while|if|else|switch)\b", " ".join(body)
                ),
                "Impure function",
            )
            defs[name] = (params, body)
            continue
        m = re.fullmatch(r"(\w+\s*=)\s*if\s*(\(.*\))", line)
        if m and lines[i : i + 3] == ["    1", "else", "    0"]:
            line = m[1] + "cond(" + m[2] + ",1,0)"
            i += 3
        m = re.fullmatch(r"\[([\w ,]+)\]\s*=\s*((?:ta\.)?(?:bb|macd|dmi)\(.*\))", line)
        if m:
            names = [a.strip() for a in m[1].split(",")]
            call = ast.parse(m[2], mode="eval").body
            require(len(names) == 3 and isinstance(call, ast.Call), "Tuple")
            for name, value in zip(names, triple(call), strict=True):
                if name != "_":
                    out.append(name + "=" + value)
            continue
        if re.match(
            r"^(?:\w+\s*=\s*)?(?:plot\w*|fill|hline|bgcolor|barcolor|alertcondition)\(", line
        ):
            line = re.sub(
                r"strategy\.(?:position_avg_price|position_size|equity|opentrades)\b", "0", line
            )
        if (
            re.fullmatch(r"\s*(?:alert|label\.new)\(.*\)", line)
            and "strategy." not in line
            and ":=" not in line
        ):
            if (
                line.startswith(" ")
                and out[-1].startswith("if ")
                and (i == len(lines) or not lines[i].startswith(" "))
            ):
                out.pop()
            continue
        out.append(line)
    refs = {word for _, body in defs.values() for word in re.findall(r"\b\w+\b", " ".join(body))}
    return normalize("\n".join(out), referenced=refs), defs


def functions(source, *, extension=None):
    script, defs = prepare(source)

    if extension:
        script = re.sub(r"^( *)(elif .+|else)$", r"\1\2:", script, flags=re.MULTILINE)

    class Inline(Daily):
        calls = 0
        local = False

        def expr(self, n):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in defs:
                self.calls += 1
                params, body = defs[n.func.id]
                require(
                    not self.local
                    and self.calls <= 32
                    and len(n.args) == len(params)
                    and not n.keywords,
                    "Function scope",
                )
                bindings = dict(zip(params, map(self.expr, n.args), strict=True))
                old = self.names
                self.names = {**old, **bindings}
                self.local = True
                try:
                    for stmt in body[:-1]:
                        m = re.fullmatch(r"(\w+)\s*=(?!=)(.+)", stmt)
                        require(m and m[1] not in self.names, "Local assignment")
                        self.names[m[1]] = self.expr(
                            ast.parse(conditional(m[2]).strip(), mode="eval").body
                        )
                    return self.expr(ast.parse(conditional(body[-1]), mode="eval").body)
                finally:
                    self.names = old
                    self.local = False
            if isinstance(n, ast.Call) and ast.unparse(n.func) == "math.avg":
                n.func = ast.Name(id="avg")
            if isinstance(n, ast.Call) and not n.keywords:
                fn = ast.unparse(n.func).removeprefix("ta.")
                a = n.args
                if fn in ("_plus", "_minus", "_adx"):
                    size = self.period(a[0])

                    def di(side):
                        return (
                            "div",
                            ("mul", ("num", 100), ("rma", (side,), size)),
                            ("rma", ("tr",), size),
                        )

                    if fn == "_adx":
                        return (
                            "mul",
                            ("num", 100),
                            ("rma", ("dx", di("_plus"), di("_minus")), self.period(a[1])),
                        )
                    return di(fn)
                if fn in ("wma", "hma", "percentrank") and len(a) == 2:
                    x, size = self.expr(a[0]), self.period(a[1])
                    if fn == "hma":
                        require(size % 2 == 0 and int(size**0.5) ** 2 == size, "Exact HMA periods")
                        x = ("sub", ("mul", ("num", 2), ("wma", x, size // 2)), ("wma", x, size))
                        return ("wma", x, int(size**0.5))
                    return (fn, x, size)
            return super().expr(n)

        def block(self, body, guards=()):
            for n in body:
                if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                    c = n.value
                    f = ast.unparse(c.func)
                    if f == "_frozen":
                        require(
                            self.bracket is None
                            and list(self.ids.values()) == [1]
                            and guards == (("gt", ("position",), ("num", 0)),),
                            "Single frozen long",
                        )
                        self.bracket = tuple(map(self.expr, c.args))
                        for level in self.bracket:
                            offset = level[2]
                            require(
                                offset[0] == "mul"
                                and offset[1][0] == "lag"
                                and offset[1][1][0] == "atr"
                                and offset[1][2] == 1
                                and offset[2][0] == "num"
                                and offset[2][1] > 0,
                                "Previous ATR only",
                            )
                        self.fixed_exit = True
                        continue
                    if f == "strategy.exit" and not guards and len(self.ids) == 1:
                        # Daily validates that both sides are fixed multiples of
                        # position_avg_price. Neither can exist before the fill.
                        side = next(iter(self.ids.values()))
                        super().block(
                            [n], (("gt" if side == 1 else "lt", ("position",), ("num", 0)),)
                        )
                        continue
                    if f == "strategy":
                        c.keywords = [
                            k
                            for k in c.keywords
                            if not (
                                k.arg == "currency"
                                and ast.unparse(k.value) in ("currency.USD", "'USD'")
                            )
                        ]
                        defaults = {
                            "calc_on_every_tick": "false",
                            "calc_on_order_fills": "false",
                            "fill_orders_on_standard_ohlc": "true",
                            "pyramiding": "0",
                            "slippage": "0",
                        }
                        c.keywords = [
                            k for k in c.keywords if defaults.get(k.arg) != ast.unparse(k.value)
                        ]
                    if (
                        f == "strategy.close"
                        and self.layers == 1
                        and not self.percent
                        and self.quantity == 1
                    ):
                        c.keywords = [
                            k
                            for k in c.keywords
                            if not (k.arg == "qty" and ast.unparse(k.value) == "1")
                        ]
                    if f == "strategy.entry":
                        for keys in (("id",), ("long", "direction")):
                            for k in c.keywords[:]:
                                if k.arg in keys and len(c.args) == (0 if keys == ("id",) else 1):
                                    c.args.append(k.value)
                                    c.keywords.remove(k)
                super().block([n], guards)

    return parse(script, compiler=extension(Inline) if extension else Inline)


FUNCTION_TEMPLATE = DAILY_TEMPLATE.replace(
    "        if op=='missing':",
    """        if op in ('_plus','_minus'):
            if len(self)==1:
                return None
            d=self.data
            up,down=d.high[0]-d.high[-1],d.low[-1]-d.low[0]
            x,y=(up,down) if op=='_plus' else (down,up)
            return x if x-y>1e-9 and x>1e-9 else 0
        if op=='dx':
            a,b=[self.value(x) for x in args]
            return None if a is None or b is None else abs(a-b)/(a+b or 1)
        if op in ('wma','percentrank'):
            x,n=args
            a=self.value(x)
            window=self.series[x][-n-(op=='percentrank'):]
            if len(window)<n+(op=='percentrank') or None in window:
                return None
            if op=='percentrank':
                return 100*sum(v<=a for v in window[:-1])/n
            return sum((i+1)*v for i,v in enumerate(window))*2/(n*(n+1))
        if op=='missing':""",
)
