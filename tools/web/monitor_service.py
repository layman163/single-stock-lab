"""Persistent, local-only observation of closed bars. No broker or order APIs."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from threading import Event, RLock, Thread
from copy import deepcopy
import json
import re
import secrets
import sqlite3
import subprocess
import sys
import time

import alpaca_local
import marketdata
import monitor_clock as clock
import monitor_feed
import monitor_signal
import strategy_params
from market_timing import SIP_DELAY_MINUTES
from minute_store import LABELS, PeriodError

UTC = timezone.utc
DB = Path(__file__).resolve().parents[2] / "private" / "monitor" / "watch.sqlite3"
name_for = monitor_signal.name_for
_GRACE = timedelta(minutes=35)


def desktop(title, message):
    """Only app-generated text, passed as data. macOS controls actual presentation."""
    if sys.platform != "darwin":
        return False
    script = (
        "on run argv\n display notification (item 2 of argv) with title (item 1 of argv)\nend run"
    )
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-e", script, "--", title, message],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=6,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _config(body):
    tickers = body.get("tickers")
    tf = body.get("timeframe")
    if not isinstance(tickers, list) or not tickers:
        raise PeriodError("请输入至少一个股票代码。")
    if not isinstance(tf, str) or tf not in LABELS:
        raise PeriodError("请选择有效的 K 线周期。")
    try:
        symbols = list(dict.fromkeys(marketdata.normalize(x) for x in tickers))
    except marketdata.QuoteError as exc:
        raise PeriodError(str(exc)) from None
    params = body.get("strategy_params")
    if not isinstance(params, dict) or not params:
        raise PeriodError("至少选择一个提醒策略。")
    values = strategy_params.resolve({"timeframe": tf, "strategy_params": params}, params.keys())
    options = dict(timeframe=tf, params=values, desktop=body.get("desktop", False))
    if type(options["desktop"]) is not bool:
        raise PeriodError("通知方式无效。")
    for key in ("start_date", "end_date", "begin", "finish"):
        v = body.get(key, "")
        try:
            if not isinstance(v, str):
                raise ValueError
            if v:
                if key.endswith("date"):
                    if date.fromisoformat(v).isoformat() != v:
                        raise ValueError
                elif not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", v):
                    raise ValueError
        except ValueError:
            raise PeriodError("请检查日期与时段格式。") from None
        options[key] = v
    if options["end_date"] and options["end_date"] < options["start_date"]:
        raise PeriodError("结束日期不能早于开始日期。")
    if bool(options["begin"]) != bool(options["finish"]) or options["begin"] > options["finish"]:
        raise PeriodError("请同时填写起止时刻，结束时刻不能早于开始时刻。")
    feed = body.get("feed", "iex")
    if feed not in ("iex", "sip"):
        raise PeriodError("请选择 IEX 或 SIP。")
    result = []
    for ticker, currency in symbols:
        us = currency == "USD" and tf != "1Day"
        if us and not alpaca_local.status()["configured"]:
            raise PeriodError("请先在右上角连接 Alpaca，再添加美股分时监控。")
        delay = 30 if tf == "1Day" else SIP_DELAY_MINUTES if us and feed == "sip" else 0
        result.append(
            dict(
                options,
                ticker=ticker,
                currency=currency,
                feed=feed if us else "",
                delay=delay,
                zone=str(clock.zone(currency)),
            )
        )
    return result


def _next(job, now):
    result = clock.next_check(
        job["currency"],
        job["timeframe"],
        now,
        job["delay"],
        job["begin"],
        job["finish"],
        job["start_date"],
        job["end_date"],
    )
    return result.timestamp() if result else None


def _local(job, now):
    return now.astimezone(clock.zone(job["currency"]))


def _stamp(job, now):
    return _local(job, now).strftime("%Y-%m-%d %H:%M:%S")


def _lag(job):
    return timedelta(minutes=job["delay"], seconds=clock.BUFFER_SECONDS)


def _close(job, due):
    return datetime.fromtimestamp(due, UTC) - _lag(job)


def _boundary(job):
    return max(job["start"][:16], job.get("not_before", "")[:16], job["state"].get("last_end", ""))


def _gap(job, due, source):
    stamp = _stamp(job, _close(job, due))[:16]
    job["gap"] = f"{stamp} 的{source}未在重试期内补齐，该时段的提醒可能不完整。"


def _remaining(job, due, now):
    """Discard expired deadlines, never the more recent closes behind them."""
    if due is not None and due <= (now - _GRACE).timestamp():
        _gap(job, due, "行情")
        return _next(job, now - _GRACE)
    return due


def _coverage(job, rows, now):
    """Return a safe evaluation boundary and the earliest unresolved deadline.

    A worker may wake up several closes late, or cross a close during the
    fetch. Only commit a chronological prefix so that retrying never consumes
    a scheduled decision twice. No quote is inferred from the calendar.
    """
    lag = _lag(job)
    until = _stamp(job, now - lag)[:16]
    if job["end_date"]:
        until = min(until, job["end_date"] + " 23:59")
    due = job["due"]
    if due > now.timestamp():
        return until, due, ""

    boundary = _boundary(job)
    count = job["state"].get("count", 0)
    markets = [p for k, p in strategy_params.leaves(job["params"]) if k == "market"]
    monthly = bool(markets) and markets[0]["mode"] == "calendar"
    ref = rows.get("reference", ())
    marks = {b.day for b in ref if b.month_end} if monthly else {t for t, _ in ref}
    latest = max(marks, default="")
    zone = clock.zone(job["currency"])

    def pending(deadline, source, interior=False):
        stamp = _stamp(job, _close(job, deadline))[:16]
        # A missing interior print can be a real no-trade slot, especially
        # on IEX. Retry the affected range once before moving past it.
        if deadline <= (now - _GRACE).timestamp() or (
            interior and stamp <= job.get("retried_through", "")
        ):
            _gap(job, deadline, source)
            return None
        if interior:
            job["retried_through"] = until
        prefix = _stamp(job, _close(job, deadline) - timedelta(minutes=1))[:16]
        return prefix, deadline, f"等待行情源补齐 {stamp} 的{source}。"

    for end, label, bar in zip(rows["ends"], rows["labels"], rows["bars"], strict=True):
        if end <= boundary or end > until:
            continue
        if job["begin"] and not job["begin"] <= end[11:16] <= job["finish"]:
            continue
        close = datetime.fromisoformat(end).replace(tzinfo=zone).astimezone(UTC)
        actual = (close + lag).timestamp()
        if due is not None and actual > due:
            # A long gap can include both expired slots and recent ones
            # worth retrying. Skip neither a recoverable slot nor real bars.
            due = _remaining(job, due, now)
        if due is not None and actual > due:
            wait = pending(due, "收盘 K 线", interior=True)
            if wait:
                return wait
        # Only require a matching benchmark on a member's actual decision
        # close. Members of different combinations may have different clocks.
        if markets:
            required = (
                bar.month_end if monthly else any(count % p["interval"] == 0 for p in markets)
            )
            stamp = bar.day if monthly else label
            if required and stamp not in marks:
                wait = pending(actual, "同期基准行情", interior=latest > stamp)
                if wait:
                    return wait
        count += 1
        if due is not None and actual >= due:
            due = _next(job, close + lag)

    due = _remaining(job, due, now)
    if due is not None and due <= now.timestamp():
        return pending(due, "收盘 K 线")
    return until, due, ""


def _new(cfg, now):
    wait = _lag(cfg)
    try:
        due = _next(cfg, now + wait)
    except (OverflowError, ValueError) as exc:
        if isinstance(exc, PeriodError):
            raise
        raise PeriodError("请检查监控日期和时段。") from None
    if not due:
        raise PeriodError(f"{cfg['ticker']} 的区间内没有未来的 K 线收盘，请调整日期或时段。")
    start = max(_stamp(cfg, now), cfg["start_date"] + " 00:00:00" if cfg["start_date"] else "")
    # Take one baseline snapshot immediately for today's tasks; future tasks
    # never poll a quote until their first requested close.
    future = cfg["start_date"] > _stamp(cfg, now)[:10]
    return dict(
        cfg,
        id=secrets.token_hex(10),
        version=1,
        status="active",
        start=start,
        created=now.timestamp(),
        due=due,
        check_at=due if future else now.timestamp(),
        provider="",
        notes=[],
        error="",
        last_check=None,
        state={},
        failures=0,
    )


def _fingerprint(job):
    keys = ("ticker", "timeframe", "feed", "params", "begin", "finish", "start_date", "end_date")
    return json.dumps({k: job[k] for k in keys}, sort_keys=True)


class WatchService:
    def __init__(self, path=DB, *, fetch=None, send=None, now=None):
        self.lock = RLock()
        self.wakeup = Event()
        self.stopped = Event()
        self.fetch = fetch or monitor_feed.get_series
        self.send = send or desktop
        self.now = now or (lambda: datetime.now(UTC))
        self.running = set()
        self.thread = None
        self.tested = 0
        path = Path(path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=8)
        with self.db:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS watches (id TEXT PRIMARY KEY, record TEXT NOT NULL)"
            )
            self.db.execute("""CREATE TABLE IF NOT EXISTS alerts (
              seq INTEGER PRIMARY KEY AUTOINCREMENT, watch TEXT NOT NULL, rule TEXT NOT NULL,
              stamp TEXT NOT NULL, record TEXT NOT NULL, seen INTEGER DEFAULT 0,
              UNIQUE(watch,rule,stamp))""")
        self.jobs = {k: json.loads(v) for k, v in self.db.execute("SELECT id,record FROM watches")}

        # Preserve the originally scheduled bar across upgrades, even if it
        # became eligible while the service was offline. Keep alert history.
        with self.db:
            for job in self.jobs.values():
                if (
                    job["feed"] != "sip"
                    or job["currency"] != "USD"
                    or job["timeframe"] == "1Day"
                    or job["status"] == "done"
                    or job["delay"] == SIP_DELAY_MINUTES
                ):
                    continue
                shift = (SIP_DELAY_MINUTES - job["delay"]) * 60
                job["delay"] = SIP_DELAY_MINUTES
                if job["due"] is not None:
                    previous = job["due"]
                    job["due"] += shift
                    if job["check_at"] is not None and job["check_at"] <= previous:
                        job["check_at"] = min(job["check_at"], job["due"])
                self._put(job)

    def start(self):
        if self.thread:
            return
        self.thread = Thread(target=self._loop, name="stock-monitor", daemon=True)
        self.thread.start()

    def close(self):
        self.stopped.set()
        self.wakeup.set()
        if self.thread:
            self.thread.join(timeout=3)
        with self.lock:
            self.db.close()

    def _put(self, job):
        self.db.execute("INSERT OR REPLACE INTO watches VALUES (?,?)", (job["id"], _json(job)))
        self.jobs[job["id"]] = job

    def snapshot(self):
        with self.lock:
            items = []
            for job in sorted(self.jobs.values(), key=lambda j: -j["created"]):
                item = {
                    k: v
                    for k, v in job.items()
                    if k not in ("state", "version", "failures", "retried_through")
                }
                state = job["state"]
                item.update(
                    last_end=state.get("last_end", ""),
                    price=state.get("close"),
                    checking=job["id"] in self.running,
                    waiting=state.get("waiting", []),
                    names={k: name_for(k, p) for k, p in job["params"].items()},
                )
                items.append(item)
            rows = self.db.execute(
                "SELECT seq,record,seen FROM alerts ORDER BY seq DESC LIMIT 100"
            ).fetchall()
            total = self.db.execute("SELECT COUNT(*) FROM alerts WHERE seen=0").fetchone()[0]
            return dict(
                items=items,
                alerts=[dict(json.loads(s), seq=n, seen=bool(r)) for n, s, r in rows],
                unread=total,
                mac=sys.platform == "darwin",
                time=self.now().timestamp(),
            )

    def action(self, body):
        action = body.get("action")
        now = self.now()
        if action == "add":
            jobs = [_new(cfg, now) for cfg in _config(body)]
            with self.lock, self.db:
                existing = {_fingerprint(j) for j in self.jobs.values() if j["status"] != "done"}
                if any(_fingerprint(j) in existing for j in jobs):
                    raise PeriodError("相同的监控任务已存在，请检查列表或恢复已暂停的任务。")
                for job in jobs:
                    self._put(job)
        elif action == "read":
            seq = body.get("through")
            if type(seq) is not int or not 0 <= seq < 2**63:
                raise PeriodError("无效的提醒编号。")
            with self.lock, self.db:
                self.db.execute("UPDATE alerts SET seen=1 WHERE seq<=?", (seq,))
        elif action == "test":
            with self.lock:
                if time.monotonic() - self.tested < 5:
                    raise PeriodError("请稍候再测试。")
                self.tested = time.monotonic()
            if not self.send(
                "Single Stock Lab · 测试通知", "桌面提醒已连接。这是测试消息，不是交易信号。"
            ):
                raise PeriodError("系统未接受测试通知，请检查 macOS 通知设置。")
        elif action in ("pause", "resume", "delete", "check", "desktop"):
            key = body.get("id")
            with self.lock, self.db:
                if not isinstance(key, str) or key not in self.jobs:
                    raise PeriodError("任务不存在，请刷新页面。")
                job = deepcopy(self.jobs[key])
                if action == "delete":
                    self.db.execute("DELETE FROM watches WHERE id=?", (key,))
                    del self.jobs[key]
                else:
                    if action == "pause" and job["status"] == "active":
                        job.update(status="paused", check_at=None)
                    elif action == "resume" and job["status"] == "paused":
                        due = _next(job, now + _lag(job))
                        if not due:
                            raise PeriodError("该任务已过期，请新建监控。")
                        # Continue the same simulated position without sending paused-period events.
                        job.update(
                            status="active",
                            due=due,
                            check_at=now.timestamp(),
                            error="",
                            failures=0,
                            not_before=_stamp(job, now),
                        )
                    elif action == "check" and job["status"] == "active":
                        if key in self.running:
                            raise PeriodError("正在检查，请稍候。")
                        if job.get("last_check") and now.timestamp() - job["last_check"] < 5:
                            raise PeriodError("刚刚检查过，请稍候再试。")
                        job.update(check_at=now.timestamp())
                    elif action == "desktop" and type(body.get("enabled")) is bool:
                        job.update(desktop=body["enabled"])
                    else:
                        raise PeriodError("当前状态下无法执行此操作。")
                    job["version"] += 1
                    self._put(job)
        else:
            raise PeriodError("未知监控操作。")
        self.wakeup.set()
        return self.snapshot()

    def _loop(self):
        pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="quotes")
        try:
            while not self.stopped.is_set():
                self.wakeup.clear()
                with self.lock:
                    todo = sorted(
                        (
                            j
                            for j in self.jobs.values()
                            if j["status"] == "active"
                            and j["id"] not in self.running
                            and j["check_at"] <= self.now().timestamp()
                        ),
                        key=lambda j: j["check_at"],
                    )
                    for job in todo[: max(0, 3 - len(self.running))]:
                        self.running.add(job["id"])
                        pool.submit(self._work, deepcopy(job))
                    # Sleep until the scheduled second, without spinning when all workers are busy.
                    timeout = 2.0
                    if len(self.running) < 3:
                        upcoming = [
                            j["check_at"]
                            for j in self.jobs.values()
                            if j["status"] == "active" and j["id"] not in self.running
                        ]
                        if upcoming:
                            timeout = max(0.0, min(timeout, min(upcoming) - self.now().timestamp()))
                self.wakeup.wait(timeout)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def _current(self, job):
        return (
            not self.stopped.is_set()
            and self.jobs.get(job["id"], {}).get("version") == job["version"]
        )

    def _work(self, job):
        try:
            self.check(job)
        except Exception as exc:
            # Never log remote responses, HTTP headers or user-supplied data.
            with self.lock:
                if self._current(job):
                    prev = deepcopy(self.jobs[job["id"]])
                    error = (
                        str(exc) if isinstance(exc, PeriodError) else "行情检查失败，请检查数据源。"
                    )
                    prev["failures"] += 1
                    delay = min(600, 30 * (2 ** min(5, prev["failures"] - 1)))
                    retry = self.now().timestamp() + delay
                    if prev["due"] > self.now().timestamp():
                        retry = prev["due"]
                    prev.update(error=error, last_check=self.now().timestamp(), check_at=retry)
                    self._put_after_error(prev)
        finally:
            with self.lock:
                self.running.discard(job["id"])
                self.wakeup.set()

    def _put_after_error(self, job):
        # Do not continue polling a failed feed all night after a missed close.
        now = self.now()
        due = _remaining(job, job["due"], now)
        if due is None or due > now.timestamp():
            job.update(due=due, check_at=due, status="active" if due else "done")
        else:
            job["due"] = due
            job["check_at"] = min(job["check_at"], due + _GRACE.total_seconds())
        with self.db:
            self._put(job)

    def check(self, job):
        now = self.now()
        rows = self.fetch(
            job["ticker"],
            job["timeframe"],
            job["params"],
            now,
            feed=job["feed"] or None,
            since=_boundary(job),
        )
        if not rows["ends"]:
            raise PeriodError("尚未取得已收盘 K 线。")
        current = self.now()
        local, due, pending = _coverage(job, rows, current)
        state, signals = monitor_signal.evaluate(
            rows,
            job["params"],
            job["state"],
            job["currency"],
            job["timeframe"],
            job["start"],
            local,
            begin=job["begin"],
            finish=job["finish"],
            not_before=job.get("not_before", ""),
        )
        zone = clock.zone(job["currency"])
        job.update(
            last_check=current.timestamp(),
            state=state,
            provider=rows["provider"],
            notes=list(rows.get("notes", [])),
            error=pending,
            failures=0,
            due=due,
            check_at=due,
            status="active" if due else "done",
        )
        calendar_note = clock.calendar_note(job["currency"], _local(job, current).date())
        if calendar_note and calendar_note not in job["notes"]:
            job["notes"].append(calendar_note)
        # A slow provider may not have completed the bar at the first poll.
        if pending:
            if rows.get("pending_daily"):
                retry = _close(job, due).timestamp() + 31 * 60
                job["check_at"] = max(current.timestamp() + 30, retry)
            else:
                delta = current.timestamp() - due
                retry = current.timestamp() + (15 if delta < 90 else 60 if delta < 300 else 180)
                if job.get("retried_through", "") >= _stamp(job, _close(job, due))[:16]:
                    retry = current.timestamp() + 15
                job["check_at"] = min(retry, _next(job, current) or retry)
            job["check_at"] = min(job["check_at"], due + _GRACE.total_seconds())
        confirmed_ends = set()
        if monitor_feed.use_monthly(job["params"]):
            confirmed_ends = {t for t, b in zip(rows["ends"], rows["bars"]) if b.month_end}
        fresh = []
        with self.lock:
            if not self._current(job):
                return
            with self.db:
                for signal in signals:
                    end = signal["end"]
                    if end <= max(job["start"], job.get("not_before", ""))[:16]:
                        continue
                    if (job["end_date"] and end[:10] > job["end_date"]) or (
                        job["begin"] and not job["begin"] <= end[11:16] <= job["finish"]
                    ):
                        continue
                    bar = datetime.fromisoformat(end).replace(tzinfo=zone)
                    delay = max(30, job["delay"]) if end in confirmed_ends else job["delay"]
                    age = current.timestamp() - bar.timestamp() - delay * 60
                    p = job["params"][signal["rule"]]
                    item = dict(
                        signal,
                        ticker=job["ticker"],
                        zone=job["zone"],
                        currency=job["currency"],
                        timeframe=job["timeframe"],
                        provider=job["provider"],
                        delay=delay,
                        detected=current.timestamp(),
                        watch=job["id"],
                        late=age > 180,
                        name=name_for(signal["rule"], p),
                        params=p,
                    )
                    cursor = self.db.execute(
                        "INSERT OR IGNORE INTO alerts(watch,rule,stamp,record) VALUES(?,?,?,?)",
                        (job["id"], signal["rule"], end, _json(item)),
                    )
                    if cursor.rowcount and not item["late"]:
                        fresh.append(item)
                self._put(job)
        if fresh and job["desktop"]:
            stamp = fresh[-1]["end"]
            latest = [e for e in fresh if e["end"] == stamp]
            parts = [("买入" if e["side"] == "buy" else "卖出") + " · " + e["name"] for e in latest]
            title = f"{job['ticker']} · {LABELS[job['timeframe']]} · 模拟信号"
            message = f"{stamp} 收盘 {latest[-1]['price']:g} · {job['provider']}\n" + "，".join(
                parts
            )
            try:
                sent = self.send(title, message)
            except Exception:
                sent = False
            if not sent:
                with self.lock:
                    if self._current(job):
                        with self.db:
                            job["notes"].append("桌面通知发送失败，信号已保存在网页提醒中。")
                            self._put(job)
