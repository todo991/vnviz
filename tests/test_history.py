import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import fetch
import fetch_full
import history


class Columnar(unittest.TestCase):
    ROWS = [["2013-01-02", 17.0, 17.5, 16.8, 17.25, 12000, 0],
            ["2013-01-03", 17.25, 17.3, 17.0, 17.1, 8000, 0],
            ["2013-01-07", 17.1, 18.0, 17.1, 17.9, 30000, 223310752200]]

    def test_encode_shape(self):
        e = history.encode(self.ROWS)
        self.assertEqual(e["t0"], "2013-01-02")
        self.assertEqual(e["dd"], [0, 1, 4])
        self.assertEqual(e["c"], [1725, 1710, 1790])
        self.assertEqual(e["v"], [12000, 8000, 30000])
        self.assertEqual(e["f"], [0, 0, 223311])  # triệu đồng

    def test_roundtrip(self):
        back = history.decode(history.encode(self.ROWS))
        self.assertEqual([r[:6] for r in back], [r[:6] for r in self.ROWS])
        self.assertEqual(back[2][6], 223311000000)

    def test_month_boundary_and_empty(self):
        rows = [["2016-02-28", 1, 1, 1, 1, 1, 0], ["2016-03-01", 1, 1, 1, 1, 1, 0]]
        self.assertEqual(history.encode(rows)["dd"], [0, 2])
        self.assertEqual(history.encode([]), {"t0": None, "dd": [], "o": [], "h": [], "l": [], "c": [], "v": [], "f": []})

    def test_merge_rows_dedupes_by_date_and_sorts(self):
        a = [["2013-01-03", 2, 2, 2, 2, 2, 0], ["2013-01-02", 1, 1, 1, 1, 1, 0]]
        b = [["2013-01-03", 9, 9, 9, 9, 9, 0]]
        self.assertEqual([r[0] for r in history.merge(a, b)], ["2013-01-02", "2013-01-03"])
        self.assertEqual(history.merge(a, b)[1][1], 9)  # bản sau thắng

    def test_low_price_keeps_precision(self):
        e = history.encode([["2005-01-04", .0305, .0312, .03, .0308, 5, 0]])
        self.assertEqual(e["q"], 10000)
        self.assertEqual(history.decode(e)[0][1:5], [.0305, .0312, .03, .0308])

    def test_pack_roundtrip(self):
        g = {"AAA": history.encode(self.ROWS), "ABC": history.encode([["2005-01-04", .5, .6, .4, .55, 987654321, -3e9], ["2005-01-05", .5, .5, .5, .5, 0, 0]])}
        self.assertEqual(history.unpack(*history.pack(g)), g)


class Adjusted(unittest.TestCase):
    """Bộ đệm lưu lúc chưa chia tách; sau đó mã chia 2:1 ngày 12/01 nên giá điều chỉnh cũ phải giảm một nửa."""
    def rows(self):
        mk = lambda d, c, a: {"date": d, "close": c, "adOpen": a, "adHigh": a, "adLow": a, "adClose": a}
        return [mk("2020-01-02", 10, 8), mk("2026-01-05", 20, 20), mk("2026-01-06", 22, 22), mk("2026-01-12", 11, 11)]
    STEPS = [["2026-01-11", 2.0], ["2026-12-22", 1.0]]

    def test_drift_and_rescale(self):
        r = self.rows()
        k = history.drift(r[:3], self.STEPS, "2026-01-01")
        self.assertAlmostEqual(k, .5)
        history.rescale(r, self.STEPS, "2026-01-01", k)
        self.assertEqual([x["adClose"] for x in r], [4, 10, 11, 11])
        self.assertAlmostEqual(history.drift(r[:3], self.STEPS, "2026-01-01"), 1)

    def eve(self):
        """Tối 28/12: mã trả 1.000 đ ngày 29/12, nguồn đã trừ sẵn (10 -> 9) ở mọi phiên tải mới."""
        mk = lambda d, c, a: {"date": d, "close": c, "adOpen": a, "adHigh": a, "adLow": a, "adClose": a}
        return [mk("2026-11-30", 20, 18), mk("2026-12-25", 21, 18.9), mk("2026-12-28", 10, 9)]

    def test_eve_of_ex_date_matches_real_close(self):
        r = self.eve()
        self.assertAlmostEqual(history.to_last_close(r), 10 / 9)
        self.assertEqual([x["adClose"] for x in r], [20, 21, 10])
        self.assertEqual(fetch.adjust_steps({"X": r}), {})
        self.assertEqual(history.to_last_close(r), 1)

    def test_eve_of_ex_date_no_false_gap_in_full_history(self):
        import datetime as dt
        r = self.eve()
        r[0]["adClose"] = r[0]["adOpen"] = r[0]["adHigh"] = r[0]["adLow"] = 20   # tháng cũ lưu đệm từ trước, chưa bị trừ
        r = [dict(r[0], date=f"2026-10-{d:02d}") for d in range(1, 26)] + r
        def fetch_code(c):
            raise AssertionError("tháng cũ đúng thì không cần tải lại")
        self.assertEqual(fetch_full.refresh_adjusted({"X": r}, {}, dt.date(2026, 12, 28), fetch_code), {})
        self.assertEqual([x["adClose"] for x in r[-3:]], [20, 21, 10])

    def test_splice_scales_to_anchor_and_never_overlaps(self):
        rows = [{"date": "2013-01-02", "close": 20, "adClose": 5}, {"date": "2013-01-03", "close": 22, "adClose": 5.5}]
        old = [["2012-12-27", 16, 18, 16, 18, 100, 0], ["2012-12-28", 18, 20, 18, 20, 100, 0], ["2013-01-02", 20, 20, 20, 20, 9, 0]]
        self.assertEqual(history.splice(rows, old, "2013-01-02"), [["2012-12-27", 4, 4.5, 4, 4.5, 100, 0], ["2012-12-28", 4.5, 5, 4.5, 5, 100, 0]])
        self.assertEqual(history.splice(rows, old, "2013-02-01"), [])   # không có ngày neo thì không nối


if __name__ == "__main__":
    unittest.main()
