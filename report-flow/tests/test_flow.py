"""Kiểm thử không cần mạng: python3 -m unittest discover -s tests"""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "flow"))

import db  # noqa: E402
import report  # noqa: E402
import src_fin  # noqa: E402
import src_macro  # noqa: E402
import src_vndirect as vnd  # noqa: E402

DATES = ["2026-12-%02d" % d for d in (1, 2, 3, 4, 7, 8, 9, 10)]


def fixture(con):
    db.upsert(con, "dim_security", [
        {"ticker": "VCB", "exchange": "HOSE", "name": "Vietcombank", "sector_l2": "Ngân hàng", "is_bank": 1},
        {"ticker": "FPT", "exchange": "HOSE", "name": "FPT", "sector_l2": "Công nghệ Thông tin", "is_bank": 0},
        {"ticker": "HPG", "exchange": "HOSE", "name": "Hòa Phát", "sector_l2": "Tài nguyên Cơ bản", "is_bank": 0},
    ], "test")
    px, fr, ix = [], [], []
    for i, d in enumerate(DATES):
        for t, base, step in (("VCB", 60, 0.5), ("FPT", 100, -0.8), ("HPG", 27, 0.1)):
            c = base + step * i
            ref = base + step * (i - 1)
            px.append(vnd.map_price({"code": t, "date": d, "open": ref, "high": c + 1, "low": ref - 1, "close": c,
                                     "adOpen": ref, "adHigh": c + 1, "adLow": ref - 1, "adClose": c, "basicPrice": ref,
                                     "nmVolume": 1e6, "nmValue": c * 1e9}))
            fr.append(vnd.map_foreign({"code": t, "tradingDate": d, "buyVal": 5e9, "sellVal": 5e9 - step * 4e9,
                                       "netVal": step * 4e9, "buyVol": 1, "sellVol": 1, "netVol": 0}))
        ix.append(vnd.map_index({"code": "VNINDEX", "date": d, "open": 1650, "high": 1670, "low": 1640,
                                 "close": 1650 + i * 3, "pctChange": 0.2, "accumulatedVol": 6e8,
                                 "accumulatedVal": 1.3e13 + i * 1e11, "advances": 150.0, "declines": 120.0, "noChange": 50.0}))
    db.upsert(con, "fact_price_daily", px, "test")
    db.upsert(con, "fact_foreign_daily", fr, "test")
    db.upsert(con, "fact_index_daily", ix, "test")
    db.upsert(con, "fact_fin_ratio", [
        {"ticker": "VCB", "as_of": "2026-12-10", "period_type": "LATEST", "ratio": "market_cap", "value": 5e14, "method": "source"},
        {"ticker": "VCB", "as_of": "2026-12-10", "period_type": "LATEST", "ratio": "pe", "value": 15.2, "method": "source"},
        {"ticker": "FPT", "as_of": "2026-12-10", "period_type": "LATEST", "ratio": "market_cap", "value": 1.5e14, "method": "source"},
        {"ticker": "HPG", "as_of": "2026-12-10", "period_type": "LATEST", "ratio": "market_cap", "value": 1.7e14, "method": "source"},
    ], "test")
    db.upsert(con, "dim_macro_series", src_macro.catalog())
    db.upsert(con, "fact_macro_obs", src_macro.manual())


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.con = db.connect(os.path.join(self.tmp, "t.db"))
        fixture(self.con)

    def test_flow_views(self):
        r = self.con.execute("SELECT * FROM v_flow_market_daily WHERE trade_date='2026-12-10'").fetchone()
        self.assertAlmostEqual(r["foreign_net"] / 1e9, -0.8)
        self.assertEqual(r["advances"], 2)
        self.assertEqual(r["declines"], 1)
        s = self.con.execute("SELECT * FROM v_flow_stock_daily WHERE ticker='VCB' AND trade_date='2026-12-10'").fetchone()
        self.assertAlmostEqual(s["foreign_net_to_value"], 2e9 / s["value"])
        self.assertAlmostEqual(s["value_share"], s["value"] / s["mkt_value"])

    def test_monthly_not_daily(self):
        rows = self.con.execute("SELECT period_date, period_label FROM fact_macro_obs WHERE series_id='VN_CPI_YOY'").fetchall()
        self.assertEqual([tuple(r) for r in rows], [("2026-11-30", "2026-11")])

    def test_revision_keeps_latest(self):
        db.upsert(self.con, "fact_macro_obs", [{"series_id": "VN_CPI_YOY", "period_date": "2026-11-30", "period_label": "2026-11",
                                                "value": 3.20, "release_date": "2026-12-20"}], "test")
        v = self.con.execute("SELECT value FROM v_macro_latest WHERE series_id='VN_CPI_YOY'").fetchall()
        self.assertEqual([r[0] for r in v], [3.20])

    def test_bank_ratios(self):
        cur = {"net_income": 10, "total_equity": 100, "total_assets": 1000, "nii": 9, "earning_assets": 900, "toi": 12,
               "opex": 4, "loans": 700, "deposits": 800, "casa": 200, "npl": 7, "llr": 14}
        r = src_fin.compute(cur, annualize=4, is_bank=True)
        self.assertAlmostEqual(r["roe"], 0.4)
        self.assertAlmostEqual(r["nim"], 0.04)
        self.assertAlmostEqual(r["ldr"], 0.875)
        self.assertAlmostEqual(r["npl"], 0.01)
        self.assertAlmostEqual(r["coverage"], 2.0)
        self.assertAlmostEqual(r["casa"], 0.25)
        self.assertAlmostEqual(r["cir"], 1 / 3)

    def test_report_builds(self):
        D, body, notes = report.build(self.con)
        self.assertEqual(D, "2026-12-10")
        for s in ("1. Thị trường", "2. Dòng tiền", "Khối ngoại mua ròng", "4. Vĩ mô", "CPI so cùng kỳ", "Ngân hàng"):
            self.assertIn(s, body)

    def test_fred_month_end(self):
        self.assertEqual(src_macro.month_end(2026, 2), dt.date(2026, 2, 28))



