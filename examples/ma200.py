"""Control experiment: this must exactly match the built-in ma200."""

from collections import deque
from math import fsum


class Signal:
    def __init__(self):
        self.prices = deque(maxlen=200)

    def on_close(self, bar):
        self.prices.append(bar.tr)
        if len(self.prices) < self.prices.maxlen:
            return 0
        return 1 if bar.tr * len(self.prices) > fsum(self.prices) else -1
