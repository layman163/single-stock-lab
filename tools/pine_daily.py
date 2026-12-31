"""Additional closed daily expressions and default-only preprocessing for reviewed files."""

import ast
import re
from datetime import date

from pine_state_runtime import STATE_TEMPLATE
from pine_stateful import Stateful, parse
from pine_subset import literal, options, require


class Daily(Stateful):
    def __init__(self, states):
        super().__init__(states)
        self.names.update(
            na=("missing",),
            hl2=("avg", ("high",), ("low",)),
            hlc3=("mean", ("high",), ("low",), ("close",)),
            ohlc4=("mean", ("open",), ("high",), ("low",), ("close",)),
            bar_index=("index",),
        )

    def expr(self, n):
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return ("sub", ("num", 0), self.expr(n.operand))
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], ast.NotEq):
            return ("not", ("eq", self.expr(n.left), self.expr(n.comparators[0])))
        if isinstance(n, ast.Attribute) and ast.unparse(n) == "ta.tr":
            return ("tr",)
        if isinstance(n, ast.Call):
            f = ast.unparse(n.func).removeprefix("ta.").removeprefix("math.")
            a = n.args
            if f in ("input", "input.bool", "input.float", "input.int", "input.source"):
                n.keywords = [
                    x for x in n.keywords if x.arg not in ("type", "inline", "group", "tooltip")
                ]
                n.func = ast.Name(id="input")
            elif not n.keywords:
                if f == "timestamp":
                    if len(a) == 1:
                        value = literal(a[0])
                        require(
                            isinstance(value, str) and re.fullmatch(r"\d{4} \d\d \d\d", value),
                            "Literal date",
                        )
                        y, m, d = map(int, value.split())
                        return ("num", date(y, m, d).toordinal())
                    if len(a) == 6 and ast.unparse(a[0]) == "syminfo.timezone":
                        a = a[1:]
                    require(len(a) == 5, "Date arguments")
                    vals = [self.expr(x) for x in a]
                    require(
                        all(x[0] == "num" and type(x[1]) is int for x in vals), "Constant dates"
                    )
                    y, m, d, h, minute = [x[1] for x in vals]
                    require((h, minute) in ((0, 0), (23, 59)), "Whole date only")
                    return ("num", date(y, m, d).toordinal() + (h * 60 + minute) / 1440)
                if f == "cond" and len(a) == 3:
                    test = self.expr(a[0])
                    if test[0] == "bool":
                        return self.expr(a[1] if test[1] else a[2])
                    for x in a[1:]:
                        require(
                            all(
                                not isinstance(y, ast.Call)
                                or ast.unparse(y.func)
                                in (
                                    "nz",
                                    "math.abs",
                                    "math.pow",
                                    "math.max",
                                    "math.min",
                                    "max",
                                    "min",
                                    "cond",
                                )
                                for y in ast.walk(x)
                            ),
                            "Lazy state",
                        )
                    return ("choose", test, self.expr(a[1]), self.expr(a[2]))
                if f == "iff" and len(a) == 3:
                    return ("choose", *map(self.expr, a))
                if f == "change" and len(a) == 1:
                    return ("mom", self.expr(a[0]), 1)
                if f in ("abs", "sign", "cum", "fixnan") and len(a) == 1:
                    return (f, self.expr(a[0]))
                if f == "cross" and len(a) == 2:
                    x, y = map(self.expr, a)
                    return ("or", ("crossover", x, y), ("crossunder", x, y))
                if f in ("rma", "sum") and len(a) == 2:
                    return (f, self.expr(a[0]), self.period(a[1]))
                if f == "linreg" and len(a) == 3:
                    size = self.period(a[1], 2)
                    offset = self.period(a[2], 0)
                    require(offset < size, "Offset")
                    return ("linreg", self.expr(a[0]), size, offset)
                if f == "superdirection" and len(a) == 2:
                    return (
                        "superdir",
                        self.expr(a[0]),
                        ("atr", ("true_range",), self.period(a[1])),
                    )
                if f == "pow" and len(a) == 2:
                    return ("pow", *map(self.expr, a))
        return super().expr(n)

    def period(self, n, minimum=1):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mult):
            value = self.period(n.left) * self.period(n.right)
            require(value <= 1000, "Window")
            return value
        return super().period(n, minimum)

    def block(self, body, guards=()):
        for n in body:
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                c = n.value
                f = ast.unparse(c.func)
                if f == "strategy.exit":
                    kw = options(c, "id stop limit")
                    require(
                        set(kw) >= {"stop", "limit"}
                        and self.layers == 1
                        and len(self.ids) == 1
                        and self.bracket is None,
                        "Single bracket",
                    )
                    label, side = next(iter(self.ids.items()))
                    require(
                        (len(c.args) == 2 and literal(c.args[1]) == label)
                        or (len(c.args) == 1 and "id" not in kw)
                        or (not c.args and "id" in kw),
                        "Entry binding",
                    )
                    require(
                        guards == ((("gt" if side == 1 else "lt"), ("position",), ("num", 0)),),
                        "Post-fill only",
                    )
                    self.bracket = tuple(self.expr(kw[x]) for x in ("stop", "limit"))

                    def constant(node):
                        if node[0] == "num":
                            return True
                        return node[0] in ("add", "sub", "mul", "div") and all(
                            map(constant, node[1:])
                        )

                    for x in self.bracket:
                        require(
                            x[0] == "mul" and x[1] == ("average_price",) and constant(x[2]),
                            "Fixed fraction from fill",
                        )
                    self.fixed_exit = True
                    continue
                if f == "strategy":
                    c.keywords = [
                        k
                        for k in c.keywords
                        if not (
                            k.arg == "process_orders_on_close" and ast.unparse(k.value) == "false"
                        )
                    ]
                    opts = {x.arg: ast.unparse(x.value) for x in c.keywords}
                    omit = {"precision", "max_bars_back", "max_labels_count", "format"}
                    if (
                        opts.get("default_qty_type") == "strategy.fixed"
                        and opts.get("default_qty_value") == "1"
                    ):
                        omit.update(("default_qty_type", "default_qty_value"))
                    c.keywords = [k for k in c.keywords if k.arg not in omit]
                if f == "strategy.entry":
                    if not c.args:
                        kw = options(c, "long id when")
                        require(set(kw) == {"long", "id", "when"}, "Named order")
                        c.args = [kw["id"], kw["long"]]
                        c.keywords = [k for k in c.keywords if k.arg == "when"]
                    for k in c.keywords[:]:
                        if (
                            k.arg == "qty"
                            and len(c.args) == 2
                            and literal(k.value) == 1
                            and not self.percent
                        ):
                            c.keywords.remove(k)
                    if len(c.args) >= 2 and ast.unparse(c.args[1]) in ("1", "0", "true", "false"):
                        side = "long" if ast.unparse(c.args[1]) in ("1", "true") else "short"
                        c.args[1] = ast.Attribute(value=ast.Name(id="strategy"), attr=side)
            super().block([n], guards)


