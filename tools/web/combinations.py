"""Close-time composition shared by the ledger and the alert engine.

A member votes with its most recent direction. A no-op differs from a decision
to exit. Weighted blends combine desired exposures, not equity curves, so fees,
cash constraints and settlement apply only once, to a single book.
"""

import csv
import json
import math

from strategy_params import COMBOS, DIRECTIONAL


def write_decisions(folder, params, decisions):
    """Include unfilled decisions too, e.g. a change on the final bar."""
    if not any(k in COMBOS for k in params):
        return
    with (folder / "decisions.csv").open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["rule", "signal", "target", "member_targets"])
        for key, stamp, target, levels in decisions:
            members = params[key]["members"]
            weights = {m["rule"]: v for m, v in zip(members, levels, strict=True)}
            writer.writerow([key, stamp, target, json.dumps(weights, allow_nan=False)])


def annotate_fills(folder, fills):
    """Join on decision time, which can precede an execution by multiple bars."""
    path = folder / "decisions.csv"
    if not path.is_file():
        return
    index = {(f["rule"], f["signal"]): f for f in fills if f["rule"] in COMBOS}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            fill = index.get((row["rule"], row["signal"]))
            if fill is not None:
                fill.update(
                    target=float(row["target"]), member_targets=json.loads(row["member_targets"])
                )


def _target(p, levels):
    if p["method"] == "weighted":
        weights = [m["weight"] for m in p["members"]]
        exposure = math.fsum(w * x for w, x in zip(weights, levels, strict=True))
        return min(1.0, exposure / sum(weights))
    required = p.get("threshold", len(levels) if p["method"] == "all" else 1)
    return float(sum(x > 0 for x in levels) >= required)


def seed(p, previous):
    """Initialize from preceding directions, or zeros for a cash-only backtest."""
    levels, ready = [], []
    for member, prior in zip(p["members"], previous, strict=True):
        key = member["rule"]
        meta = member["params"]
        if key == "hold":
            level = meta["allocation"] / 100
        elif key == "core":
            level = meta["core_weight"] / 100
        else:
            level = float(key in DIRECTIONAL and prior > 0)
        levels.append(level)
        ready.append(key in ("hold", "core") or (key in DIRECTIONAL and bool(prior)))
    target = _target(p, levels) if p["method"] != "weighted" and all(ready) else 0.0
    return dict(levels=levels, ready=ready, steps=0, target=target)


def step(p, state, signals, ready):
    """Advance one eligible close. Only changes in target trigger orders."""
    levels = state["levels"]
    for i, (m, signal, known) in enumerate(zip(p["members"], signals, ready, strict=True)):
        key, params = m["rule"], m["params"]
        # Unscheduled bars and missing benchmark joins carry the last observation.
        if known or ("mode" in params and signal):
            state["ready"][i] = True
        if not signal or key == "hold":
            continue
        if key == "stage":
            state["steps"] = min(params["steps"], state["steps"] + 1)
            levels[i] = state["steps"] / params["steps"]
        elif key == "core":
            levels[i] = 1.0 if signal > 0 else params["core_weight"] / 100
        else:
            levels[i] = max(0.0, float(signal))
    if not all(state["ready"]):
        return 0
    target = _target(p, levels)
    if math.isclose(target, state["target"], rel_tol=0, abs_tol=1e-12):
        return 0
    state["target"] = target
    if target == 0:
        return -1
    return target if p["method"] == "weighted" else 1
