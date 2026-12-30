"""Integration tests with a synthetic provider, an isolated DB and no keychain."""

from datetime import date, timedelta
from decimal import Decimal as D
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alpaca_feed as api
import alpaca_local as local
import marketdata as market
import barstore
import keystore

SAMPLE = ("local-mock-key", "local-mock-secret")


class ProviderTests(unittest.TestCase):
    def setUp(self):
        for key, value in {
            "_initialized": True,
            "_credentials": None,
            "_feed": None,
            "_source": "none",
            "_state": "missing",
            "_message": "",
            "_retry_at": 0,
        }.items():
            self.enterContext(patch.object(local, key, value))
        for name in ("read", "write", "clear"):
            self.enterContext(patch.object(keystore, name))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(barstore, "DB_PATH", root / "test.sqlite3"))
        self.enterContext(patch.object(market, "CACHE", root / "old"))
        self.legacy = self.enterContext(patch.object(market, "_existing_history"))
        self.legacy.return_value = (
            "mock",
            [],
            {},
            "original",
            "",
            "2025-02-01T00:00:00+00:00",
            True,
        )
        self.validate = self.enterContext(patch.object(api, "validate", return_value="sip"))
        self.remote = self.enterContext(patch.object(api, "load", side_effect=self.provider))

    def provider(self, symbol, start, last, credentials, feed):
        assert credentials == SAMPLE
        start = max(date.fromisoformat(start), date(2025, 1, 2))
        end = date.fromisoformat(last)
        rows = []
        while start <= end:
            if start.weekday() < 5:
                rows.append((start.isoformat(), D("10"), D("12"), D("8"), D("11"), 100, {}))
            start += timedelta(days=1)
        return rows, {}, feed

    def connect(self, remember=False):
        result = local.configure(
            dict(action="connect", key_id=SAMPLE[0], secret=SAMPLE[1], remember=remember)
        )
        self.assertEqual(result["state"], "verified")
        self.assertTrue(all(k not in json.dumps(result) for k in SAMPLE))

    def test_read_only_feed_reflects_verified_sessions(self):
        self.assertIsNone(local.verified_feed())
        self.connect()
        self.assertEqual(local.verified_feed(), "sip")
        local.configure({"action": "disconnect"})
        self.assertIsNone(local.verified_feed())

    def test_first_download_cache_and_increment(self):
        self.connect()
        first = market.history("AAPL", "USD", "2025-02-03")
        self.assertFalse(first[-1])
        self.assertEqual(first[3], "Alpaca SIP")
        self.assertEqual(self.remote.call_args.args[1], "2016-01-01")
        again = market.history("AAPL", "USD", "2025-02-03")
        self.assertTrue(again[-1])
        self.assertEqual(again[1], first[1])
        self.assertEqual(self.remote.call_count, 1)
        fresh = market.history("AAPL", "USD", "2025-02-04")
        self.assertEqual(self.remote.call_args.args[1:3], ("2025-01-20", "2025-02-04"))
        self.assertEqual(fresh[1][:-1], first[1])
        self.assertEqual(fresh[1][-1][0], "2025-02-04")
        self.legacy.assert_not_called()
        self.assertTrue(all(s.encode() not in barstore.DB_PATH.read_bytes() for s in SAMPLE))

    def test_existing_provider_routing(self):
        self.assertEqual(market.history("AAPL", "USD", "2025-02-03")[3], "original")
        self.connect()
        for args in [("SH600519", "CNY", False), ("HK00700", "HKD", False), ("SPX", "USD", True)]:
            self.assertEqual(market.history(*args[:2], "2025-02-03", args[2])[3], "original")
        self.remote.assert_not_called()

    def test_old_daily_cache_refreshes_once_and_keeps_activity(self):
        self.connect()
        end = "2025-02-03"
        old, pay, note = self.provider("AAPL", "2025-01-02", end, SAMPLE, "sip")
        barstore.update("AAPL", "sip", old, pay, note, end)
        enriched = [(*row[:-1], {"activity": [123, 10.5]}) for row in old]
        self.remote.side_effect = None
        self.remote.return_value = (enriched, pay, note)
        for _ in range(2):
            _, rows, *_ = market.history("AAPL", "USD", end)
            self.assertEqual(rows, enriched)
        self.remote.assert_called_once()
        self.assertEqual(self.remote.call_args.args[1], "2016-01-01")

    def test_auth_failure_does_not_replace_working_key(self):
        self.connect(True)
        keystore.write.assert_called_once_with(*SAMPLE, "sip")
        self.validate.side_effect = api.AlpacaError("auth")
        with self.assertRaisesRegex(local.SettingsError, "身份验证"):
            local.configure(
                dict(
                    action="connect", key_id="bad-test-key", secret="bad-test-secret", remember=True
                )
            )
        self.assertEqual(keystore.write.call_count, 1)
        self.assertEqual(market.history("AAPL", "USD", "2025-02-03")[3], "Alpaca SIP")
        local.configure(dict(action="disconnect"))
        keystore.clear.assert_called_once()
        self.assertEqual(market.history("AAPL", "USD", "2025-02-03")[3], "original")

    def test_network_failure_retains_cache_and_warns(self):
        self.connect()
        first = market.history("AAPL", "USD", "2025-02-03")
        self.remote.side_effect = api.AlpacaError("rate")
        stale = market.history("AAPL", "USD", "2025-02-04")
        self.assertTrue(stale[-1])
        self.assertEqual(stale[1], first[1])
        self.assertIn("上限", stale[4])
        other = market.history("MSFT", "USD", "2025-02-04")
        self.assertEqual(other[3], "original")
        self.assertIn("Alpaca", other[4])
        self.assertEqual(self.remote.call_count, 2)

    def test_iex_entitlement_and_session_only(self):
        self.validate.return_value = "iex"
        self.connect()
        self.assertEqual(market.history("AAPL", "USD", "2025-02-03")[3], "Alpaca IEX")
        self.assertEqual(self.remote.call_args.kwargs["feed"], "iex")
        keystore.write.assert_not_called()
        local.configure(dict(action="disconnect"))
        keystore.clear.assert_not_called()


if __name__ == "__main__":
    unittest.main()
