"""Fixed extensions to the original adapter, retaining its exact historical output."""

from pine_runtime_template import TEMPLATE

STATE_TEMPLATE = (
    TEMPLATE.split("    def next(self):")[0].replace(
        "def compute(self, node):", "def basic(self, node):"
    )
    + """
    recurrences, layers, quantity, bracket = EXTRA_GRAPH

    def compute(self, node):
        op, *args = node
        d = self.data
        if op == 'date':
            return d.datetime.date(0).toordinal()
        if op == 'previous':
            return self.saved[args[0]]
        if op == 'average_price':
            return self.position.price if self.position else None
        if op in ('tr','true_range'):
            if len(self)==1:
                return d.high[0]-d.low[0] if op=='true_range' else None
            return max(d.high[0],d.close[-1])-min(d.low[0],d.close[-1])
        if op not in ('choose','barssince','valuewhen','nz','min','max','atr','stoch','pivothigh','pivotlow'):
            return self.basic(node)
        vals = [self.value(x) for x in args if isinstance(x,tuple)]
        a = vals[0]
        if op == 'choose':
            return vals[1] if a else vals[2]
        if op == 'nz':
            return vals[1] if a is None else a
        if op == 'valuewhen':
            if a:
                self.smoothing[node] = vals[1]
            return self.smoothing.get(node)
        if op == 'barssince':
            if a:
                self.smoothing[node] = len(self)
            return len(self)-self.smoothing[node] if node in self.smoothing else None
        if None in vals:
            return None
        if op in ('min','max'):
            return min(vals) if op=='min' else max(vals)
        n = args[-1]
        h = self.series[args[0]]
        if op == 'atr':
            if len(h)<n:
                return None
            self.smoothing[node] = (self.smoothing[node]*(n-1)+a)/n if node in self.smoothing else sum(h[-n:])/n
            return self.smoothing[node]
        if op == 'stoch':
            hi = self.series[args[1]][-n:]
            lo = self.series[args[2]][-n:]
            if len(hi)<n or None in hi or None in lo:
                return None
            span = max(hi)-min(lo)
            return 100*(a-min(lo))/span if span else None
        left,right = args[1:]
        if len(h)<left+right+1:
            return None
        x = h[-right-1]
        before,after = h[-left-right-1:-right-1],h[-right:]
        if op=='pivothigh':
            return x if x>=max(before) and x>max(after) else None
        return x if x<=min(before) and x<min(after) else None

    def next(self):
        if len(self)==1:
            self.saved = [None]*len(self.recurrences)
            self.protection = None
        future = [self.value(x) for x in self.recurrences]
        current = (self.position.size>0)-(self.position.size<0)
        target = current
        for entering,side,signal in self.orders_graph:
            if self.value(signal):
                if entering:
                    if self.layers>1 and self.position.size < self.layers*self.quantity:
                        self.buy(size=self.quantity)
                    target = side
                elif current == side and target == side:
                    target = 0
        if self.bracket:
            stop,limit = [self.value(x) for x in self.bracket]
            if not current:
                self.protection = None
            elif self.protection is None and stop is not None and limit is not None:
                self.protection = self.sell(size=self.position.size,exectype=bt.Order.Stop,price=stop)
                self.sell(size=self.position.size,exectype=bt.Order.Limit,price=limit,oco=self.protection)
        if current != target and (self.layers==1 or target==0):
            if self.percent_size:
                self.order_target_percent(target=target)
            else:
                self.order_target_size(target=target*self.quantity)
        self.saved = future
"""
)
