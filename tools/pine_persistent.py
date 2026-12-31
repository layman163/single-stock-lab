"""Lower bounded daily mutable state into snapshots of the closed series graph."""

import ast
import re

from pine_daily import conditional
from pine_functions import FUNCTION_TEMPLATE, functions
from pine_subset import require


def expand(lines):
    # Only unconditional, direct calls can own independent recursive series.
    defs = {}
    out = []
    i = serial = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        m = re.fullmatch(r"(\w+)\(([^()]*)\)\s*=>", line)
        if m:
            end = i
            while end < len(lines) and lines[end].startswith(" "):
                end += 1
            body = [l.strip() for l in lines[i:end]]
            if any(":=" in x for x in body) or len(body) > 10:
                require(
                    1 < len(body) <= 16 and not re.search(r"(?:=|:)", body[-1]), "Function return"
                )
                require(
                    not re.search(
                        r"strategy\.|=>|\b(for|if|while|switch|request|varip)\b", " ".join(body)
                    ),
                    "Function effects",
                )
                args = [a.strip() for a in m[2].split(",")]
                require(
                    all(re.fullmatch(r"\w+", a) for a in args) and m[1] not in defs, "Parameters"
                )
                defs[m[1]] = args, body
                i = end
                continue
        call = re.fullmatch(r"(\w+\s*=\s*)(\w+)\(([^()]*)\)", line)
        if call and call[2] in defs:
            serial += 1
            params, body = defs[call[2]]
            vals = [x.strip() for x in call[3].split(",")]
            require(
                serial <= 16
                and len(vals) == len(params)
                and all(re.fullmatch(r"\w+", x) for x in vals),
                "Simple arguments",
            )
            env = dict(zip(params, vals, strict=True))
            locals_ = set()
            for stmt in body[:-1]:
                m = re.fullmatch(r"((?:var )?(?:(?:float|int|bool) )?)(\w+)\s*(:?=)\s*(.+)", stmt)
                require(m, "Function assignment")
                rhs = re.sub(r"\b\w+\b", lambda x, env=env: env.get(x[0], x[0]), m[4])
                if m[3] == "=":
                    require(m[2] not in env, "Local collision")
                    env[m[2]] = f"_slot{serial}_{m[2]}"
                    locals_.add(m[2])
                require(m[2] in locals_, "Non-local write")
                out.append(m[1] + env[m[2]] + " " + m[3] + " " + rhs)
            out.append(
                call[1] + re.sub(r"\b\w+\b", lambda x, env=env: env.get(x[0], x[0]), body[-1])
            )
            continue
        out.append(line)
    return out


def history_lines(lines):
    """Join boolean continuations and lower a bounded two-series rolling sum."""
    merged = []
    for line in lines:
        if merged and re.search(r"\s(?:or|and)$", merged[-1]) and line.startswith(" "):
            require(
                not re.search(r"[:=]|strategy\.", line.replace("<=", "<").replace(">=", ">")),
                "Boolean continuation",
            )
            merged[-1] += " " + line.strip()
        else:
            merged.append(line)
    for i, line in enumerate(merged):
        m = re.fullmatch(r"for i = 0 to (\w+) - 1", line)
        if not m or i < 2 or i + 2 >= len(merged):
            continue
        sums = []
        for j in (1, 2):
            match = re.fullmatch(r"    (\w+) := \1 \+ (\w+)\[i\]", merged[i + j])
            require(match and merged[i + j - 3] == match[1] + " = 0.0", "Rolling sum reset")
            sums.append((match[1], match[2]))
        targets = {a for a, b in sums}
        require(
            len(targets) == 2
            and not targets.intersection([m[1], *(b for a, b in sums)])
            and (i + 3 == len(merged) or not merged[i + 3].startswith(" ")),
            "Independent rolling sums",
        )
        return (
            merged[: i - 2]
            + [a + " = math.sum(" + b + "," + m[1] + ")" for a, b in sums]
            + merged[i + 3 :]
        )
    return merged