def conditional(s):
    s = s.strip()
    if "?" not in s:
        return s
    if s.startswith("(") and s.endswith(")") and "(" not in s[1:]:
        return conditional(s[1:-1])
    test, rest = s.split("?", 1)
    require(test.count("(") == test.count(")") and ":" in rest, "Unsupported ternary")
    yes, no = rest.split(":", 1)
    require("?" not in yes and yes.count("(") == yes.count(")"), "Nested true branch")
    return f"cond({test},{yes},{conditional(no)})"


def normalize(source, *, referenced=()):
    versions = re.findall(r"//@version=(\d+)", source)
    require(versions in (["4"], ["5"], ["6"]), "Version")
    lines = []
    buf = ""
    for raw in source.expandtabs(4).splitlines():
        line = raw.partition("//")[0].rstrip()
        if not line:
            continue
        buf = buf + " " + line.strip() if buf else line
        if buf.count("(") > buf.count(")") or buf.endswith(":"):
            continue
        lines.append(buf)
        buf = ""
    require(not buf, "Incomplete")
    require(
        not re.search(
            r"\bsecurity\s*\(|request\.|lookahead|\b(?:hour|minute|session|timeframe|second|timenow|barstate|import)\b",
            "\n".join(lines),
            re.IGNORECASE,
        ),
        "External or intraday",
    )
    require(
        not any(
            re.search(r"strategy\.(?:entry|close|exit|order|cancel)\w*\s*\(", line)
            and not re.match(r"^\s*strategy\.", line)
            for line in lines
        ),
        "Embedded order",
    )
    # Only zero-argument date gates literally defined to be true may be folded.
    if sum(bool(re.fullmatch(r"window\(\)\s*=>\s*true", x)) for x in lines) == 1:
        lines = [
            x.replace(" and window()", "")
            for x in lines
            if not re.fullmatch(r"window\(\)\s*=>\s*true", x)
        ]
    keep = []
    for line in lines:
        if re.match(
            r"^(?:\w+\s*=\s*)?(?:plot\w*|fill|hline|bgcolor|barcolor|alertcondition)\(", line
        ):
            require("strategy." not in line and ":=" not in line, "Display side effect")
            continue
        if re.match(r"^\w+\s*=[^=].*color\.", line):
            require("strategy." not in line, "Display side effect")
            continue
        if (
            re.match(r"^\s+label\.new\(", line)
            and keep
            and keep[-1].startswith("if ")
            and "strategy." not in line
        ):
            keep.pop()
            continue
        if re.match(r"^\w+\s*=\s*timestamp\(", line) and '"' not in line:
            line = re.sub(r"(?<=\D)0+(\d+)\b", r"\1", line)
        match = re.fullmatch(r"\[\w+,\s*(\w+)\]\s*=\s*(?:ta\.)?supertrend(\(.*\))", line)
        if match:
            line = match[1] + "=superdirection" + match[2]
        if re.fullmatch(r"\w+\s*=\s*close,", line):
            line = line[:-1]
        if re.fullmatch(r"        \w+\s*:=\s*true", line) and len(keep) >= 2:
            name = line.split(":")[0].strip()
            require(
                keep[-2].startswith("if ") and keep[-1].startswith("    if "),
                "Only two nested guards",
            )
            inner = keep.pop().strip()[3:]
            outer = keep.pop()[3:]
            require(
                re.fullmatch(r"(?:ta\.)?cross(?:over|under)\(\w+,\w+\)", outer)
                and re.fullmatch(r"\w+>\d+", inner),
                "Flag guards",
            )
            require(
                keep and re.fullmatch(name + r"\s*=\s*false(?: or .*)?", keep[-1]),
                "Flag must immediately follow reset",
            )
            keep[-1] += f" or ({outer} and {inner})"
            continue
        keep.append(line)
    # Drop only unused, single-line immutable bindings. Orders and state writes
    # never qualify. Any reference to a removed name still fails closed.
    out = []
    used = set(referenced)
    for line in reversed(keep):
        m = re.fullmatch(r"(\w+)\s*=(?!=)(.+)", line)
        if (
            m
            and m[1] not in used
            and not re.search(r"strategy\.|:=|=>|\b(?:runtime|request)\.", line)
        ):
            continue
        used.update(re.findall(r"\b\w+\b", line))
        if "?" in line:
            m = re.fullmatch(r"(\w+\s*:?=)(.+)", line)
            require(m, "Unsupported ternary location")
            line = m[1] + conditional(m[2])
        out.append(line)
    return "//@version=" + versions[0] + "\n" + "\n".join(reversed(out))


