"""Đợt chuyển cổ phiếu niêm yết HNX sang HOSE (phiên cuối HNX 23/12/2026, tạm ngừng 24-25/12, HOSE từ 28/12)."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import signals
import fetch


class RecentMissing(unittest.TestCase):
    def test_keeps_codes_traded_last_week(self):
        last = {"FPT": "2026-12-24", "SHS": "2026-12-23", "OLD": "2026-11-02", "PVS": "2026-12-23"}
        got = signals.recently_traded_missing(["FPT"], last, "2026-12-24")
        self.assertEqual(got, ["PVS", "SHS"])  # OLD đã huỷ niêm yết từ lâu, bỏ

    def test_nothing_missing(self):
        self.assertEqual(signals.recently_traded_missing(["A"], {"A": "2026-12-28"}, "2026-12-28"), [])
        self.assertEqual(signals.recently_traded_missing([], {"A": "2026-12-28"}, None), [])


class KeepRecent(unittest.TestCase):
    def setUp(self):
        self.hist = {"FPT": [{"date": "2026-12-24"}], "SHS": [{"date": "2026-12-23"}]}
        self.lst = [{"code": "FPT", "floor": "HOSE", "shortName": "FPT", "companyName": "FPT"}]

    def test_adds_back_with_source_info(self):
        info = {"data": [{"code": "SHS", "floor": "HOSE", "shortName": "SHS", "companyName": "CK SHS"}]}
        with mock.patch.object(fetch, "get", return_value=info) as g:
            out = fetch.keep_recent(self.lst, self.hist, "2026-12-24")
        self.assertEqual([s["code"] for s in out], ["FPT", "SHS"])
        self.assertEqual(out[1]["floor"], "HOSE")
        self.assertIn("code:SHS", g.call_args[0][1]["q"])

    def test_source_error_still_keeps_code(self):
        with mock.patch.object(fetch, "get", side_effect=OSError("504")):
            out = fetch.keep_recent(self.lst, self.hist, "2026-12-24")
        self.assertEqual([s["code"] for s in out], ["FPT", "SHS"])
        self.assertIsNone(out[1]["floor"])

    def test_no_call_when_complete(self):
        with mock.patch.object(fetch, "get") as g:
            out = fetch.keep_recent(self.lst + [{"code": "SHS"}], self.hist, "2026-12-24")
        g.assert_not_called()
        self.assertEqual(len(out), 2)


if __name__ == "__main__":
    unittest.main()


class IndexZeroVolume(unittest.TestCase):
    def test_flat_hnx_rows_dropped(self):
        rows = [
            {"code": "VNINDEX", "date": "2026-12-23", "accumulatedVol": 5e8, "close": 1605},
            {"code": "HNX", "date": "2026-12-23", "accumulatedVol": 4e7, "close": 245.72},
            {"code": "VNINDEX", "date": "2026-12-24", "accumulatedVol": 6e8, "close": 1571},
            {"code": "HNX", "date": "2026-12-24", "accumulatedVol": 0.0, "close": 245.72},
            {"code": "VNINDEX", "date": "2026-12-29", "accumulatedVol": 0.0, "close": 1573},  # trước giờ mở cửa
        ]
        with mock.patch.object(fetch, "get", return_value={"data": rows}):
            out = fetch.index_history(30)
        self.assertEqual([r["date"] for r in out["HNX"]], ["2026-12-23"])
        self.assertEqual([r["date"] for r in out["VNINDEX"]], ["2026-12-23", "2026-12-24"])