def persistent(source):
    require(not re.search(r"\b(_slot\w*|_hold|_reset|_store|varip)\b", source), "Reserved state")
    versions = re.findall(r"//@version=(\d+)", source)
    require(len(versions) == 1, "Version")
    lines = [l.partition("//")[0].rstrip() for l in source.expandtabs(4).splitlines()]
    lines = [l for l in lines if l]
    # Third-party function definitions cannot silently strip a strategy declaration.
    require(not any("strategy." in l and "=>" in l for l in lines), "Embedded order")
    lines = expand(history_lines(lines))
    names = []
    out = ["//@version=" + versions[0]]
    # A non-var accumulator resets before its first write each day.
    guarded = {m[1] for line in lines if (m := re.match(r" +([a-zA-Z_]\w*)\s*(?::=|\+=|-=)", line))}
    for line in lines:
        line = re.sub(r"^(?:float|int|bool) +(\w+\s*=)", r"\1", line)
        daily = re.fullmatch(r"(\w+)\s*=\s*(na|false|true|-?\d+(?:\.\d+)?)", line)
        if daily and daily[1] in guarded:
            require(daily[1] not in names and len(names) < 16, "Duplicate daily state")
            names.append(daily[1])
            line = f"_reset({daily[1]},{daily[2]})"
        m = re.fullmatch(r"var\s+(?:(?:float|int|bool)\s+)?(\w+)\s*=\s*(.+)", line)
        if m:
            require(m[1] not in names and len(names) < 16, "State declaration")
            names.append(m[1])
            line = f"_hold({m[1]},{m[2]})"
        m = re.fullmatch(r"( *)(\w+)\s*(:=|\+=|-=)\s*(.+)", line)
        if m and m[2] in names:
            rhs = conditional(m[4])
            if m[3] != ":=":
                rhs = m[2] + m[3][0] + "(" + rhs + ")"
            line = f"{m[1]}_store({m[2]},{rhs})"
        if re.fullmatch(r"else if\b.*", line):
            line = "elif " + line[7:]

        out.append(line)

    def extension(base):
        class Snapshot(base):
            allow_fraction = True

            def __init__(self, states):
                require(not set(states).intersection(names), "Duplicate slot")
                states.extend(names)
                require(len(states) <= 24, "Too many state variables")
                super().__init__(states)

            def period(self, n, minimum=1):
                if (
                    isinstance(n, ast.Call)
                    and ast.unparse(n.func) == "math.max"
                    and len(n.args) == 2
                    and not n.keywords
                ):
                    length = max(self.period(arg, 0) for arg in n.args)
                    require(length >= minimum, "Static period")
                    return length
                if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
                    x, y = self.period(n.left, 0), self.period(n.right, 0)
                    v = x + y if isinstance(n.op, ast.Add) else x - y
                    require(minimum <= v <= 1000, "Static period")
                    return v
                return super().period(n, minimum)

            def expr(self, n):
                if isinstance(n, ast.Name) and n.id in ("dayofweek", "dayofmonth"):
                    return (n.id,)
                if isinstance(n, ast.Attribute) and ast.unparse(n).startswith("dayofweek."):
                    return (
                        "num",
                        1
                        + (
                            "sunday",
                            "monday",
                            "tuesday",
                            "wednesday",
                            "thursday",
                            "friday",
                            "saturday",
                        ).index(n.attr),
                    )
                if isinstance(n, ast.Call) and not n.keywords:
                    f = ast.unparse(n.func).removeprefix("ta.")
                    a = n.args
                    if f == "valuewhen" and len(a) == 3 and ast.unparse(a[2]) == "1":
                        # At each event take yesterday's latest event value. This
                        # also handles adjacent hits and an absent first event.
                        event, source = map(self.expr, a[:2])
                        return (f, event, ("lag", (f, event, source), 1))
                    if f in ("highestbars", "lowestbars", "mfi", "vwma") and len(a) == 2:
                        return (f, self.expr(a[0]), self.period(a[1]))
                    if f == "tsi" and len(a) == 3:
                        delta = ("mom", self.expr(a[0]), 1)

                        def smooth(x):
                            return ("ema", ("ema", x, self.period(a[2])), self.period(a[1]))

                        return ("div", smooth(delta), smooth(("abs", delta)))
                    if (
                        f == "cond"
                        and len(a) == 3
                        and re.fullmatch(r"na\(_slot\w+\[1\]\)", ast.unparse(a[0]))
                        and re.fullmatch(r"ta.sma\(\w+, \w+\)", ast.unparse(a[1]))
                        and not any(isinstance(x, ast.Call) for x in ast.walk(a[2]))
                    ):
                        return ("choose", *map(self.expr, a))
                if isinstance(n, ast.Call) and ast.unparse(n) == "float(na)":
                    return ("missing",)
                if isinstance(n, ast.Attribute) and ast.unparse(n) == "strategy.opentrades":
                    require(self.layers == 1, "Open trades")
                    return ("abs", ("sign", ("position",)))
                return super().expr(n)

            def block(self, body, guards=()):
                for n in body:
                    if isinstance(n, ast.If) and n.orelse:
                        # Snapshot the condition before any writes in either arm.
                        # Only the chosen arm changes bindings for subsequent lines.
                        test = self.expr(n.test)
                        self.block(n.body, (*guards, test))
                        self.block(
                            n.orelse, (*guards, ("choose", test, ("bool", False), ("bool", True)))
                        )
                        continue
                    if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                        c = n.value
                        f = ast.unparse(c.func)
                        if f in ("_hold", "_store", "_reset"):
                            require(
                                len(c.args) == 2
                                and not c.keywords
                                and isinstance(c.args[0], ast.Name),
                                "State arity",
                            )
                            key = c.args[0].id
                            require(key in names, "State binding")
                            require(f != "_store" or key in self.names, "Write before declaration")
                            val = self.expr(c.args[1])
                            if f == "_reset":
                                require(not guards and key not in self.names, "Daily state")
                            elif f == "_hold":
                                require(
                                    not guards
                                    and key not in self.names
                                    and val[0] in ("num", "bool", "missing"),
                                    "Constant initial value",
                                )
                                val = (
                                    "choose",
                                    ("eq", ("index",), ("num", 0)),
                                    val,
                                    ("previous", self.states.index(key)),
                                )
                            elif guards:
                                require(
                                    all(
                                        not isinstance(a, ast.Call)
                                        or ast.unparse(a.func)
                                        in ("nz", "na", "max", "min", "math.max", "math.min")
                                        for a in ast.walk(c.args[1])
                                    ),
                                    "Conditional rolling function",
                                )
                                val = ("choose", ("and", *guards), val, self.names[key])
                            self.names[key] = val
                            continue
                    super().block([n], guards)

        return Snapshot

    return functions("\n".join(out), extension=extension)