def daily(source):
    return parse(normalize(source), compiler=Daily)


DAILY_TEMPLATE = (
    STATE_TEMPLATE.replace("def compute(self, node):", "def stateful(self, node):")
    + """
    def compute(self, node):
        op,*args=node
        if op=='missing':
            return None
        if op=='index':
            return len(self)-1
        if op not in ('mean','abs','sign','sum','cum','rma','fixnan','linreg','pow','superdir'):
            return self.stateful(node)
        values=[self.value(x) for x in args if isinstance(x,tuple)]
        if op=='superdir':
            if values[1] is None:
                return 1
            d=self.data
            mid=(d.high[0]+d.low[0])/2
            width=values[0]*values[1]
            hi,lo=mid+width,mid-width
            prev=self.smoothing.get(node)
            direction=1
            if prev is not None:
                prev_hi,prev_lo,last=prev
                if d.close[-1]<=prev_hi:
                    hi=min(hi,prev_hi)
                if d.close[-1]>=prev_lo:
                    lo=max(lo,prev_lo)
                if last==1:
                    direction=-1 if d.close[0]>hi else 1
                else:
                    direction=1 if d.close[0]<lo else -1
            self.smoothing[node]=(hi,lo,direction)
            return direction
        if op=='fixnan':
            if values[0] is not None:
                self.smoothing[node]=values[0]
            return self.smoothing.get(node)
        if None in values:
            return None
        a=values[0]
        if op=='mean':
            return sum(values)/len(values)
        if op=='abs':
            return abs(a)
        if op=='sign':
            return (a>0)-(a<0)
        if op=='cum':
            self.smoothing[node]=self.smoothing.get(node,0)+a
            return self.smoothing[node]
        if op=='pow':
            return a**values[1] if a>=0 and (a or values[1]>0) else None
        n=args[1]
        window=self.series[args[0]][-n:]
        if len(window)<n or None in window:
            return None
        if op=='rma':
            self.smoothing[node]=(self.smoothing[node]*(n-1)+a)/n if node in self.smoothing else sum(window)/n
            return self.smoothing[node]
        if op=='sum':
            return sum(window)
        mid=(n-1)/2
        slope=sum((i-mid)*v for i,v in enumerate(window))/(n*(n*n-1)/12)
        return sum(window)/n+slope*(mid-args[2])
"""
)
