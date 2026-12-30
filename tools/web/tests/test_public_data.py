"""Offline fixtures for the market tab. No provider calls or real credentials."""

import csv
from datetime import date, datetime
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed
import alpaca_local
import minute_feed
import public_data as data


USD = dict(symbol="TEST", currency="USD", provider="Alpaca SIP")
CNY = dict(symbol="SH600519", currency="CNY", provider="test")
HKD = dict(symbol="HK00700", currency="HKD", provider="test")
START, END = "2025-01-01", "2025-12-05"


def encoded(obj):
    return json.dumps(obj).encode()


class PublicDataTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.read = self.enterContext(patch.object(data, "_read"))
        self.get = self.enterContext(patch.object(alpaca_feed, "_get"))
        self.creds = ("mock-paper-key", "mock-paper-secret")
        self.credentials = self.enterContext(
            patch.object(alpaca_local, "_read_profile", return_value=(self.creds, "sip", "", False))
        )

    def load(self, kind, quote=USD, end=END):
        return data.load(self.root, kind, quote, START, end)

    def test_paginated_margin_zero_vs_missing_and_invalid_exchange(self):
        row = dict(SCODE="600519", MARKET="沪市", DATE=END + " 00:00:00",
                   RZYE=10000.25, RQYL=0, RZMRE=None, RZCHE=1, RQMCL=0, RQCHL=0)
        def response(item, pages=1):
            return encoded({"success": True, "result": {"pages": pages, "data": [item]}})

        self.read.side_effect = [response(row, 2), response(dict(row, DATE=START), 2)]
        result = self.load("margin", CNY)
        self.assertEqual([r[0] for r in result["rows"]], [END, START])
        self.assertEqual(result["rows"][0][1:4], [10000.25, 0, None])
        self.assertIn("pageNumber=2", self.read.call_args.args[0])
        path = self.root / "margin.csv"
        original = path.read_bytes()
        with path.open(encoding="utf-8-sig", newline="") as stream:
            record = next(csv.DictReader(stream))
        self.assertEqual((record["short_shares"], record["margin_buy_cny"]), ("0", ""))
        self.read.side_effect = None
        for mutation in (
            {"MARKET": "深市"}, {"SCODE": "000001"}, {"DATE": "2025-12-06"},
            {"RQYL": -1}, {"RZYE": "=cmd"}, {"RQMCL": 3.5},
        ):
            self.read.return_value = response(dict(row, **mutation))
            with self.assertRaises(data.Unavailable):
                self.load("margin", CNY)
            self.assertEqual(path.read_bytes(), original)
        self.credentials.assert_not_called()

    def test_holder_announcement_and_loss_are_reported_without_forward_fill(self):
        common = dict(SECUCODE="600519.SH", HOLD_NOTICE_DATE=END, END_DATE="2025-09-30",
                      HOLDER_NUM=9600, TOTAL_A_SHARES=100000, REPORTDATE="2025-09-30",
                      NOTICE_DATE=END, TOTAL_OPERATE_INCOME=3000, PARENT_NETPROFIT=-55,
                      BASIC_EPS=-0.05, MGJYXJJE=None)
        self.read.return_value = encoded({"success": True, "result": {"pages": 1, "data": [common]}})
        self.assertEqual(self.load("holders", CNY)["rows"], [[END, "2025-09-30", 9600, 100000]])
        self.assertEqual(self.load("financials", CNY)["rows"][0][2:], [3000, -55, -0.05, None])
        self.read.return_value = encoded({"result": None, "code": 9201})
        self.assertFalse(self.load("margin", CNY)["rows"])
        self.assertFalse((self.root / "margin.csv").exists())

    def test_nasdaq_settlement_date_and_missing_days_to_cover(self):
        record = dict(settlementDate="11/28/2025", interest="1,230", avgDailyShareVolume="400",
                      daysToCover="999.99")
        records = [record, dict(record, settlementDate="12/15/2025")]
        payload = dict(symbol="TEST", shortInterestTable={"rows": records})
        self.read.return_value = encoded({"data": payload})
        result = self.load("short")
        self.assertEqual(result["rows"], [["2025-11-28", 1230, 400, None]])
        self.read.return_value = encoded({"data": dict(payload, symbol="OTHER")})
        with self.assertRaises(data.Unavailable):
            self.load("short")

    def test_sec_filing_dates_and_duration_matching(self):
        row = dict(form="10-Q", accn="0000000001-25-000001", filed="2025-11-02", end="2025-09-30")
        ytd = dict(row, start=START)
        quarter = dict(row, start="2025-07-01")
        def facts(*rows):
            return {"units": {"USD": rows}}

        us = {
            "Revenues": facts(dict(quarter, val=10), dict(ytd, val=38)),
            "NetIncomeLoss": facts(dict(ytd, val=-3), dict(ytd, val=55, form="10-Q/A")),
            "PaymentsForRepurchaseOfCommonStock": facts(dict(quarter, val=7)),
            "Assets": facts(dict(row, val=111), dict(row, val=888, filed="2025-12-06")),
        }
        tickers = encoded({"0": dict(cik_str=1, ticker="TEST")})
        self.read.side_effect = [tickers, encoded({"cik": 1, "facts": {"us-gaap": us}})]
        result = self.load("financials")
        self.assertEqual(len(result["rows"]), 1)
        values = dict(zip((k for k, _ in result["columns"]), result["rows"][0], strict=True))
        self.assertEqual(values["filed"], row["filed"])
        self.assertEqual(values["period_start"], START)
        self.assertEqual(values["revenue_usd"], 38)
        self.assertEqual(values["net_income_usd"], -3)
        self.assertEqual(values["assets_usd"], 111)
        self.assertIsNone(values["repurchases_usd"])
        self.read.side_effect = [tickers, encoded({"cik": 2, "facts": {"us-gaap": us}})]
        with self.assertRaises(data.Unavailable):
            self.load("financials")

    def test_hkex_total_matches_calls_and_puts_and_date(self):
        report = (
            "STOCK OPTIONS DAILY MARKET REPORT AS AT 05 DEC 2025\nSUMMARY OPEN INTEREST\n"
            "TCH TEST (00700) 1,000 400 600 5,100 2,550 2,550\n"
            "TC1 TEST (00700) 3 1 2 4 2 2\nABC OTHER (00999) 2 1 1 4 2 2\n"
        )
        self.read.return_value = report.encode()
        result = self.load("options", HKD)
        self.assertEqual(result["rows"][0], [END, "TCH", 5100, 2550, 2550, 1000, 400, 600])
        self.assertEqual(len(result["rows"]), 2)
        for invalid in [report.replace("05 DEC", "04 DEC"), report.replace("5,100", "5,101")]:
            self.read.return_value = invalid.encode()
            with self.assertRaises(data.Unavailable):
                self.load("options", HKD)

    def test_sfc_only_follows_dated_official_csv_links(self):
        base = "https://www.sfc.hk/-/media/EN/pdf/spr/2025/12/05/"
        target = base + "Short_Position_Reporting_Aggregated_Data_20251205.csv?rev=ab12"
        index = "".join(f'<a href="{url}"></a>' for url in (
            target, target.replace("www.sfc.hk", "example.org"), target.replace("1205", "1204")
        ))
        rows = "Date,Stock Code,Issuer,Short Shares,Value HK$\n05/12/2025,700,T,200,1200.25\n"
        self.read.side_effect = [index.encode(), rows.encode()]
        self.assertEqual(self.load("short", HKD)["rows"], [[END, 200, 1200.25]])
        self.assertEqual(self.read.call_count, 2)
        self.assertEqual(self.read.call_args.args[0], target)
        self.read.side_effect = [index.encode(), rows.replace("05/12", "04/12").encode()]
        with self.assertRaises(data.Unavailable):
            self.load("short", HKD)

    def sessions(self, day, close=16):
        d = date.fromisoformat(day)
        zone = alpaca_feed._NY
        bounds = (datetime(d.year, d.month, d.day, 9, 30, tzinfo=zone),
                  datetime(d.year, d.month, d.day, close, tzinfo=zone))
        return patch.object(minute_feed, "_sessions", return_value={d: bounds})

    def test_quote_unit_change_dst_and_boundaries(self):
        for day, hour, unit in [("2025-10-31", "19", "round_lots"), (END, "20", "shares")]:
            item = {"t": day + "T" + hour + ":59:59.918273645Z", "bp": 0, "bs": 0, "ap": 40.2,
                    "as": 10, "bx": "", "ax": "Q", "z": "C"}
            self.get.return_value = {"symbol": "TEST", "quotes": [item]}
            with self.sessions(day):
                result = self.load("quotes", end=day)
            self.assertEqual(result["columns"][2][0], "bid_" + unit)
            self.assertEqual(result["rows"], [
                [day + " 15:59:59.918273645", 0, 0, 40.2, 10, None, "Q", "C"]
            ])
            args = self.get.call_args.args
            self.assertEqual(args[0], "/v2/stocks/TEST/quotes")
            self.assertEqual((args[1]["limit"], args[1]["feed"], args[1]["sort"]), (200, "sip", "desc"))
            self.assertTrue(all(s not in str(args[:2]) for s in self.creds))
            self.assertEqual(args[2], self.creds)
            csv_text = (self.root / "quotes.csv").read_text(encoding="utf-8-sig")
            self.assertTrue(all(s not in csv_text + json.dumps(result) for s in self.creds))

    def test_trade_sample_and_missing_entitlement(self):
        item = dict(t=END + "T17:00:00Z", p=40, s=8, x="Q", z="C")
        with self.sessions(END, close=13):
            self.get.return_value = {"symbol": "TEST", "trades": [item] * 201}
            self.assertEqual(len(self.load("trades")["rows"]), 200)
            for mutation in ({"x": "=bad"}, {"t": END + "T19:00:00Z"}, {"p": "NaN"}):
                self.get.return_value = {"symbol": "TEST", "trades": [dict(item, **mutation)]}
                with self.assertRaises(data.Unavailable):
                    self.load("trades")
            self.get.side_effect = alpaca_feed.AlpacaError("permission")
            with self.assertRaisesRegex(data.Unavailable, "权限"):
                self.load("trades")
        self.get.reset_mock()
        self.credentials.return_value = (self.creds, "iex", "", False)
        with self.assertRaisesRegex(data.Unavailable, "相同"):
            self.load("trades")
        with self.assertRaises(data.Unavailable):
            self.load("trades", CNY)
        self.get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
