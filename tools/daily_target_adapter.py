"""Build a Studio strategy from reviewed, streaming daily target formulas.

This is an offline code generator. Never supply vendor text as a formula.
The original engine and the published strategy run only in separate sandboxes.
"""

from dataclasses import dataclass
from typing import Literal

from import_daily_systems import signal

SUPPORTED = frozenset(
    {
        "single_symbol",
        "daily_ohlcv",
        "close_target",
        "next_open_market",
        "integer_shares",
        "percentage_fee",
    }
)


@dataclass(frozen=True)
class DailyTarget:
    rebalance: Literal["daily", "on_change"]
    requires: frozenset[str]

    def __post_init__(self):
        if self.rebalance not in ("daily", "on_change"):
            raise ValueError(f"Unsupported rebalance: {self.rebalance}")
        missing = self.requires - SUPPORTED
        if missing:
            raise ValueError("Unsupported daily target requirements: " + ", ".join(sorted(missing)))

    def build(self, key, name, step):
        if not key.isidentifier():
            raise ValueError("Invalid strategy identifier")
        # Keep source checks independent of the broker, report and share sizing.
        logic = "import numpy as np\n" + signal(name, step)
        return logic, self.studio(key)

    def studio(self, key):
        # Daily recomputes integer size from actual equity even if w is unchanged.
        # On-change remembers the last requested weight, not the last fill.
        init = "" if self.rebalance == "daily" else "        self.last_weight=0\n"
        guard_change = (
            ""
            if self.rebalance == "daily"
            else "        if w==self.last_weight:return\n        self.last_weight=w\n"
        )
        return f"""class {key}(bt.Strategy):
    def __init__(self):
        self.rule=DailySignal()
{init}
    def next(self):
        c=self.data.close[0]
        w=self.rule.step(self.data.datetime.date(0),self.data.open[0],self.data.high[0],self.data.low[0],c,self.data.volume[0])
{guard_change}        self.order_target_size(target=int(self.broker.getvalue()*w/c))
"""


DAILY = DailyTarget("daily", SUPPORTED)
ON_CHANGE = DailyTarget("on_change", SUPPORTED)
