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

    def test_hnx_index_stale_and_stopped(self):
        # HNX: chậm 2 phiên (cổ phiếu tạm ngừng chuyển sàn); HNX30: đã ngừng tính từ lâu.
        db.upsert(self.con, "fact_index_daily", [
            vnd.map_index({"code": "HNX", "date": "2026-12-08", "close": 230, "pctChange": 0.1, "accumulatedVal": 1e12}),
            vnd.map_index({"code": "HNX30", "date": "2026-11-20", "close": 480, "pctChange": 0.1, "accumulatedVal": 1e12}),
        ], "test")
        D, body, _ = report.build(self.con)
        self.assertIn("HNX (phiên 08/12/2026)", body)
        self.assertNotIn("HNX30", body)
        self.assertNotIn("chuyển sang HOSE", body)

    def test_flat_zero_volume_index_is_stale(self):
        db.upsert(self.con, "fact_index_daily", [
            vnd.map_index({"code": "HNX", "date": "2026-12-08", "close": 230, "pctChange": 0.1, "accumulatedVol": 4e7, "accumulatedVal": 1e12}),
            vnd.map_index({"code": "HNX", "date": "2026-12-10", "close": 230, "pctChange": 0, "accumulatedVol": 0.0, "accumulatedVal": 0.0}),
        ], "test")
        D, body, _ = report.build(self.con)
        self.assertIn("HNX (phiên 08/12/2026)", body)

    def test_hose_merge_note(self):
        d = "2026-12-28"
        db.upsert(self.con, "fact_index_daily", [vnd.map_index({"code": "VNINDEX", "date": d, "close": 1700, "pctChange": 0.3,
                                                                "accumulatedVal": 2e13})], "test")
        db.upsert(self.con, "fact_price_daily", [vnd.map_price({"code": "VCB", "date": d, "close": 65, "basicPrice": 64,
                                                                "adClose": 65, "nmVolume": 1e6, "nmValue": 6.5e10})], "test")
        D, body, _ = report.build(self.con)
        self.assertEqual(D, d)
        self.assertIn("chuyển sang HOSE", body)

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

class TestNotesAndProp(unittest.TestCase):
    def test_bank_notes_standardize(self):
        import src_bank_notes as bn
        names = {"nob40": "1. Nợ đủ tiêu chuẩn", "nob41": "2. Nợ cần chú ý", "nob42": "3. Nợ dưới tiêu chuẩn",
                 "nob43": "4. Nợ nghi ngờ", "nob44": "5. Nợ có khả năng mất vốn", "nob66": "Tiền gửi không kỳ hạn",
                 "nob67": "Tiền gửi có kỳ hạn"}
        codes = bn.pick_codes(names)
        self.assertEqual(codes["loan_g1"], "nob40")
        self.assertEqual(codes["casa"], "nob66")
        raw = [{"ticker": "BBB", "statement": "VCI_NOTE", "period": "2026-Q3", "item_key": k, "value": v}
               for k, v in (("nob40", 900.0), ("nob41", 20.0), ("nob42", 5.0), ("nob43", 3.0), ("nob44", 2.0), ("nob66", 300.0))]
        raw.append({"ticker": "BBB", "statement": "VCI_NOTE", "period": "2026-Q2", "item_key": "nob66", "value": 0.0})
        items = {(r["fiscal_q"], r["item"]): r["value"] for r in bn.standardize(raw, codes)}
        self.assertEqual(items[(3, "npl")], 10.0)
        self.assertEqual(items[(3, "loans_classified")], 930.0)
        self.assertNotIn((2, "casa"), items)   # kỳ toàn số 0 bị bỏ
        self.assertEqual(bn.period_of({"yearReport": 2026, "lengthReport": 3}), "2026-Q3")
        self.assertEqual(bn.period_of({"yearReport": 2025, "lengthReport": 5}), "2025")
        r = src_fin.compute({"loans": 1000.0, "loans_classified": 930.0, "npl": 10.0, "llr": 20.0, "llr_cust": 15.0,
                             "deposits": 1200.0, "casa": 300.0}, is_bank=True)
        self.assertAlmostEqual(r["npl"], 10 / 930)
        self.assertAlmostEqual(r["coverage"], 1.5)
        self.assertAlmostEqual(r["casa"], 0.25)

    def test_prop_map_and_report(self):
        m = vnd.map_prop({"code": "VCB", "type": "STOCK", "date": "2026-12-10", "buyingVal": 3e9, "sellingVal": 1e9})
        self.assertEqual(m["net_val"], 2e9)
        self.assertEqual(m["buy_val"], 3e9)
        self.assertIsNone(vnd.map_prop({"code": "HNX", "type": "INDEX", "date": "2026-12-10", "netVal": 5e9}))
        self.assertIsNone(vnd.map_prop({"code": "VCB", "date": "2026-12-10"}))
        tmp = tempfile.mkdtemp()
        con = db.connect(os.path.join(tmp, "t.db"))
        fixture(con)
        db.upsert(con, "fact_prop_daily", [vnd.map_prop({"code": t, "date": d, "netVal": n})
                                           for d in DATES[:-1] for t, n in (("VCB", 5e9), ("FPT", -2e9))], "test")
        D, body, notes = report.build(con)
        self.assertIn("Tự doanh phiên", body)
        self.assertIn("phiên có số gần nhất", body)



