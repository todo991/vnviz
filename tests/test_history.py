import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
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


if __name__ == "__main__":
    unittest.main()
