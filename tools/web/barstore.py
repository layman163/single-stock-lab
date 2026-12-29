"""Local, feed-specific Alpaca daily history. Monetary values stay in decimal text."""

from contextlib import closing, contextmanager
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sqlite3

DB_PATH = Path(__file__).resolve().parents[2] / "cache" / "alpaca" / "daily.sqlite3"


def _key(symbol, feed):
    if not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9.-]{0,14}", symbol):
        raise ValueError("股票代码无效。")
    if feed not in ("sip", "iex"):
        raise ValueError("请指定实际使用的 Alpaca 行情源。")
    return symbol.upper(), feed


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("行情日期须为 YYYY-MM-DD。")
    return date.fromisoformat(value).isoformat()


@contextmanager
def _connection(write=False):
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        # Serialize validation and replacement; read both tables in one snapshot.
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if write:
            db.execute("""CREATE TABLE IF NOT EXISTS series (
                symbol TEXT NOT NULL, feed TEXT NOT NULL CHECK(feed IN ('sip','iex')),
                fetched TEXT NOT NULL, cutoff TEXT NOT NULL, note TEXT NOT NULL,
                PRIMARY KEY(symbol, feed)) WITHOUT ROWID""")
            db.execute("""CREATE TABLE IF NOT EXISTS bars (
                symbol TEXT NOT NULL, feed TEXT NOT NULL, day TEXT NOT NULL,
                open TEXT NOT NULL, high TEXT NOT NULL, low TEXT NOT NULL, close TEXT NOT NULL,
                volume INTEGER NOT NULL CHECK(volume >= 0),
                event TEXT NOT NULL, payment TEXT,
                PRIMARY KEY(symbol, feed, day),
                FOREIGN KEY(symbol, feed) REFERENCES series(symbol, feed)) WITHOUT ROWID""")
        yield db


def get(symbol, feed):
    key = _key(symbol, feed)
    if not Path(DB_PATH).exists():
        return None
    with _connection() as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='series'"
        ).fetchone():
            return None
        meta = db.execute(
            "SELECT fetched,cutoff,note FROM series WHERE symbol=? AND feed=?", key
        ).fetchone()
        if meta is None:
            return None
        rows, pay = [], {}
        for day, op, high, low, close, volume, event, payment in db.execute(
            """SELECT day,open,high,low,close,volume,event,payment FROM bars
               WHERE symbol=? AND feed=? ORDER BY day""",
            key,
        ):
            rows.append(
                (
                    day,
                    Decimal(op),
                    Decimal(high),
                    Decimal(low),
                    Decimal(close),
                    volume,
                    json.loads(event),
                )
            )
            if payment:
                pay[day] = (payment, "Alpaca")
    if not rows:
        return None
    fetched, cutoff, note = meta
    return dict(rows=rows, pay=pay, fetched=fetched, cutoff=cutoff, note=note)


def _validate(rows, pay, start, cutoff):
    if not isinstance(pay, dict) or rows is None:
        raise ValueError("日线或股息数据格式无效。")
    records = []
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 7:
            raise ValueError("日线字段不完整。")
        day, op, high, low, close, volume, event = row
        if not start <= _date(day) <= cutoff or (records and records[-1][0] >= day):
            raise ValueError("日线日期越界、重复或未按时间升序排列。")
        try:
            prices = [Decimal(str(v)) for v in (op, high, low, close)]
        except InvalidOperation as exc:
            raise ValueError(f"{day} 价格格式无效。") from exc
        op, high, low, close = prices
        if (
            not all(v.is_finite() for v in prices)
            or not 0 < low <= min(op, close) <= max(op, close) <= high
        ):
            raise ValueError(f"{day} 开高低收价格异常。")
        if type(volume) is not int or not 0 <= volume < 2**63:
            raise ValueError(f"{day} 成交量须为非负整数。")
        if not isinstance(event, dict):
            raise ValueError(f"{day} 公司行动格式无效。")
        try:
            payload = json.dumps(event, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{day} 公司行动数据异常。") from exc
        payment = None
        if day in pay:
            item = pay[day]
            if (
                not isinstance(item, (tuple, list))
                or len(item) != 2
                or item[1] != "Alpaca"
                or _date(item[0]) < day
            ):
                raise ValueError(f"{day} 股息支付日或数据来源无效。")
            payment = item[0]
        records.append((day, *map(str, prices), volume, payload, payment))
    if not records:
        raise ValueError("没有可写入的日线，已保留原行情。")
    return records


def update(symbol, feed, rows, pay, note, cutoff, replace_from=None):
    """Replace a series or refresh its inclusive tail. Return the committed fetch timestamp."""
    key = _key(symbol, feed)
    cutoff = _date(cutoff)
    start = _date(replace_from) if replace_from is not None else "0001-01-01"
    if start > cutoff or not isinstance(note, str):
        raise ValueError("日线更新时间范围或备注无效。")
    records = _validate(rows, pay, start, cutoff)
    incoming = {r[0] for r in records}
    overlap = start if replace_from is not None else records[0][0]
    with _connection(write=True) as db:
        previous = db.execute("SELECT cutoff FROM series WHERE symbol=? AND feed=?", key).fetchone()
        if previous and previous[0] > cutoff:
            raise ValueError("本次数据早于已保存的行情，已保留原行情。")
        existing = db.execute(
            "SELECT day FROM bars WHERE symbol=? AND feed=? AND day>=?", (*key, overlap)
        )
        for (day,) in existing:
            if day not in incoming:
                raise ValueError(f"本次行情缺少已有交易日 {day}，已保留原行情。")
        fetched = datetime.now().astimezone().isoformat(timespec="microseconds")
        db.execute(
            """INSERT INTO series(symbol,feed,fetched,cutoff,note) VALUES(?,?,?,?,?)
                   ON CONFLICT(symbol,feed) DO UPDATE SET fetched=excluded.fetched,
                   cutoff=excluded.cutoff, note=excluded.note""",
            (*key, fetched, cutoff, note),
        )
        db.execute(
            "DELETE FROM bars WHERE symbol=? AND feed=? AND day BETWEEN ? AND ?",
            (*key, start, cutoff),
        )
        db.executemany(
            """INSERT INTO bars(symbol,feed,day,open,high,low,close,volume,event,payment)
                          VALUES(?,?,?,?,?,?,?,?,?,?)""",
            ((*key, *r) for r in records),
        )
    return fetched