PERSISTENT_TEMPLATE = FUNCTION_TEMPLATE.replace(
    "        if op=='missing':",
    """        if op=='dayofweek':
            return (self.data.datetime.date(0).weekday()+1)%7+1
        if op=='dayofmonth':
            return self.data.datetime.date(0).day
        if op in ('highestbars','lowestbars','mfi','vwma'):
            x,n=args
            self.value(x)
            h=self.series[x]
            w=h[-n:]
            if len(w)<n or None in w:
                return None
            if op in ('highestbars','lowestbars'):
                target=max(w) if op=='highestbars' else min(w)
                return -w[::-1].index(target)
            v=self.data.volume.get(size=n)
            if op=='vwma':
                return sum(a*b for a,b in zip(w,v))/sum(v) if sum(v) else None
            up=down=0
            for i in range(n):
                prior=len(h)-n+i-1
                if prior<0 or w[i]>h[prior]:
                    up+=w[i]*v[i]
                if prior<0 or w[i]<h[prior]:
                    down+=w[i]*v[i]
            return 100*up/(up+down) if down else 100
        if op=='missing':""",
)

# A confirmed pivot requires a full, defined oscillator window on both sides.
# Keep the previously shipped adapter text byte-for-byte reproducible.
HISTORY_TEMPLATE = PERSISTENT_TEMPLATE.replace(
    "if len(h)<left+right+1:",
    "if len(h)<left+right+1 or None in h[-left-right-1:]:",
)
