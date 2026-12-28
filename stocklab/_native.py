"""Isolated worker for stocklab.lumibot_check. Executed as a script only."""

import json
import os
from pathlib import Path
import sys
from datetime import datetime, timedelta
from decimal import Decimal as D

if __name__ != "__main__":
    raise ImportError("Run with --verify-lumibot instead of importing the worker.")


def offline(core):
    for k in list(os.environ):
        if k.upper() not in {
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "LOCALAPPDATA",
            "HOMEDRIVE",
            "HOMEPATH",
            "USERPROFILE",
            "TEMP",
            "TMP",
            "PATH",
            "PATHEXT",
            "PROGRAMDATA",
            "NUMBER_OF_PROCESSORS",
            "PROCESSOR_ARCHITECTURE",
            "PYTHONUTF8",
            "PYTHONDONTWRITEBYTECODE",
            "LANG",
            "TZ",
            "TERM",
        }:
            os.environ.pop(k, None)
    work = Path.cwd()
    os.environ.update(
        IS_BACKTESTING="true",
        LUMIBOT_DISABLE_DOTENV="1",
        LUMIBOT_DISABLE_DOTENV_LOCAL="1",
        LUMIBOT_TELEMETRY="false",
        LUMIBOT_LOG_LEVEL="ERROR",
        LUMIBOT_CACHE_FOLDER=str(work / "cache"),
        MPLCONFIGDIR=str(work / "mpl"),
        MPLBACKEND="Agg",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MODE="backtest",
        LUMIBOT_DISABLE_PROGRESS_BAR="true",
        NO_COLOR="1",
    )

    def no_net(event, args):
        if event in (
            "socket.connect",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.bind",
            "socket.sendto",
            "urllib.Request",
            "subprocess.Popen",
            "os.system",
            "os.startfile",
        ):
            raise RuntimeError("This offline backtest does not use " + event)

    sys.addaudithook(no_net)
    if core:
        sys.path.insert(0, core)


