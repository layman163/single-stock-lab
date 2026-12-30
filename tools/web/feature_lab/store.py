"""Local columnar snapshots with one writer and no user-provided SQL or paths."""
import csv
import io
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import RLock

import duckdb
import pandas as pd

from . import sources

ROOT = Path(__file__).resolve().parents[3] / "data" / "feature_lab"
VERSION = 1
TABLES = {
    "daily": ("日线特征", "day"), "bars": ("原始日线", "day"),
    "extended": ("盘前与盘后 · 5 分钟", "time_ny"), "overnight": ("隔夜 · 5 分钟", "time_ny"),
    "sessions": ("分时段统计", "day"), "financials": ("财报与增长", "disclosed"),
    "hk_reports": ("港股财务摘要", "period_end"),
    "cn_book": ("沪深五档快照", "time_cn"),
    "semantics": ("文本语义向量", "published_utc"),
    "valuation": ("每日估值", "day"), "quotes": ("最优报价", "time_ny"),
    "trades": ("逐笔成交", "time_ny"), "depth": ("多档盘口", "time_ny"),
    "news": ("新闻与事件", "available_utc"), "relations": ("供应链关系", "disclosed"),
    "peers": ("同市场排名", "day"), "sectors": ("行业 ETF 对比", "day"),
    "sector_prices": ("行业 ETF 复权价", "day"),
    **{k: (v, "day") for k, v in sources.MACRO.items()}
}
GLOBAL = {"sectors", "sector_prices", *sources.MACRO}


def stamp():
    return sources.alpaca._utc(sources.now())


def atomic(path, write):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as fh:
        temp = Path(fh.name)
    try:
        write(temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, obj):
    atomic(path, lambda t: t.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding="utf8"))


def read_json(path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    return {}


def connect():
    return duckdb.connect(config={"threads": 2, "autoinstall_known_extensions": False,
                                  "autoload_known_extensions": False})


class Store:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.lock = RLock()
        self.catalog = read_json(self.root / "catalog.json")
        (self.root / "inbox").mkdir(parents=True, exist_ok=True)

    def path(self, symbol, table):
        if table not in TABLES or not re.fullmatch(r"[A-Z][A-Z0-9]{0,9}(?:\.[A-Z])?", symbol):
            raise ValueError("invalid key")
        # Prefix prevents collisions with reserved Windows names, e.g. CON.
        return self.root / table / ("shared.parquet" if table in GLOBAL else f"s-{symbol}.parquet")

    def read(self, symbol, table):
        file = self.path(symbol, table)
        with self.lock:
            if not file.exists():
                return pd.DataFrame()
            with connect() as db:
                return db.read_parquet(str(file)).df()

    def save(self, symbol, table, data):
        file = self.path(symbol, table)
        if data.empty:
            return
        col = TABLES[table][1]
        data = data.copy().sort_values(col, kind="stable").reset_index(drop=True)
        data["feature_version"] = VERSION
        if "fetched_utc" not in data:
            data["fetched_utc"] = stamp()
        meta = dict(rows=len(data), first=str(data[col].iloc[0]), last=str(data[col].iloc[-1]),
                    saved=stamp(), version=VERSION)
        if "source" in data:
            meta["sources"] = [str(x)[:64] for x in data.source.dropna().unique()[:6]]
        def write(temp):
            with connect() as db:
                db.from_df(data).write_parquet(str(temp), compression="zstd")
                if db.read_parquet(str(temp)).count("*").fetchone()[0] != len(data):
                    raise ValueError("incomplete parquet")
        with self.lock:
            atomic(file, write)
            self.catalog.setdefault("shared" if table in GLOBAL else symbol, {})[table] = meta
            write_json(self.root / "catalog.json", self.catalog)

    def merge(self, symbol, table, data, keys):
        if data.empty:
            return
        data = data.copy()
        data["fetched_utc"] = stamp()
        with self.lock:
            old = self.read(symbol, table)
            if not old.empty:
                if table == "news":
                    old["article_id"] = old.article_id.astype(str)
                data = pd.concat([old, data], ignore_index=True)
            if table == "relations":
                data = data.sort_values("disclosed",kind="stable").drop_duplicates(keys,keep="last")
                data["degree"] = (~data.counterparty.duplicated()).cumsum()
            self.save(symbol, table, data.drop_duplicates(keys, keep="last"))

    def describe(self, symbol):
        with self.lock:
            return {k: dict(title=TABLES[k][0], **v) for k, v in
                    {**self.catalog.get(symbol, {}), **self.catalog.get("shared", {})}.items()
                    if k in TABLES and self.path(symbol, k).is_file()}

    def records(self, symbol, table, session=None, source=None, until=None):
        data = self.read(symbol, table)
        if data.empty:
            return data
        for field, value in (("session", session), ("source", source)):
            if value:
                data = data[data[field] == value]
        if until is not None:
            # Historical joins must opt into time-stamped series.
            if "available_utc" not in data:
                raise ValueError("no as-of time")
            t = pd.Timestamp(until)
            if t.tzinfo is None:
                raise ValueError("timezone required")
            data = data[pd.to_datetime(data.available_utc, utc=True) <= t]
        return data

    def query(self, symbol, table, session=None, source=None, export=False):
        data = self.records(symbol, table, session, source)
        if export:
            # Do not execute provider text as formulas when opened in a spreadsheet.
            def safe(value):
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                    return "'" + value
                return value
            buf = io.StringIO(newline="")
            writer = csv.writer(buf)
            writer.writerow(data.columns)
            for row in data.itertuples(index=False, name=None):
                writer.writerow(["" if pd.isna(x) else safe(x) for x in row])
            return buf.getvalue().encode("utf-8-sig")
        part = data.drop(columns=["body"], errors="ignore").tail(300).iloc[::-1]
        result = json.loads(part.to_json(orient="split", index=False, force_ascii=False))
        key = TABLES[table][1]
        return dict(result, count=len(data), first=None if data.empty else str(data[key].iloc[0]),
                    last=None if data.empty else str(data[key].iloc[-1]))
