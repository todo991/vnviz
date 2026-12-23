import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fetch
import fund, signals


def row(code, model, item, date, v, typ="QUARTER"):
    return {"code": code, "modelType": float(model), "itemCode": float(item), "fiscalDate": date, "numericValue": v * 1e9, "reportType": typ}


QS = ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


class Fin(unittest.TestCase):
    def test_build_and_growth(self):
        rows = []
        for i, d in enumerate(QS + ["2024-12-31"]):
            rev = 100 if d < "2025-12-31" else 150
            rows += [row("AAA", 2, 21001, d, rev), row("AAA", 2, 23000, d, rev / 10), row("AAA", 1, 12700, d, 1000), row("AAA", 1, 14000, d, 400), row("AAA", 1, 13110, d, 200)]
        f = fund.build_fin(rows)["AAA"]
        self.assertEqual(f["q"][-1], "2026-Q3")
        self.assertEqual(f["f"], "NF")
        d = fund.derive(f, mc=1000)
        self.assertEqual(d["revQ"], 50)          # 150 so với 100 cùng kỳ
        self.assertEqual(d["revT"], 600)
        self.assertEqual(d["revG"], 50)          # 600 so với 400
        self.assertEqual(d["npm"], 10)
        self.assertEqual(d["de"], .5)
        self.assertEqual(d["pq"], 8)

    def test_ttm_requires_consecutive_quarters(self):
        rows = [row("B", 2, 21001, d, 10) for d in QS if d != "2026-03-31"]
        f = fund.build_fin(rows)["B"]
        self.assertIsNone(fund.ttm(f, "rev", "2026-Q3"))
        self.assertNotIn("revT", fund.derive(f))

    def test_growth_from_loss_is_undefined(self):
        self.assertIsNone(fund.growth(10, -5))
        self.assertIsNone(fund.growth(10, 0))

    def test_costs_are_positive_and_bank_form(self):
        f = fund.build_fin([row("VCB", 101, 412200, "2026-09-30", -31), row("VCB", 102, 421701, "2026-09-30", 25)])["VCB"]
        self.assertEqual(f["f"], "BK")
        self.assertEqual(f["Q"]["llr"], [31])
        self.assertNotIn("de", fund.derive(f))

    def test_empty_period_dropped(self):
        f = fund.build_fin([row("C", 2, 21001, "2026-06-30", 5), row("C", 2, 21001, "2026-09-30", 0)])["C"]
        self.assertEqual(f["q"], ["2026-Q2"])

    def test_fscore_full_marks(self):
        rows = []
        ds = ["2024-12-31"] + QS
        for d in ds:
            new = d > "2025-09-30"
            v = {(2, 21001): 200 if new else 100, (2, 23100): 80 if new else 30, (2, 23000): 20 if new else 5, (3, 32000): 30, (1, 12700): 1000,
                 (1, 11000): 500 if new else 400, (1, 13100): 200, (1, 13340): 100 if new else 150}
            rows += [row("D", m, i, d, x) for (m, i), x in v.items()]
        f = fund.build_fin(rows)["D"]
        self.assertEqual(fund.fscore(f, "2026-Q3"), 9)

    def test_periods(self):
        self.assertEqual(fund.prev_period("2026-Q1"), "2025-Q4")
        self.assertEqual(fund.prev_period("2026-Q3", 4), "2025-Q3")
        self.assertEqual(fund.prev_period("2025", 3), "2022")


class Recs(unittest.TestCase):
    def test_target_adjusted_for_split(self):
        # chia tách ngày 21/09/2026: giá gốc trước đó gấp 1,1 lần giá điều chỉnh
        hist = {"X": [{"date": "2026-01-02", "close": 22, "adClose": 20}, {"date": "2026-09-18", "close": 11, "adClose": 10},
                      {"date": "2026-09-21", "close": 10, "adClose": 10}, {"date": "2026-12-22", "close": 12, "adClose": 12}]}
        steps = fetch.adjust_steps(hist)["X"]
        rs = fund.recs([{"firm": "A", "reportDate": "2026-08-01", "type": "BUY", "targetPrice": 110.0},
                        {"firm": "A", "reportDate": "2026-07-01", "type": "HOLD", "targetPrice": 220.0},
                        {"firm": "B", "reportDate": "2026-10-01", "type": "SELL", "targetPrice": 50.0}], steps)
        self.assertEqual([r["t"] for r in rs], [50, 100, 200])
        self.assertEqual(rs[1]["o"], 110)
        self.assertEqual(rs[0]["r"], "Bán")
        c = fund.consensus(rs, 60, "2026-06-01")   # chỉ lấy bản mới nhất của mỗi công ty
        self.assertEqual((c["tp"], c["tpn"], c["up"]), (75, 2, 25))
        self.assertEqual(fund.consensus(rs, 60, "2026-12-01"), {})


class Clean(unittest.TestCase):
    def test_impossible_ratios_dropped(self):
        s = fund.clean_ratios({"ff": -88.2, "fo": 26.3, "dy": 2277.1, "gm": 526.0, "room": None})
        self.assertEqual(s, {"ff": None, "fo": 26.3, "dy": None, "gm": None, "room": None})


class Insider(unittest.TestCase):
    def test_hnx(self):
        x = fund.insider("BIG: Võ Phi Nhật Huy - Phó Chủ tịch Hội đồng quản trị, Tổng Giám đốc - đăng ký bán 1.500.000 CP", "BIG", "investor_trans_register")
        self.assertEqual((x["act"], x["who"], x["qty"]), ("dkban", "Võ Phi Nhật Huy", 1500000))
        self.assertIn("Tổng Giám đốc", x["role"])

    def test_hose(self):
        x = fund.insider("DHC: Thông báo giao dịch cổ phiếu của người có liên quan đến người nội bộ Lê Bá Hùng", "DHC", "investor_trans_register")
        self.assertEqual((x["act"], x["who"], x["role"]), ("dk", "Lê Bá Hùng", "Người liên quan"))
        x = fund.insider("KBC: Báo cáo về ngày không còn là cổ đông lớn Quỹ Đầu tư Hạ tầng PVI", "KBC", "investor_transaction")
        self.assertEqual((x["act"], x["who"]), ("ra", "Quỹ Đầu tư Hạ tầng PVI"))
        x = fund.insider("TAB: Công ty cổ phần đầu tư DK không còn là cổ đông lớn", "TAB", "investor_transaction")
        self.assertEqual((x["act"], x["who"]), ("ra", "Công ty cổ phần đầu tư DK"))
        x = fund.insider("GEG: Báo cáo kết quả giao dịch mua lại cổ phiếu", "GEG", "investor_transaction")
        self.assertEqual((x["act"], x["who"]), ("bc", ""))


class Misc(unittest.TestCase):
    def test_dividend_years(self):
        d = [{"type": "DIVIDEND", "d": f"{y}-06-01"} for y in (2021, 2023, 2024, 2025)]
        self.assertEqual(fund.dividend_years(d, "2026-03-01"), 3)

    def test_untraded_session_dropped(self):
        rows = [{"date": "2026-12-22", "nmVolume": 5}, {"date": "2026-12-22", "nmVolume": 0}, {"date": "2026-12-23", "nmVolume": 0}, {"date": "2026-12-23", "nmVolume": None}]
        self.assertEqual(signals.untraded_dates(rows), {"2026-12-23"})


if __name__ == "__main__":
    unittest.main()
