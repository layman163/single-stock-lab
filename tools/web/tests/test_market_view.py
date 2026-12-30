"""Market activity is optional. It must never change a signal, a fill or a book."""

import csv
from datetime import date, datetime, timedelta
from decimal import Decimal as D
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed
import market_view
import minute_feed
import minute_store
import public_data
import server


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sample_rows(activity=True):
    rows = []
    for i, close in enumerate([10, 11, 10, 8, 10, 12, 13, 10, 9, 11]):
        day = (date(2024, 1, 1) + timedelta(days=i)).isoformat()
        obs = {"activity": [100 + i, close + 0.125]} if activity else {}
        if i == 6:
            obs["FHcontent"] = "每股分配0.1美元"
        rows.append((day, D(close), D(close + 1), D(close - 1), D(close), 1000 + i, obs))
    return rows


class MarketViewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(server, "RUNS", self.root))
        self.enterContext(patch.object(server.marketdata, "cutoff", return_value="2024-01-10"))
        self.provider = self.enterContext(patch.object(server.marketdata, "history"))
        self.request = dict(
            ticker="TEST", rules=["hold", "ma200", "rsi"], start="2024-01-03", end="2024-01-09",
            strategy_params={"ma200": {"period": 2}, "rsi": {"period": 2}},
        )

    def run_daily(self, rows):
        self.provider.return_value = (
            "TEST", rows, {}, "Alpaca SIP", "", "2024-01-10T21:30:00+00:00", False
        )
        return server.run(self.request)

    def same_books(self, a, b):
        for key in ("candles", "volumes", "actions", "rows"):
            self.assertEqual(a["chart"][key], b["chart"][key])
        self.assertEqual(a["curves"], b["curves"])
        self.assertEqual(a["fills"], b["fills"])
        self.assertEqual(a["meta"]["results"], b["meta"]["results"])
        for name in ("daily.csv", "fills.csv", "cycles.csv"):
            self.assertEqual(
                (self.root / a["id"] / name).read_bytes(),
                (self.root / b["id"] / name).read_bytes(),
            )

    def test_activity_is_observational_and_excludes_warmup_and_future_bars(self):
        old = self.run_daily(sample_rows(False))
        rows = sample_rows()
        rows[3][-1]["activity"] = [0, None]
        rows[4][-1]["activity"] = [None, 10.125]
        new = self.run_daily(rows)
        self.same_books(old, new)
        self.assertEqual(new["chart"]["activity"], [r[-1]["activity"] for r in rows[2:9]])
        self.assertEqual(old["chart"]["activity"], [[None, None]] * 7)
        self.assertEqual(new["chart"]["volumes"], list(range(1002, 1009)))
        exported = read_rows(self.root / new["id"] / "market.csv")
        self.assertEqual([r["bar_start"] for r in exported], new["dates"])
        self.assertEqual((exported[1]["trade_count"], exported[1]["vwap"]), ("0", ""))
        self.assertEqual((exported[2]["trade_count"], exported[2]["vwap"]), ("", "10.125"))
        self.assertEqual(exported[4]["dividend"], "0.1")
        self.assertEqual(set(new["market_sources"]), {"short", "financials", "quotes", "trades"})
        self.assertNotIn("activity", json.dumps(new["meta"]))
        for row, candle in zip(exported, new["chart"]["candles"], strict=True):
            self.assertEqual([float(row[k]) for k in ("open", "close", "low", "high")], candle)

    def test_reverse_split_scales_vwap_only(self):
        rows = sample_rows()
        rows[6][-1]["hgcgContent"] = "每2股合并成1股"
        for i in range(6, len(rows)):
            d, op, high, low, close, v, fields = rows[i]
            rows[i] = (d, op * 2, high * 2, low * 2, close * 2, v, fields)
        result = self.run_daily(rows)
        self.assertEqual(result["chart"]["activity"][0], [102, 20.25])
        self.assertEqual(result["chart"]["activity"][4], [106, 13.125])
        self.assertEqual(result["chart"]["volumes"][0], 1002)

    def test_legacy_minute_rows_keep_same_trading_results(self):
        self.provider.return_value = ("TEST", sample_rows(), {}, "Alpaca IEX", "", "offline", False)
        labels = ["2024-01-08 15:55", "2024-01-09 09:30", "2024-01-09 09:35", "2024-01-09 09:40"]
        raw = [(s, D(x), D(x + 1), D(x - 1), D(x), 60) for s, x in zip(labels, [10, 11, 9, 8])]
        activity = [(*r, [i, 9.05]) for i, r in enumerate(raw)]
        req = dict(self.request, start="2024-01-09", timeframe="5Min")
        with patch.object(minute_store, "load", side_effect=[
            (rows, "Alpaca IEX", "", "offline", True) for rows in (raw, activity)
        ]):
            legacy, result = server.run(req), server.run(req)
        self.same_books(legacy, result)
        exported = read_rows(self.root / result["id"] / "market.csv")
        self.assertEqual([row["bar_start"] for row in exported], labels[1:])
        self.assertEqual([row["trade_count"] for row in exported], ["1", "2", "3"])
        self.assertTrue(all(row["source"] == "Alpaca IEX" for row in exported))
        self.assertEqual(legacy["chart"]["activity"], [[None, None]] * 3)

    def test_optional_tables_are_bound_to_the_result_and_allowlisted_in_zip(self):
        result = self.run_daily(sample_rows())
        folder = self.root / result["id"]
        query = dict(id=result["id"], dataset="short")
        for forged in [
            dict(query, id="../abc"), dict(query, dataset="../short"), dict(query, dataset="margin"),
            dict(query, ticker="AAPL"), dict(query, dataset=[]), dict(query, url="https://unused"),
        ]:
            with self.assertRaises(server.Invalid):
                server.observations(forged)
        keep = {p.name: p.read_bytes() for p in folder.iterdir()}
        source = public_data.Table("Nasdaq", "", [("date", "日期")], [["2024-01-06"]])
        with patch.object(public_data, "_fetch", return_value=source) as fetch:
            item = server.observations(query)
        fetch.assert_called_once_with("short", result["meta"]["quote"], "2024-01-03", "2024-01-09")
        self.assertEqual(item["rows"], source.rows)
        self.assertEqual(read_rows(folder / "short.csv")[0]["date"], "2024-01-06")
        self.assertTrue(all((folder / name).read_bytes() == raw for name, raw in keep.items()))
        (folder / "other.csv").write_text("unknown file", encoding="utf-8")
        handler = object.__new__(server.Handler)
        with patch.object(handler, "send_bytes") as send:
            handler.download(result["id"], "report.zip")
            with zipfile.ZipFile(io.BytesIO(send.call_args.args[0])) as archive:
                self.assertIn("market.csv", archive.namelist())
                self.assertIn("short.csv", archive.namelist())
                self.assertNotIn("other.csv", archive.namelist())
            with self.assertRaises(FileNotFoundError):
                handler.download(result["id"], "other.csv")

    def test_demo_and_csv_cannot_trigger_online_requests(self):
        csv_data, _ = server.marketdata.as_csv(
            "TEST", sample_rows(), "USD", {}, "2024-01-01", "2024-01-10", []
        )
        for content in (None, csv_data):
            result = server.run(dict(
                prices=content, rules=["hold"], _activity={"2024-01-01": [1, 2]}
            ))
            self.assertEqual(result["market_sources"], {})
            self.assertNotIn("activity", result["chart"])
            rows = read_rows(self.root / result["id"] / "market.csv")
            self.assertTrue(all(r["trade_count"] == r["vwap"] == "" for r in rows))
            with self.assertRaises(server.Invalid):
                server.observations({"id": result["id"], "dataset": "short"})
        self.provider.assert_not_called()


