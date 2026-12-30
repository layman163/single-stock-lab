"""Feature storage and trading-clock checks. No external service or real keys."""
import csv
from datetime import date, datetime, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
from feature_lab import Library, jobs, model, sources
from feature_lab.store import Store


def sample(n=70, name="AAA"):
    days = pd.bdate_range("2024-01-02", periods=n)
    data = []
    for i, d in enumerate(days):
        day = d.date().isoformat()
        p = 100.0 + i
        data.append(dict(symbol=name, day=day, currency="USD", source="TEST", close=p,
                         open=p, high=p+1, low=p-1, volume=500+i, split=1, dividend=0,
                         vwap=None, available_utc=sources.close_time(day,"USD"),
                         raw_event="{}", payment="null", raw_prices=json.dumps([p,p+1,p-1,p])))
    return pd.DataFrame(data)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lib = Library(self.root)
        self.store = self.lib.store

    def test_causal_windows_split_and_missing_turnover(self):
        p = sample()
        short = model.daily(p[:30])
        p.loc[30:, ["open","close","high","low"]] /= 2.0
        p.loc[30:, "volume"] *= 2
        p.loc[30, "split"] = 2
        d = model.daily(p)
        pd.testing.assert_frame_equal(short, d.iloc[:30], check_dtype=False)
        self.assertTrue(d.turnover_vwap.isna().all())
        self.assertTrue(d.momentum_20[:20].isna().all())
        self.assertAlmostEqual(d.momentum_20[20], 0.2)
        self.assertAlmostEqual(d.ret_1[30], 130/129-1)
        self.assertAlmostEqual(d.volume_change[30], 530/529-1)

    def test_asof_read_and_atomic_parquet(self):
        p = sample()
        self.store.save("AAA","bars",p)
        with patch("feature_lab.store.connect", side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.save("AAA","bars",p.head(1))
        saved = Store(self.root)
        self.assertEqual(len(saved.records("AAA","bars",until=p.available_utc.iloc[4])), 5)
        self.assertEqual(saved.describe("AAA")["bars"]["rows"],70)
        self.assertEqual(saved.path("AAA","bars").read_bytes()[:4], b"PAR1")
        with self.assertRaises(ValueError):
            saved.records("AAA","bars",until="2024-01-01")

    def test_per_feed_upsert_and_filtered_export(self):
        frame = pd.DataFrame([
            dict(source=feed, time_ny=t, close=100, start_utc=t)
            for feed in ["Alpaca BOATS", "Alpaca SIP"] for t in ["t1","t2"]])
        frame.loc[0, "time_ny"] = "t0"
        for _ in range(2):
            self.store.merge("AAA","overnight",frame,["source","start_utc"])
        result = self.store.query("AAA","overnight",source="Alpaca SIP")
        self.assertEqual(result["first"],"t1")
        self.assertEqual(result["count"],2)
        export = self.store.query("AAA","overnight",source="Alpaca BOATS",export=True)
        rows = list(csv.DictReader(io.StringIO(export.decode("utf-8-sig"))))
        self.assertEqual(len(rows),2)
        self.assertEqual({r["source"] for r in rows},{"Alpaca BOATS"})

    def test_disclosure_not_period_end(self):
        reports = pd.DataFrame([
            dict(disclosed="2023-02-01",period_end="2022-12-31",income=10,eps=1,equity=90,source="A"),
            dict(disclosed="2024-02-01",period_end="2023-12-31",income=20,eps=2,equity=110,source="A")])
        f,v = model.financials(reports,sample())
        self.assertEqual(f.iloc[-1].profit_yoy,1)
        self.assertAlmostEqual(f.iloc[-1].roe_ttm,.2)
        self.assertEqual(v.loc[v.day=="2024-02-01","disclosed"].iat[0],"2023-02-01")
        self.assertEqual(v.loc[v.day=="2024-02-02","disclosed"].iat[0],"2024-02-01")
        self.assertAlmostEqual(v.iloc[-1].pe_ttm,169/2)

    def test_trading_dates_dst_holiday_and_halfday(self):
        sessions = sources.minute_feed._sessions(date(2025,3,7),date(2025,7,7))
        def which(t,feed="boats"):
            return sources.classify(datetime.fromisoformat(t),feed,sessions)
        self.assertEqual(which("2025-03-10T00:00:00Z"),("2025-03-10","overnight"))
        self.assertIsNone(which("2025-03-10T08:00:00Z"))
        self.assertEqual(which("2025-03-10T08:00:00Z","sip")[1],"pre")
        self.assertIsNone(which("2025-03-10T13:30:00Z","sip"))
        self.assertIsNone(which("2025-07-04T00:20:00Z"))
        self.assertIsNone(which("2025-07-05T01:30:00Z"))
        self.assertEqual(which("2025-07-03T17:00:00Z","sip")[1],"post")
        self.assertIsNone(which("2025-07-07T00:30:00Z","sip"))
        self.assertEqual(which("2025-07-07T01:00:00Z","sip")[1],"overnight")

    def test_only_complete_bars_pagination_and_bounds(self):
        start = datetime(2025,3,10,0,0,tzinfo=timezone.utc)
        end = start.replace(minute=7)
        records = [dict(t=start.replace(minute=x).isoformat(),o=1,h=2,l=1,c=2,v=100)
                   for x in (0,5)]
        with patch.object(sources.alpaca,"_get",side_effect=[
            dict(symbol="AAA",bars=records[:1],next_page_token="b"),
            dict(symbol="AAA",bars=records[1:])]) as get:
            bars = sources.extended("AAA","boats",start,end,None)
        self.assertEqual(len(bars),1)
        self.assertEqual(get.call_args.args[1]["page_token"],"b")
        self.assertEqual(bars.start_utc.iat[0],"2025-03-10T00:00:00Z")
        self.assertEqual(bars.available_utc.iat[0],"2025-03-10T00:05:00Z")
        with patch.object(sources.alpaca,"_get",return_value=dict(symbol="BBB",bars=[])):
            with self.assertRaises(ValueError):
                sources.extended("AAA","boats",start,end,None)

    def test_macro_preserves_vintages(self):
        old = pd.DataFrame([dict(day="2024-01-01", value=1., available_utc="2024-02-01T00:00:00Z")])
        new = old.assign(value=2.,available_utc="2024-03-01T00:00:00Z")
        with patch.object(sources,"macro",side_effect=[old,old,new]):
            for _ in range(3):
                jobs.macro(self.store,"DGS10")
        self.assertEqual(self.store.read("ALL","DGS10").value.tolist(), [1.,2.])
        self.assertEqual(self.store.records("ALL","DGS10",until="2024-02-05T00:00:00Z").value.tolist(),[1.])

    def test_inbox_and_depth(self):
        inbox = self.root/"inbox"
        (inbox/"depth-AAA.csv").write_text(
            "time_ny,level,bid,bid_size,ask,ask_size\n"
            "2025-01-02 10:00:00,1,10,200,11,400\n2025-01-02 10:00:00,2,9,400,12,700\n")
        (inbox/"relations-AAA.csv").write_text(
            "disclosed,counterparty,role,source\n2024-01-01,BBB,supplier,report\n")
        (inbox/"news-AAA.csv").write_text(
            "available_utc,article_id,headline,body,source\n2025-01-01T01:00:00Z,1,=demo,profit beats,news\n")
        for _ in range(2):
            jobs.imports(self.store,"AAA","USD")
        jobs.semantics(self.store,"AAA")
        self.assertEqual(len(self.store.read("AAA","semantics")),1)
        self.assertEqual(len(self.store.read("AAA","relations")),1)
        data = self.store.read("AAA","depth")
        self.assertAlmostEqual(data.depth_imbalance.iat[0],-500/1700)
        self.assertAlmostEqual(data.buy_1000_bps.iat[0],(11.6/11-1)*10000)
        self.assertIn(b"'=demo",self.store.query("AAA","news",export=True))

    def test_pool_by_currency_without_lookahead(self):
        for s in ("AAA","BBB"):
            self.store.save(s,"bars",sample(name=s))
        jobs.peers(self.store,"USD")
        p = self.store.read("AAA","peers")
        self.assertEqual(p.pool_size.min(),2)
        self.assertEqual(len(p),50)
        self.assertTrue((p.relative_20==0).all())

    def test_offline_backtest_no_fetch(self):
        self.store.save("AAA","bars",sample())
        with patch.object(server,"RUNS",self.root/"runs"), patch.object(
            server.marketdata,"history",side_effect=AssertionError):
            result = server.run(dict(offline=True,ticker="AAA",rules=["hold"],years=0),library=self.lib)
            self.assertTrue(result["meta"]["quote"]["offline"])
            self.assertFalse(result["market_sources"])
            with self.assertRaises(server.Invalid):
                server.run(dict(offline=True,ticker="AAA",rules=["market"]),library=self.lib)
            self.assertFalse(server.marketdata.history.called)

    def test_state_and_input_allowlist(self):
        for obj in [dict(action="read",symbol="../file",table="news"),
                    dict(action="read",symbol="AAA",table="../data"),
                    dict(action="read",symbol="AAA",table="news",source="Alpaca SIP"),
                    dict(action="refresh",symbol="AAA",url="bad")]:
            with self.assertRaises(ValueError):
                self.lib.action(obj)
        self.lib.action(dict(action="enable",symbol="600519"))
        self.assertEqual(Library(self.root).auto,["SH600519"])
        self.lib.action(dict(action="disable",symbol="600519"))
        self.assertFalse(self.lib.queue)

    def test_errors_do_not_erase_data_or_log_requests(self):
        self.store.save("AAA","bars",sample())
        def fail(_):
            raise ValueError("never echo this text")
        self.lib.run_one("AAA","daily",10,fail)
        self.assertNotIn("never echo",json.dumps(self.lib.history))
        self.assertEqual(len(self.store.read("AAA","bars")),70)

    def test_five_level_sample_validation(self):
        values = [""]*31
        values[0], values[2], values[30] = 'v_sh600519="1', "600519", "20240201100000"
        values[9:19] = ["99","10","98","20","97","30","96","40","95","50"]
        values[19:29] = ["101","20","102","20","103","20","104","20","105","20"]
        with patch.object(sources.public_data, "_read", return_value="~".join(values).encode()):
            self.assertTrue(jobs.china_book(self.store,"SH600519"))
            self.assertTrue(jobs.china_book(self.store,"SH600519"))
            data = self.store.read("SH600519","cn_book")
            self.assertEqual(len(data),1)
            self.assertEqual(data.depth_imbalance.iat[0],.2)
            with self.assertRaises(ValueError):
                sources.china_book("SH600518")

    def test_historical_chunks_have_aligned_boundaries_and_no_holes(self):
        end = datetime(2025,3,10,10,29,31,tzinfo=timezone.utc)
        with patch.object(sources,"now",return_value=end), patch.object(
            sources,"extended",return_value=pd.DataFrame()) as get:
            jobs.hours(self.store,"AAA","boats",None,365)
        times = [call.args[2:4] for call in get.call_args_list]
        self.assertEqual(len(times),13)
        for (_, stop), (start, _) in zip(times[1:],times):
            self.assertEqual(stop,start)
            self.assertEqual(stop.minute%5,0)
            self.assertEqual(stop.second,0)

    def test_split_between_ytd_filings(self):
        p=sample()
        p.loc[15,"split"]=2
        rows=[
            dict(disclosed="2023-05-01",period_end="2023-03-31",income=10,eps=2,source="X"),
            dict(disclosed="2024-01-09",period_end="2023-12-31",income=40,eps=8,source="X"),
            dict(disclosed="2024-05-01",period_end="2024-03-31",income=20,eps=2,source="X"),
        ]
        f,_=model.financials(pd.DataFrame(rows),p)
        self.assertEqual(f.eps_ttm.iloc[-1],5)
        self.assertEqual(f.income_ttm.iloc[-1],50)


if __name__ == "__main__":
    unittest.main()