offline(os.environ.get("STOCKLAB_LUMIBOT_CORE"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import pytz
from lumibot import __version__
from lumibot.entities import Asset, Data
from lumibot.data_sources import PandasData
from lumibot.backtesting import BacktestingBroker
from lumibot.strategies import Strategy
from lumibot.traders import Trader
from stocklab.ledger import Ledger, cents, quote
from stocklab.market import Bar
from stocklab.lumibot_check import digest


class OfflineTrader(Trader):
    def run_all(self, **kwargs):
        if not self.backtest or not self.is_backtest_broker or len(self._strategies) != 1:
            raise ValueError("Only a single historical backtest is permitted.")
        s = self._strategies[0]
        if type(s.broker) is not BacktestingBroker or type(s.broker.data_source) is not PandasData:
            raise RuntimeError("Expected PandasData and BacktestingBroker only")
        s.verify_backtest_inputs(s.backtesting_start, s.backtesting_end)
        self._set_logger()
        self._init_pool()
        try:
            self._start_pool()
            self._join_pool()
            return self._collect_analysis()
        finally:
            s.broker.cleanup_streams()


if __version__ != "4.6.144":
    raise RuntimeError("Expected LumiBot 4.6.144, found " + __version__)
tz = pytz.timezone("America/New_York")


def asof(s):
    return tz.localize(datetime.fromisoformat(s))


class HistoricalStrategy(Strategy):
    def initialize(self, sym, rows, states, rule, bp, capital, rate):
        if (
            type(self.broker) is not BacktestingBroker
            or type(self.broker.data_source) is not PandasData
        ):
            raise RuntimeError("Only the historical LumiBot broker with local bars is allowed")
        self.sleeptime = "1D"
        self.instrument = Asset(sym)
        self.tape = rows
        self.states = states
        self.account = Ledger(capital, rows[0].day, rule, bp, rate)
        self.pending_fill = None
        self.audited_orders = []
        self.marked = 0
        self.error = None
        self.fees = bp
        source = self.broker.data_source
        # The raw CSV publishes the split on the first ex-split trading date.
        ratios = {b.day: b.split for b in rows if b.split != 1}
        source.get_yesterday_stock_splits = lambda assets, quote=None: {
            a: ratios.get(self.get_datetime().date().isoformat(), 1) for a in assets
        }
        source.should_apply_stock_splits_to_positions = lambda asset, quote=None: True
        # LumiBot calls this hook for every fill when no generic fee schedule is supplied.
        source.calculate_backtest_trade_cost = (
            lambda order, price, quantity=None: D(
                quote(int(quantity or order.quantity), float(price), bp)[1]
            )
            / 100
        )

    def _journal_order_action(self, orders, *, operation, **kw):
        if (
            not self.is_backtesting
            or type(self.broker) is not BacktestingBroker
            or operation != "submit"
        ):
            raise RuntimeError("Only historical submits are supported.")
        self.audited_orders.append((self.get_datetime().date().isoformat(), orders))
        return None

    def _update_cash_with_dividends(self):
        # Value receivables on the ex date and make cash available on the actual payment date.
        return None

    def reconcile(self):
        if self.pending_fill is None:
            return
        i, b, order = self.pending_fill
        if order is not None:
            if not order.is_filled():
                raise RuntimeError(f"No simulated fill on {b.day}: {order.status}")
            price = float(order.get_fill_price())
            q = int(order.quantity) * (1 if order.is_buy_order() else -1)
            assert self.audited_orders[-1][0] == b.day and order is self.audited_orders[-1][1]
            assert str(order.asset.symbol) == self.instrument.symbol
            assert sum(float(t.quantity) for t in order.transactions) == abs(q)
            fee = cents(order.trade_cost or 0)
            # Timestamp the actual session from the submitted market order. On this daily
            # data path the callback can be delivered at the next engine iteration.
            self.account.trade(i, b, q, price, fee)
        self.account.mark(b)
        expected = self.account.cash + sum(self.account.sales.values())
        if abs(float(self.cash) * 100 - expected) > 0.51001:
            raise AssertionError((b.day, "engine cash cents", float(self.cash) * 100, expected))
        if abs(float(self.cash) * 100 - expected) > 1e-5:
            self._set_cash_position(expected / 100)
        self.pending_fill = None
        self.marked += 1

    def on_trading_iteration(self):
        self.reconcile()
        i = self.marked + 1
        today = self.get_datetime().date().isoformat()
        if i >= len(self.tape) or self.tape[i].day != today:
            raise RuntimeError((today, i, len(self.tape)))
        b = self.tape[i]
        payment = self.account.advance(i, b)
        if payment:
            self._set_cash_position(float(self.cash) + payment / 100)
        p = self.get_position(self.instrument)
        units = int(p.quantity) if p else 0
        if units != self.account.shares:
            raise AssertionError((today, "position", units, self.account.shares))
        # Only yesterday's completed signal and today's open are used, never today's close.
        q = self.account.size(self.states[i - 1], self.tape[i - 1], b)
        ticket = None
        if q:
            ticket = self.create_order(self.instrument, abs(q), "buy" if q > 0 else "sell")
            self.submit_order(ticket)
        self.pending_fill = i, b, ticket

    def on_strategy_end(self):
        self.reconcile()
        p = self.get_position(self.instrument)
        assert int(p.quantity if p else 0) == self.account.shares

    def on_bot_crash(self, error):
        self.error = error


def engine(sym, rows, sg, rule, bp, capital, rate):
    frame = pd.DataFrame(
        [(b.op, b.high, b.low, b.close, b.volume) for b in rows],
        columns=["open", "high", "low", "close", "volume"],
        index=pd.DatetimeIndex([b.day for b in rows], tz=tz),
    )
    a = Asset(sym)
    series = Data(a, frame, timestep="day")
    params = dict(sym=sym, rows=rows, states=sg, rule=rule, bp=bp, capital=capital, rate=rate)
    result, s = HistoricalStrategy.run_backtest(
        PandasData,
        asof(rows[0].day),
        asof(rows[-1].day) + timedelta(hours=23),
        budget=capital / 100,
        sleeptime="1D",
        benchmark_asset=None,
        name="Audit" + sym + rule,
        trader_class=OfflineTrader,
        analyze_backtest=False,
        auto_adjust=False,
        risk_free_rate=0.0,
        parameters=params,
        pandas_data=[series],
        save_tearsheet=False,
        show_tearsheet=False,
        show_plot=False,
        save_logfile=False,
        save_stats_file=False,
        show_progress_bar=False,
        quiet_logs=True,
        should_backup_variables_to_database=False,
        should_send_summary_to_discord=False,
    )
    if s.error:
        raise s.error
    assert len(s.account.path) == len(rows), (sym, rule, "incomplete", s.marked, len(rows))
    assert len(s.audited_orders) == len(s.account.fills)
    return s.account.verify()


task = json.load(sys.stdin)
task["rows"] = tuple(Bar(*row) for row in task["rows"])
result = engine(**task)
print("STOCKLAB_OK=" + digest(result))