class ActivityTests(unittest.TestCase):
    def test_missing_invalid_and_zero_fields(self):
        self.assertEqual(alpaca_feed.activity({"n": 0, "vw": D("12.25")}), [0, 12.25])
        for invalid in (None, True, -1, 1.5, "10", 2**53):
            self.assertEqual(alpaca_feed.activity({"n": invalid}), [None, None])
        for invalid in (0, "NaN", "Inf", "-3.1", True, []):
            self.assertEqual(alpaca_feed.activity({"n": 12, "vw": invalid}), [12, None])
        self.assertEqual(market_view._clean([False, float("nan")], 1), [None, None])

    def test_hourly_merge_across_pages_and_early_close(self):
        zone = alpaca_feed._NY
        day = date(2024, 11, 29)
        bounds = (datetime(2024, 11, 29, 9, 30, tzinfo=zone), datetime(2024, 11, 29, 13, tzinfo=zone))
        def bar(clock, n, price, volume):
            return dict(t=f"{day}T{clock}:00Z", o=10, h=15, l=8, c=11, v=volume, n=n, vw=price)

        pages = [
            {"symbol": "TEST", "bars": [bar("14:30", 10, 10, 100)]},
            {"symbol": "TEST", "bars": [
                bar("15:00", 12, 14, 300), bar("15:30", None, 11, 10),
                bar("16:00", 13, None, 20), bar("17:30", 4, 12, 70), bar("18:00", 999, 10, 99),
            ]},
        ]
        with patch.object(minute_feed, "_sessions", return_value={day: bounds}), \
                patch.object(alpaca_feed, "_pages", return_value=pages), \
                patch.object(alpaca_feed, "_now", return_value=bounds[1] + timedelta(hours=1)):
            args = "TEST", str(day), str(day), ("mock", "mock"), "iex", 60
            bars = minute_feed.load(*args, include_activity=True)
            self.assertEqual([r[:6] for r in bars], minute_feed.load(*args))
        self.assertEqual([r[0][-5:] for r in bars], ["09:30", "10:30", "12:30"])
        self.assertEqual([r[6] for r in bars], [[22, 13], [None, None], [4, 12]])
        self.assertEqual([r[5] for r in bars], [400, 30, 70])

    def test_legacy_minute_cache_is_enriched_only_on_exact_price_and_volume_match(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(minute_store, "DB_PATH", root / "history.sqlite3"))
        fetch = self.enterContext(patch.object(minute_store, "_fetch_us"))
        day = "2024-01-02"
        args = "TEST", "USD", [day], "5Min", "Alpaca SIP"
        old = [(day + time, D(1), D(2), D(1), D(1), 50) for time in (" 09:30", " 09:35")]
        fetch.return_value = old
        self.assertEqual(minute_store.load(*args)[0], old)
        fetch.side_effect = minute_store.PeriodError("offline")
        self.assertEqual(minute_store.load(*args)[0], old)
        fetch.side_effect = None
        fetch.return_value = [(*old[0], [40, 1.2]), (*old[1][:5], 99, [27, 1.4])]
        updated = [(*old[0], [40, 1.2]), (*old[1], [None, None])]
        self.assertEqual(minute_store.load(*args)[0], updated)
        fetch.reset_mock()
        self.assertEqual(minute_store.load(*args)[0], updated)
        fetch.assert_not_called()

    def test_incremental_fetch_upgrades_legacy_rows_in_the_same_run(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(minute_store, "DB_PATH", root / "history.sqlite3"))
        fetch = self.enterContext(patch.object(minute_store, "_fetch_us"))
        first, second = "2024-01-02", "2024-01-03"
        old = (first + " 09:30", D(1), D(2), D(1), D(1), 50)
        new = (second + " 09:30", *old[1:], [12, 1.2])
        for fail, symbol in [(False, "TEST"), (True, "OTHER")]:
            upgrade = minute_store.PeriodError("offline") if fail else [(*old, [10, 1.1])]
            fetch.side_effect = [[old], [new], upgrade]
            minute_store.load(symbol, "USD", [first], "5Min", "Alpaca SIP")
            rows = minute_store.load(symbol, "USD", [first, second], "5Min", "Alpaca SIP")[0]
            self.assertEqual(rows, [old if fail else (*old, [10, 1.1]), new])


if __name__ == "__main__":
    unittest.main()