class TestVnMacro(unittest.TestCase):
    TEXT = ("<h1>Báo cáo tình hình kinh tế – xã hội tháng Mười Một và 11 tháng năm 2026</h1>"
            "<p>Chỉ số giá tiêu dùng (CPI) tháng Mười Một giảm 1,41% so với tháng trước; tăng 3,14% so với cùng kỳ năm trước. "
            "Bình quân mười một tháng năm 2026, CPI tăng 4,44%; lạm phát cơ bản tăng 4,19%.</p>"
            "<p>Lạm phát cơ bản tháng Mười Một tăng 0,25% so với tháng trước, tăng 3,68% so với cùng kỳ năm trước.</p>"
            "<p>Chỉ số sản xuất công nghiệp (IIP) ước tăng 3,6% so với tháng trước và tăng 18,6% so với cùng kỳ năm trước. "
            "Bình quân mười một tháng năm 2026, chỉ số giá vàng tăng 32,25% so với cùng kỳ năm trước.</p>")

    def test_parse_nso(self):
        import src_vn_macro as v
        text = v.html_to_text(self.TEXT)
        self.assertEqual(v.nso_period("Báo cáo tình hình kinh tế – xã hội tháng Mười Một và 11 tháng năm 2026", ""), (2026, 11))
        self.assertEqual(v.nso_period("Báo cáo tình hình kinh tế – xã hội quý IV và năm 2026", ""), (2026, 12))
        got = v.parse_nso(text, 2026, 11)
        self.assertEqual(got["VN_CPI_MOM"], -1.41)
        self.assertEqual(got["VN_CPI_YOY"], 3.14)
        self.assertEqual(got["VN_CPI_YTD_AVG"], 4.44)
        self.assertEqual(got["VN_CORE_CPI_YTD_AVG"], 4.19)
        self.assertEqual(got["VN_CORE_CPI_YOY"], 3.68)
        self.assertEqual(got["VN_IIP_MOM"], 3.6)
        self.assertEqual(got["VN_IIP_YOY"], 18.6)
        self.assertNotIn("VN_GDP_YOY", got)

    def test_parse_sbv(self):
        import src_vn_macro as v
        t = v.html_to_text("<p>Ngân hàng Nhà nước Việt Nam công bố tỷ giá trung tâm của Đồng Việt Nam với Đô la Mỹ, "
                           "áp dụng cho ngày 15/12/2026 như sau:</p><table><tr><td><b>1 Đô la Mỹ =</b></td>"
                           "<td>25.701 VND</td></tr><tr><td>Ngày ban hành</td><td>15/12/2026</td></tr></table>")
        r = v.parse_sbv_central(t)
        self.assertEqual((r["period_date"], r["value"], r["release_date"]), ("2026-12-15", 25701.0, "2026-12-15"))
        t = v.html_to_text("<h3>THÁNG 09 NĂM 2026</h3><table><tr><td>Tổng phương tiện thanh toán (*)</td>"
                           "<td>21.069.378</td><td>8,36</td></tr></table>")
        got = {r["series_id"]: r for r in v.parse_sbv_m2(t, "2026-12-15")}
        self.assertEqual(got["VN_M2_YTD"]["value"], 8.36)
        self.assertEqual(got["VN_M2_BAL"]["value"], 21069378.0)
        self.assertEqual(got["VN_M2_YTD"]["period_date"], "2026-09-30")

    def test_new_obs_keeps_earliest_date(self):
        import run
        con = db.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
        db.upsert(con, "dim_macro_series", src_macro.catalog())
        row = {"series_id": "VN_CPI_YOY", "period_date": "2026-11-30", "period_label": "2026-11", "value": 3.14}
        db.upsert(con, "fact_macro_obs", [dict(row, release_date="2026-12-15")])
        self.assertEqual(run.new_obs(con, [dict(row, release_date="2026-12-16")]), [])
        got = run.new_obs(con, [dict(row, release_date="2026-12-06")])
        self.assertEqual(len(got), 1)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM fact_macro_obs").fetchone()[0], 0)
        con.close()

    def test_parse_pmi(self):
        import src_vn_macro as v
        text = ("S&P Global Vietnam Manufacturing PMI News Release Embargoed until 0730 ICT 1 October 2025 "
                "The headline PMI was unchanged at 50.4 in September, signalling a further slight strengthening.")
        rd = v._pmi_release_date(text)
        self.assertEqual(rd, "2025-10-01")
        r = v.parse_pmi(text, rd)
        self.assertEqual((r["period_label"], r["value"], r["period_date"]), ("2025-09", 50.4, "2025-09-30"))
        r = v.parse_pmi("Vietnam Manufacturing PMI rose to 51.2 in December", "2027-01-02")
        self.assertEqual(r["period_label"], "2026-12")


