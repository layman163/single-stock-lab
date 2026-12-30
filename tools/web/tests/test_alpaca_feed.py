"""Offline tests. HTTPSConnection is replaced before any provider call."""

from datetime import datetime
from decimal import Decimal
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed as feed

KEYS = ("test-id", "test-secret")
FIRST = "2024-03-08"
LAST = "2024-03-12"


def bar(day, value=100):
    return {
        "t": day + ("T05:00:00Z" if day <= FIRST else "T04:00:00Z"),
        "o": value,
        "h": value + 1,
        "l": value - 1,
        "c": value,
        "v": 1024,
    }


def bars(*items, token=None):
    return {
        "symbol": "AAPL",
        "bars": items or [bar(FIRST), bar("2024-03-11"), bar(LAST)],
        "next_page_token": token,
    }


def actions(token=None, **items):
    return {"corporate_actions": items, "next_page_token": token}


class AlpacaTests(unittest.TestCase):
    def setUp(self):
        self.proxies = self.enterContext(patch.object(feed, "getproxies", return_value={}))
        self.factory = self.enterContext(patch.object(feed, "HTTPSConnection"))
        self.con = self.factory.return_value
        self.clock = self.enterContext(patch.object(feed, "_now"))
        self.clock.return_value = datetime(2024, 3, 13, 11, 0, tzinfo=feed._NY)

    def replies(self, *items):
        responses = []
        for item in items:
            status, obj = item if isinstance(item, tuple) else (200, item)
            response = io.BytesIO(json.dumps(obj).encode())
            response.status = status
            responses.append(response)
        self.con.getresponse.side_effect = responses

    def query(self, i):
        return parse_qs(urlsplit(self.con.request.call_args_list[i].args[1]).query)

    def load(self, **options):
        return feed.load("AAPL", FIRST, LAST, KEYS, **options)

    def test_market_data_tunnel(self):
        self.proxies.return_value = {"https": "http://proxy.example:8080"}
        with patch.object(feed, "proxy_bypass", return_value=False):
            self.assertIs(feed._connection(), self.con)
        self.factory.assert_called_once_with("proxy.example", 8080, timeout=10)
        self.con.set_tunnel.assert_called_once_with("data.alpaca.markets", 443)

    def test_paginated_raw_history_and_dividends(self):
        dividend = dict(
            id="ordinary",
            symbol="AAPL",
            ex_date=LAST,
            payable_date="2024-03-28",
            process_date="2024-03-28",
            rate=0.28,
            currency="USD",
        )
        self.replies(
            bars(bar(FIRST), token="a+1=2"),
            bars(bar("2024-03-11"), bar(LAST), bar("2024-03-13")),
            actions(token="b?", cash_dividends=[dividend]),
            actions(
                cash_dividends=[dict(dividend, rate=0.01, id="special")],
                forward_splits=[dict(symbol="AAPL", old_rate=1, new_rate=4, ex_date="2024-03-11")],
            ),
        )
        rows, payments, note = self.load()
        self.assertEqual(len(rows), 3)
        self.assertIsInstance(rows[0][1], Decimal)
        self.assertEqual(rows[1][-1], {"hgcgContent": "每1股拆分成4股"})
        self.assertEqual(rows[2][-1], {"FHcontent": "每股分配0.29美元"})
        self.assertEqual(payments, {LAST: ("2024-03-28", "Alpaca")})
        self.assertIn("SIP", note)
        self.assertEqual(self.query(0)["start"], ["2024-03-08T05:00:00Z"])
        self.assertEqual(self.query(0)["end"], ["2024-03-13T04:00:00Z"])
        self.assertEqual(self.query(0)["adjustment"], ["raw"])
        self.assertEqual(self.query(0)["timeframe"], ["1Day"])
        self.assertEqual(self.query(1)["page_token"], ["a+1=2"])
        self.assertEqual(self.query(3)["page_token"], ["b?"])
        for i, call in enumerate(self.con.request.call_args_list):
            self.assertEqual(self.factory.call_args_list[i].args[0], "data.alpaca.markets")
            method, target = call.args
            self.assertEqual(method, "GET")
            path = "/v2/stocks/AAPL/bars" if i < 2 else "/v1/corporate-actions"
            self.assertEqual(urlsplit(target).path, path)
            self.assertNotIn(KEYS[0], target)
            self.assertNotIn(KEYS[1], target)
            self.assertEqual(call.kwargs["headers"]["APCA-API-KEY-ID"], KEYS[0])
            self.assertEqual(call.kwargs["headers"]["APCA-API-SECRET-KEY"], KEYS[1])

    def test_trade_count_and_vwap_survive_corporate_actions(self):
        self.replies(
            bars(
                dict(bar(FIRST), n=0, vw=None),
                dict(bar("2024-03-11"), n=109, vw=100.66),
                dict(bar(LAST), n=90, vw=100.18),
            ),
            actions(
                forward_splits=[dict(symbol="AAPL", old_rate=1, new_rate=2, ex_date="2024-03-11")],
                cash_dividends=[dict(symbol="AAPL", ex_date=LAST, currency="USD", rate=0.2)],
            ),
        )
        rows, _, _ = self.load()
        self.assertEqual([r[-1]["activity"] for r in rows], [[0, None], [109, 100.66], [90, 100.18]])
        self.assertIn("hgcgContent", rows[1][-1])
        self.assertIn("FHcontent", rows[2][-1])

    def test_reverse_split_and_no_unrequested_feed_switch(self):
        self.replies(
            bars(),
            actions(reverse_splits=[dict(symbol="AAPL", old_rate=5, new_rate=1, ex_date=LAST)]),
        )
        rows, _, note = self.load(feed="iex")
        self.assertEqual(rows[-1][-1], {"hgcgContent": "每5股合并成1股"})
        self.assertIn("IEX", note)
        self.assertEqual(self.query(0)["feed"], ["iex"])

    def test_completed_sessions_only_and_sip_time_bound(self):
        self.clock.return_value = datetime(2024, 3, 12, 16, 29, tzinfo=feed._NY)
        self.replies(bars(), actions())
        self.assertEqual(self.load()[0][-1][0], "2024-03-11")
        self.clock.return_value = datetime(2024, 3, 12, 16, 30, tzinfo=feed._NY)
        self.replies(bars(), actions())
        self.assertEqual(self.load()[0][-1][0], LAST)
        self.assertEqual(self.query(2)["end"], ["2024-03-12T20:14:55Z"])

    def test_validate_requires_both_endpoints(self):
        self.replies(bars(), actions())
        self.assertEqual(feed.validate(KEYS), "sip")
        self.assertEqual(self.con.request.call_count, 2)
        self.replies(bars(), (403, {"message": "subscription does not permit SIP"}))
        with self.assertRaises(feed.AlpacaError) as err:
            feed.validate(KEYS)
        self.assertEqual(err.exception.kind, "permission")
        self.assertFalse(err.exception.sip_restricted)
        self.assertEqual(self.con.request.call_count, 4)

    def test_iex_only_for_explicit_sip_subscription_error_during_validation(self):
        blocked = (
            403,
            {"code": 42210000, "message": "subscription does not permit querying recent SIP data"},
        )
        self.replies(blocked, bars(), actions())
        self.assertEqual(feed.validate(KEYS), "iex")
        self.assertEqual(self.query(0)["feed"], ["sip"])
        self.assertEqual(self.query(1)["feed"], ["iex"])
        self.replies(blocked)
        with self.assertRaises(feed.AlpacaError) as err:
            self.load()
        self.assertTrue(err.exception.sip_restricted)

    def test_errors_are_sanitized_and_redirects_are_not_followed(self):
        for status, kind in (
            (401, "auth"),
            (403, "permission"),
            (429, "rate"),
            (500, "unavailable"),
            (302, "unavailable"),
            (422, "data"),
        ):
            with self.subTest(status=status):
                self.replies((status, {"message": KEYS[1], "location": "https://example.invalid/"}))
                with self.assertRaises(feed.AlpacaError) as err:
                    feed.validate(KEYS)
                self.assertEqual(err.exception.kind, kind)
                self.assertNotIn(KEYS[1], repr(err.exception))
        self.assertEqual(self.con.request.call_count, 6)
        self.con.getresponse.side_effect = OSError(KEYS[1])
        with self.assertRaises(feed.AlpacaError) as err:
            self.load()
        self.assertNotIn(KEYS[1], str(err.exception))
        self.assertEqual(err.exception.kind, "unavailable")

    def test_invalid_inputs_never_issue_requests(self):
        for sym, creds, kind in [
            ("../foo", KEYS, "data"),
            ("AAPL", ("key", "bad\nsecret"), "auth"),
        ]:
            with self.assertRaises(feed.AlpacaError) as err:
                feed.load(sym, FIRST, LAST, creds)
            self.assertEqual(err.exception.kind, kind)
        with self.assertRaises(feed.AlpacaError):
            self.load(feed="otc")
        self.factory.assert_not_called()

    def test_invalid_payloads_are_rejected(self):
        for payload, kind in [
            ((dict(bars(), symbol="WRONG"),), "data"),
            ((dict(bars(), bars=[]),), "empty"),
            ((bars(bar(FIRST), bar(FIRST)),), "data"),
            ((bars(dict(bar(FIRST), l=201), bar(LAST)),), "data"),
            ((bars(token="same"), bars(bar("2024-03-13"), token="same")), "data"),
            ((bars(), {}), "data"),
            (
                (
                    bars(),
                    actions(
                        cash_dividends=[dict(symbol="AAPL", rate=1, ex_date=LAST, currency="JPY")]
                    ),
                ),
                "data",
            ),
            (
                (
                    bars(),
                    actions(
                        cash_dividends=[
                            dict(symbol="AAPL", rate=1, ex_date=LAST, payable_date=FIRST)
                        ]
                    ),
                ),
                "data",
            ),
        ]:
            with self.subTest(payload=payload):
                self.replies(*payload)
                with self.assertRaises(feed.AlpacaError) as err:
                    self.load()
                self.assertEqual(err.exception.kind, kind)


if __name__ == "__main__":
    unittest.main(verbosity=2)
