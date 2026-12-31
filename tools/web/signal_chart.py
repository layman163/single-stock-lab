"""Compact, close-aligned data for the web signal chart. Never infer signals from fills."""

import strategy_params
import technical


def record(trace, index, state, signal):
    """Keep only member/target transitions. None means not ready, zero means cash."""
    levels = tuple(
        round(value * 10000) if ok else None
        for value, ok in zip(state["levels"], state["ready"], strict=True)
    )
    target = round(state["target"] * 10000) if all(state["ready"]) else None
    if not trace or signal or levels != trace[-1][2] or target != trace[-1][1]:
        trace.append((index, target, levels, bool(signal)))


def comparison(trace, path):
    """Close exposure in basis points, including price drift, fees and odd lots."""
    return dict(
        changes=trace,
        actual=[
            round(mark.exposure * 10000 / mark.equity) if mark.equity else None for mark in path
        ],
    )


def row(slot, rule, params, states, ready, *, reference=False):
    """One byte per bar. A missing observation is distinct from a neutral decision."""
    # The channel can start issuing exits before it can issue entries.
    if rule == "channel":
        ready -= max(0, params["entry"] - params["exit"])
    # Periodic directional rules always choose a side at an eligible close.
    neutral = "." if rule in strategy_params.PERIODIC else "0"
    symbols = {-1: "-", 0: neutral, 1: "+"}
    codes = "".join(symbols[state] for state in states)
    if ready and ready > 0:
        codes = "." * min(ready, len(codes)) + codes[ready:]
    return dict(slot=slot, rule=rule, params=params, codes=codes, reference=reference)


def snapshot(bars, labels, rows, indicators):
    """Use the exact tape that supplied the accounts, without exporting warm-up bars."""
    start = len(bars) - len(labels)
    # A default backtest has only one directional rule. Provide a comparison
    # without creating accounts, changing the history request or adding votes.
    if len(rows) < 2:
        for name, p in strategy_params.resolve({}, ("macd", "rsi")).items():
            if any(r["rule"] == name for r in rows):
                continue
            states = technical.signals(bars, name, p, indicators=indicators)[start:]
            ready = technical.needed(name, p) - 1 - start
            rows.append(row(name, name, p, states, ready, reference=True))
    tape = bars[start:]
    return dict(
        # Apache ECharts candlesticks use open, close, low, high, in this order.
        candles=[[b.op, b.close, b.low, b.high] for b in tape],
        volumes=[b.volume for b in tape],
        actions={
            str(i): [b.split, b.dividend] for i, b in enumerate(tape) if b.split != 1 or b.dividend
        },
        rows=rows,
    )
