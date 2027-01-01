"""Translate reviewed scalar targets or enter/exit events into DailyTarget steps.

Only accepts repository-authored snippets. No external strategy is executed here.
"""

import ast
from dataclasses import dataclass
from typing import Literal

from daily_target_adapter import SUPPORTED, DailyTarget


@dataclass(frozen=True)
class SignalSpec:
    kind: Literal["target", "events"]
    formula: str
    requires: frozenset[str] = SUPPORTED

    def step(self):
        DailyTarget("daily", self.requires)
        tree = ast.parse(self.formula)
        names = {
            x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)
        }
        if self.kind == "events":
            if not {"buy", "sell"} <= names:
                raise ValueError("Expected buy and sell events")
            # Source _hold tests exactly one side per bar, using prior position.
            return (
                self.formula
                + """
if s.active:
    if sell:s.active=False
elif buy:s.active=True
return int(s.active)"""
            )
        if self.kind == "target" and "weight" in names:
            return self.formula + "\nreturn weight"
        raise ValueError("Expected a daily target weight or enter/exit events")
