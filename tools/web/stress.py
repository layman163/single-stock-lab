"""Opt-in, diagnostic-only local probes. No authority to send anything remotely."""

import math

import diagnostics
import evaluation as ev
import studio


def validate(probes):
    if (
        not isinstance(probes, dict)
        or not probes
        or not probes.keys() <= {"slippage", "sensitivity"}
    ):
        raise ValueError("未知压力选项")
    if "slippage" in probes:
        bp = probes["slippage"]
        if type(bp) is not int or not 1 <= bp <= 100:
            raise ValueError("滑点应为1到100个整数基点")
    if "sensitivity" in probes:
        spec = probes["sensitivity"]
        if (
            not isinstance(spec, list)
            or len(spec) != 2
            or not isinstance(spec[0], str)
            or not spec[0].isidentifier()
            or len(spec[0]) > 80
            or type(spec[1]) not in (int, float)
            or not -1e6 <= spec[1] <= 1e6
        ):
            raise ValueError("需指定单个参数名和有限新值")


def apply(report, plan, frozen, probes, cancel):
    validate(probes)
    if ev.adapter(plan["strategies"][0]).isolated and (
        studio._remote is not None or not studio.local_available()
    ):
        raise studio.WorkerUnavailable("附加回放需要本地隔离器")
    report["probes"] = probes
    for full in report["rows"]:
        if full["window"] != "full" or full["scenario"] != "base" or full["status"] != "ok":
            continue
        bars, ref, prices, _ = frozen[full["symbol"]]
        tape = tuple(b for b in bars if plan["start"] <= b.day <= plan["end"])
        for key, spec in probes.items():
            if cancel.is_set():
                return
            try:
                if full["metrics"].get("prefix_audit") != "consistent":
                    raise ValueError("基础情景前缀核验未通过")
                diagnostic = extra(
                    plan["strategies"][0], plan, tape, ref, prices, spec, key, full["ret"]
                )
            except (ValueError, ArithmeticError, RuntimeError, OSError, TypeError) as err:
                diagnostic = diagnostics.point(None, 0, str(err)[:160] or "附加回放失败")
            full["metrics"]["diagnostics"][key] = diagnostic


def extra(strategy, plan, tape, ref, prices, spec, key, base):
    """One separately audited full-window perturbation; never replaces an official row."""
    strategy = dict(strategy)
    plan = dict(plan)
    execute = studio.local_sandbox
    evidence = {}
    if key == "sensitivity":
        name, value = spec
        params = dict(strategy["params"])
        if name not in params or type(params[name]) not in (int, float) or params[name] == value:
            raise ValueError("需指定不同的已冻结数值参数")
        evidence = {"parameter": name, "original": params[name], "changed": value}
        params[name] = value
        strategy["params"] = params
    else:
        plan["_slip_bp"] = spec
        evidence = {"bp": spec}

        def execute(payload):
            result = studio.local_sandbox(dict(payload, market_slip_bp=spec))
            for i, q, p, _, kind in result["fills"]:
                _, op, hi, lo, *_ = payload["rows"][i]
                expect = (
                    min(hi, op * (1 + spec / 10000)) if q > 0 else max(lo, op * (1 - spec / 10000))
                )
                if kind != "Market" or not math.isclose(p, expect, abs_tol=1e-7):
                    raise ValueError("不支持的委托或成交价")
            return result

    metrics, _ = ev.adapter(strategy).run(
        strategy, plan, tape, ref, prices, "base", audit=True, execute=execute
    )
    if metrics["prefix_audit"] != "consistent" or (key == "slippage" and not metrics["fills"]):
        raise ValueError("前缀不一致或无滑点成交证据")
    return dict(
        diagnostics.point(metrics["ret"] - base, 1),
        **evidence,
        ret=metrics["ret"],
        fills=metrics["fills"],
        rejected=metrics["rejected"],
    )
