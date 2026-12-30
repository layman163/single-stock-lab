"""Local research library. One updater per desktop server, no trading permissions."""
from copy import deepcopy
from datetime import datetime, timedelta
from threading import Condition, Thread

import alpaca_feed
import marketdata
import public_data

from . import jobs, sources
from .store import Store, TABLES, ROOT, read_json, write_json, stamp


class Library:
    def __init__(self, root=ROOT):
        self.store = Store(root)
        self.file = self.store.root / "updates.json"
        self.state = read_json(self.file)
        self.auto = self.state.setdefault("auto", [])
        self.history = self.state.setdefault("history", {})
        self.condition = Condition()
        self.queue = {}
        self.active = None
        self.current = None
        self.stop = False
        self.thread = Thread(target=self.worker, name="local-features", daemon=True)

    def start(self):
        self.thread.start()
        return self

    def close(self):
        with self.condition:
            self.stop = True
            self.condition.notify_all()
        if self.thread.is_alive():
            self.thread.join(timeout=3)

    def due(self, symbol, task, minutes):
        row = self.history.get(symbol, {}).get(task)
        if not row:
            return True
        last = datetime.fromisoformat(row["at"])
        return sources.now() - last >= timedelta(minutes=minutes if row["ok"] else min(30, minutes))

    def run_one(self, symbol, key, interval, func, *args, force=False):
        if self.stop or not (force or self.due(symbol, key, interval)):
            return
        with self.condition:
            self.active = (symbol, key)
        try:
            ok = bool(func(self.store, *args))
            note = "已更新" if ok else "本次无新记录，保留已有数据"
        except alpaca_feed.AlpacaError as exc:
            ok = False
            note = {"auth": "请连接 Alpaca", "permission": "当前订阅未授权",
                    "rate": "来源限流，稍后重试"}.get(exc.kind, "行情请求未完成")
        except public_data.Unavailable as exc:
            ok, note = False, str(exc)
        except Exception as exc:
            # Avoid logging URLs, provider response bodies and credentials.
            ok, note = False, "本次更新失败，保留已有数据（" + type(exc).__name__ + "）"
        with self.condition:
            self.history.setdefault(symbol, {})[key] = dict(ok=ok, note=note, at=stamp())
            write_json(self.file, self.state)

    def refresh(self, symbol, force=False, only_local=False, backfill=False):
        symbol, currency = marketdata.normalize(symbol)
        def step(key, interval, fn, *args):
            self.run_one(symbol, key, interval, fn, *args, force=force)
        if backfill:
            def pull(store, selected, boats):
                creds, feed = sources.credentials()
                return jobs.hours(store, selected, "boats" if boats else feed or "sip", creds, 365)
            step("overnight", 15, pull, symbol, True)
            step("extended", 15, pull, symbol, False)
            return
        if not only_local:
            step("daily", 180, jobs.prices, symbol, currency)
            if currency == "USD":
                try:
                    creds, feed = sources.credentials()
                except alpaca_feed.AlpacaError:
                    creds, feed = None, None
                if creds:
                    step("overnight", 15, jobs.hours, symbol, "boats", creds)
                    step("extended", 15, jobs.hours, symbol, feed or "sip", creds)
                    step("news", 60, jobs.articles, symbol, creds)
                    for kind in ("quotes", "trades"):
                        step(kind, 180, jobs.tape, symbol, feed or "sip", kind)
                    self.run_one("shared", "sectors", 360, jobs.sectors, creds, feed or "sip",
                                 force=force)
                else:
                    step("overnight", 15, lambda _: sources.credentials())
            else:
                step("news", 180, jobs.articles, symbol, None)
                if currency == "CNY":
                    step("cn_book", 15, jobs.china_book, symbol)
            step("financials", 720, jobs.reports, symbol, currency)
        step("imports", 15, jobs.imports, symbol, currency)
        step("semantics", 60, jobs.semantics, symbol)
        step("peers", 180, jobs.peers, currency)
        if not only_local:
            for series in sources.MACRO:
                self.run_one("shared", series, 720, jobs.macro, series, force=force)

    def worker(self):
        while True:
            with self.condition:
                if self.stop:
                    return
                if not self.queue:
                    for symbol in self.auto:
                        if self.due(symbol, "imports", 15):
                            self.queue[symbol] = "auto"
                if not self.queue:
                    self.condition.wait(45)
                    continue
                symbol = next(iter(self.queue))
                mode = self.queue.pop(symbol)
                self.current = symbol
                self.active = (symbol, "daily")
            try:
                self.refresh(symbol, mode != "auto", mode == "local", mode == "backfill")
            except Exception:
                with self.condition:
                    self.history.setdefault(symbol, {})["imports"] = dict(
                        ok=False, note="无法写入更新记录，请检查本地磁盘。", at=stamp())
            finally:
                with self.condition:
                    self.active = None
                    self.current = None

    def enqueue(self, symbol, mode="auto"):
        symbol = marketdata.normalize(symbol)[0]
        with self.condition:
            if mode == "auto" and (self.active and self.current == symbol
                                   or not self.due(symbol, "imports", 15)):
                return
            if len(self.queue) < 50 and (mode != "auto" or symbol not in self.queue):
                self.queue[symbol] = mode
                self.condition.notify_all()

    def action(self, request):
        if set(request) - {"action", "symbol", "table", "session", "source"}:
            raise ValueError("parameters")
        symbol = marketdata.normalize(request.get("symbol"))[0]
        command = request.get("action")
        if command in ("read", "export"):
            table = request.get("table")
            session = request.get("session")
            source = request.get("source")
            if (not isinstance(table, str) or table not in TABLES
                    or session not in (None, "overnight", "pre", "post")
                    or source not in (None, "Alpaca BOATS", "Alpaca SIP", "Alpaca IEX")
                    or ((source or session) and table not in ("extended", "overnight", "sessions"))):
                raise ValueError("dataset")
            return self.store.query(symbol, table, session, source, command=="export")
        with self.condition:
            if command in ("enable", "disable"):
                if command == "enable" and symbol not in self.auto:
                    if len(self.auto) >= 50:
                        raise ValueError("pool")
                    self.auto.append(symbol)
                    self.enqueue(symbol)
                if command == "disable" and symbol in self.auto:
                    self.auto.remove(symbol)
                    if self.queue.get(symbol) == "auto":
                        self.queue.pop(symbol)
                write_json(self.file, self.state)
            elif command in ("refresh", "local", "backfill"):
                if command == "backfill" and marketdata.normalize(symbol)[1] != "USD":
                    raise ValueError("US only")
                self.enqueue(symbol, command)
            elif command != "status":
                raise ValueError("command")
            running = self.active and self.current == symbol
            return dict(symbol=symbol, auto=symbol in self.auto, busy=bool(running or symbol in self.queue),
                        task=self.active[1] if running else None, tables=self.store.describe(symbol),
                        pool=sorted(set(self.auto) | (set(self.store.catalog) - {"shared"})),
                        updates=deepcopy({**self.history.get("shared",{}), **self.history.get(symbol,{})}))