class TestUsMacro(unittest.TestCase):
    def test_treasury_xml(self):
        import src_us_macro as u
        xml = ("<entry><content><m:properties><d:Id m:type='Edm.Int32'>1</d:Id>"
               "<d:NEW_DATE m:type='Edm.DateTime'>2026-12-12T00:00:00</d:NEW_DATE>"
               "<d:BC_1YEAR m:type='Edm.Double'>3.61</d:BC_1YEAR><d:BC_2YEAR m:type='Edm.Double'>3.52</d:BC_2YEAR>"
               "<d:BC_5YEAR m:type='Edm.Double'>3.70</d:BC_5YEAR><d:BC_10YEAR m:type='Edm.Double'>4.12</d:BC_10YEAR>"
               "</m:properties></content></entry>")
        got = {r["series_id"]: r["value"] for r in u.parse_treasury_xml(xml, "2026-01-01")}
        self.assertEqual(got, {"US_UST1Y": 3.61, "US_UST2Y": 3.52, "US_UST5Y": 3.70, "US_UST10Y": 4.12})
        self.assertEqual(u.parse_treasury_xml(xml, "2027-01-01"), [])

    def test_nyfed(self):
        import src_us_macro as u
        js = {"refRates": [{"effectiveDate": "2026-12-12", "type": "EFFR", "percentRate": 3.58,
                            "targetRateFrom": 3.5, "targetRateTo": 3.75}]}
        got = {r["series_id"]: r["value"] for r in u.parse_nyfed(js)}
        self.assertEqual(got, {"US_FFR_EFF": 3.58, "US_FFR_UPPER": 3.75})

if __name__ == "__main__":
    unittest.main()
