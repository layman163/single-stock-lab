"""Trusted Studio adapter text. No Pine source is executed on the host."""

TEMPLATE = """import backtrader as bt

class PineAdapter(bt.Strategy):
    orders_graph = ORDER_GRAPH
    percent_size = PERCENT_SIZE

    def __init__(self):
        self.series = {}
        self.smoothing = {}

    def value(self, node):
        history = self.series.setdefault(node, [])
        if len(history) < len(self):
            history.append(self.compute(node))
        return history[-1]

    def compute(self, node):
        op, *args = node
        d = self.data
        if op in ('num','bool'):
            return args[0]
        if op == 'month':
            return d.datetime.date(0).month
        if op == 'position':
            return self.position.size
        if not args:
            return dict(open=d.open[0], high=d.high[0], low=d.low[0],
                        close=d.close[0], volume=d.volume[0])[op]
        # Advance every child even when another guard is false.
        values = [self.value(x) for x in args if isinstance(x, tuple)]
        a = values[0]
        h = self.series[args[0]]
        if op in ('lag','mom'):
            n = args[1]
            if len(h) <= n:
                return None
            prev = h[-1-n]
            if op == 'lag':
                return prev
            return None if prev is None or a is None else a-prev
        if op == 'na':
            return a is None
        if op == 'and':
            return all(values)
        if op == 'or':
            return any(values)
        if None in values:
            return None
        if op == 'not':
            return not a
        if op == 'ema':
            n = args[1]
            if node not in self.smoothing:
                if len(h)<n or None in h[-n:]:
                    return None
                self.smoothing[node] = sum(h[-n:])/n
            else:
                last = self.smoothing[node]
                self.smoothing[node] = last + (2/(n+1))*(a-last)
            return self.smoothing[node]
        if op == 'rsi':
            n = args[1]
            if len(h) <= n or None in h[-n-1:]:
                return None
            if node not in self.smoothing:
                changes = [h[i]-h[i-1] for i in range(-n,0)]
                up = sum(max(x,0) for x in changes)/n
                down = sum(max(-x,0) for x in changes)/n
            else:
                up, down = self.smoothing[node]
                up = (up*(n-1)+max(a-h[-2],0))/n
                down = (down*(n-1)+max(h[-2]-a,0))/n
            self.smoothing[node] = up,down
            if down <= 1e-10:
                return 100.0
            return 0.0 if up <= 1e-10 else 100-100/(1+up/down)
        if op in ('highest','lowest','stdev','sma','cci'):
            n = args[1]
            w = h[-n:]
            if len(w)<n or None in w:
                return None
            if op == 'highest':
                return max(w)
            if op == 'lowest':
                return min(w)
            mean = sum(w)/n
            if op == 'sma':
                return mean
            if op == 'cci':
                dev = sum(abs(x-mean) for x in w)/n
                return (a-mean)/(0.015*dev) if dev else None
            return (sum((x-mean)**2 for x in w)/n)**0.5
        b = values[1]
        if op in ('crossover','crossunder'):
            other = self.series[args[1]]
            if len(h)<2 or h[-2] is None or other[-2] is None:
                return False
            if op == 'crossover':
                return a>b and h[-2]<=other[-2]
            return a<b and h[-2]>=other[-2]
        if op == 'div':
            return a/b if b else None
        if op == 'mul':
            return a*b
        if op == 'add':
            return a+b
        if op == 'sub':
            return a-b
        if op == 'avg':
            return (a+b)/2
        return dict(gt=a>b,lt=a<b,ge=a>=b,le=a<=b,eq=a==b)[op]

    def next(self):
        current = (self.position.size>0)-(self.position.size<0)
        target = current
        for entering, side, signal in self.orders_graph:
            if self.value(signal):
                if entering:
                    target = side
                elif current == side and target == side:
                    target = 0
        if current != target:
            if self.percent_size:
                self.order_target_percent(target=target)
            else:
                self.order_target_size(target=target)
"""
