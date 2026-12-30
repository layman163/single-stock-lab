"""Reusable Backtrader building blocks for the strategy editor and local research."""

import backtrader as bt


class Trend(bt.Indicator):
    """Difference between fast and slow exponential averages."""

    lines = ("spread",)
    params = (("fast", 12), ("slow", 26))

    def __init__(self):
        self.lines.spread = bt.ind.EMA(self.data, period=self.p.fast) - bt.ind.EMA(
            self.data, period=self.p.slow
        )


def target(strategy, weight):
    """Submit an order for a long-only target weight, estimated at the signal close."""
    if not 0 <= weight <= 1:
        raise ValueError("目标仓位应在 0 和 1 之间")
    return strategy.order_target_percent(target=weight)


class RiskExit:
    """Close-based loss, profit and trailing thresholds for a single long position."""

    def __init__(self, loss=0.08, profit=0.2, trail=0.0):
        if not (0 <= loss < 1 and profit >= 0 and 0 <= trail < 1):
            raise ValueError("请检查止损、止盈和跟踪比例")
        self.loss, self.profit, self.trail = loss, profit, trail
        self.peak = None

    def triggered(self, strategy):
        position = strategy.position
        if position.size <= 0:
            self.peak = None
            return False
        close = strategy.data.close[0]
        self.peak = max(close, self.peak or position.price)
        return bool(
            (self.loss and close <= position.price * (1 - self.loss))
            or (self.profit and close >= position.price * (1 + self.profit))
            or (self.trail and close <= self.peak * (1 - self.trail))
        )


class LabSignal(bt.Indicator):
    """Workbench signal on a daily PandasData feed with adjusted OHLCV.

    Feed the strategy only the current state: +1 long, -1 exit, 0 unchanged.
    The shared calculation is causal and runs once per indicator, not per bar.
    """

    lines = ("state",)
    params = (("rule", "cross"), ("indicators", "builtin"))

    def __init__(self, **settings):
        from . import technical, technical_params
        from .market import Bar

        params = technical_params.resolve(self.p.rule, settings)
        frame = getattr(self.data.p, "dataname", None)
        columns = ["open", "high", "low", "close", "volume"]
        if not isinstance(self.data, bt.feeds.PandasData) or not set(columns) <= set(frame.columns):
            raise ValueError(
                "LabSignal 需要包含小写 open、high、low、close、volume 列的 PandasData。"
            )
        days = getattr(frame.index, "date", None)
        if days is None or not frame.index.is_monotonic_increasing or len(set(days)) != len(frame):
            raise ValueError("LabSignal 需要按日期升序排列、每天一根的日线数据。")
        # The editor already adjusts splits. The signal and the simulated account
        # both use price returns, with no reinvestment or action applied twice.
        bars = [
            Bar(str(day), op, high, low, close, volume, 1, 0, "", False, close, 0)
            for day, op, high, low, close, volume in frame[columns].itertuples(name=None)
        ]
        states = technical.signals(bars, self.p.rule, params, indicators=self.p.indicators)
        self._by_day = dict(zip(days, states, strict=True))

    def next(self):
        self.lines.state[0] = self._by_day[self.data.datetime.date(0)]