class TestFinMap(unittest.TestCase):
    def test_vnd_bank_and_corp_ttm(self):
        import fin_map
        import src_fin
        raw = []
        for i, p in enumerate(["2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1"]):
            for mt, code, v in [(101, 12700, 1000e9 + i * 10e9), (101, 14000, 100e9), (101, 412100, 600e9 + i * 10e9),
                                (101, 412200, -10e9), (101, 413300, 700e9), (101, 411200, 20e9), (101, 412310, 100e9),
                                (102, 421900, 7e9), (102, 421701, 9e9), (102, 22200, -3e9), (102, 23000, 4e9),
                                (1, 12700, 50e9), (1, 14000, 20e9), (2, 21001, 10e9 + i * 1e9), (2, 23000, 1e9),
                                (2, 23800, 1.3e9), (2, 22510, -0.2e9), (1, 13110, 5e9), (1, 11100, 2e9)]:
                t = "BBB" if mt >= 100 else "CCC"
                raw.append({"ticker": t, "statement": f"{mt}.0", "period": p, "item_key": f"{code}.0", "value": v})
        items = fin_map.standardize(raw, {"BBB": 1e9})
        get = {(r["ticker"], r["fiscal_year"], r["fiscal_q"], r["item"]): r["value"] for r in items}
        self.assertEqual(get[("BBB", 2026, 1, "opex")], 3e9)
        self.assertEqual(get[("CCC", 2026, 1, "ebit")], 1.5e9)
        rat = {(r["ticker"], r["as_of"], r["ratio"]): r["value"]
               for r in src_fin.ratios_from_items(items, {"BBB": 20000}, {"BBB"})}
        ea_now, ea_ago = 20e9 + 640e9 + 100e9, 20e9 + 600e9 + 100e9
        self.assertAlmostEqual(rat[("BBB", "2026-03-31", "nim")], 28e9 / ((ea_now + ea_ago) / 2))
        self.assertAlmostEqual(rat[("BBB", "2026-03-31", "cir")], 3 / 9)
        self.assertAlmostEqual(rat[("BBB", "2026-03-31", "credit_yoy")], 640 / 600 - 1)
        self.assertAlmostEqual(rat[("CCC", "2026-03-31", "revenue_yoy")], 14 / 10 - 1)
        self.assertAlmostEqual(rat[("CCC", "2026-03-31", "roe")], 4e9 / 20e9)

if __name__ == "__main__":
    unittest.main()
