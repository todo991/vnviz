import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import signals


def frow(d, net, buy=0, sell=0, cur=0, tot=0):
    return {"tradingDate": d, "netVal": net, "buyVal": buy, "sellVal": sell, "currentRoom": cur, "totalRoom": tot}


class ForeignSummary(unittest.TestCase):
    def test_sums_last_sessions(self):
        rows = [frow(f"2026-11-{i:02d}", i * 1e9) for i in range(1, 26)]
        rows[-1] = frow("2026-11-25", 25e9, 30e9, 5e9, 40, 100)
        s = signals.foreign_summary(rows)
        self.assertEqual(s["fnet"], 25e9)
        self.assertEqual(s["fbuy"], 30e9)
        self.assertEqual(s["fsell"], 5e9)
        self.assertEqual(s["f5"], sum(range(21, 26)) * 1e9)
        self.assertEqual(s["f20"], sum(range(6, 26)) * 1e9)
        self.assertAlmostEqual(s["room"], 40.0)

    def test_unsorted_input_uses_latest_date(self):
        rows = [frow("2026-11-02", 2e9), frow("2026-11-01", 1e9)]
        self.assertEqual(signals.foreign_summary(rows)["fnet"], 2e9)

    def test_empty(self):
        self.assertEqual(signals.foreign_summary([]), {})

    def test_zero_total_room_is_none(self):
        self.assertIsNone(signals.foreign_summary([frow("2026-11-01", 0, cur=0, tot=0)])["room"])



class Reprice(unittest.TestCase):
    ROWS = [{"date": "2026-12-25", "close": 41.0}, {"date": "2026-12-28", "close": 42.85}, {"date": "2026-12-29", "close": 44.5}]
    RT = {"mc": 42850.0 * 1e6, "sh": 1e6, "pe": 8.0, "pb": 1.4, "dy": .02, "eps": 5000}

    def test_uses_latest_close(self):
        r = signals.reprice(self.RT, self.ROWS, [])
        self.assertAlmostEqual(r["mc"], 44500e6)
        self.assertAlmostEqual(r["pe"], 8 * 44.5 / 42.85)
        self.assertAlmostEqual(r["dy"], .02 * 42.85 / 44.5)
        self.assertEqual(r["eps"], 5000)

    def test_already_current_or_unknown_is_untouched(self):
        now = dict(self.RT, mc=44500.0 * 1e6)
        self.assertEqual(signals.reprice(now, self.ROWS, []), now)
        odd = dict(self.RT, mc=99000.0 * 1e6)
        self.assertEqual(signals.reprice(odd, self.ROWS, []), odd)
        self.assertEqual(signals.reprice({"pe": 5}, self.ROWS, []), {"pe": 5})

    def test_upcom_average_price(self):
        self.assertAlmostEqual(signals.reprice(dict(self.RT, mc=43111.0 * 1e6), self.ROWS, [])["mc"], 44500e6)

    def test_recent_split_with_unknown_basis_is_untouched(self):
        rt = dict(self.RT, mc=43111.0 * 1e6)
        self.assertEqual(signals.reprice(rt, self.ROWS, [{"d": "2026-12-29", "type": "KINDDIV", "value": 10.0}]), rt)

    def test_bonus_shares_raise_share_count_cash_does_not(self):
        rows = self.ROWS[:2] + [{"date": "2026-12-29", "close": 21.425}]
        ev = [{"d": "2026-12-29", "type": "KINDDIV", "value": 100.0}, {"d": "2026-12-29", "type": "DIVIDEND", "value": 500.0}, {"d": "2026-12-30", "type": "STOCKDIV", "value": 30.0}]
        r = signals.reprice(self.RT, rows, ev)
        self.assertAlmostEqual(r["mc"], self.RT["mc"])
        self.assertAlmostEqual(r["sh"], 2e6)
        self.assertAlmostEqual(r["pe"], 8)


if __name__ == "__main__":
    unittest.main()


def bars(prices, vol=20000, last_vol=None):
    rows = [["2026-01-01", p, p, p, p, vol] for p in prices]
    if last_vol is not None:
        rows[-1][5] = last_vol
    return rows


TREND = {"breakout20", "breakdown20", "golden", "death", "cross20up", "cross20dn", "gapup", "gapdn",
         "doubletop", "doublebottom", "newhigh", "newlow", "rsiob", "rsios"}


class Detect(unittest.TestCase):
    def test_flat_series_has_no_trend_signals(self):
        sig = set(signals.detect(bars([10.0] * 260)))
        self.assertFalse(sig & TREND, sig)
        self.assertIn("squeeze", sig)

    def test_breakout_needs_volume(self):
        base = [10.0] * 30
        self.assertIn("breakout20", signals.detect(bars(base + [11.0], last_vol=60000)))
        self.assertNotIn("breakout20", signals.detect(bars(base + [11.0], last_vol=20000)))
        self.assertIn("breakdown20", signals.detect(bars(base + [9.0], last_vol=60000)))

    def test_cross20(self):
        sig = signals.detect(bars([10.0] * 40 + [11.0]))
        self.assertIn("cross20up", sig)
        self.assertIn("cross20dn", signals.detect(bars([10.0] * 40 + [9.0])))

    def test_gap_up(self):
        rows = bars([10.0] * 30)
        rows.append(["2026-01-02", 10.5, 10.6, 10.4, 10.5, 20000])
        self.assertIn("gapup", signals.detect(rows))
        self.assertNotIn("gapdn", signals.detect(rows))

    def test_new_high_strict(self):
        rising = [10 + i * 0.1 for i in range(260)]
        self.assertIn("newhigh", signals.detect(bars(rising)))
        self.assertNotIn("newhigh", signals.detect(bars(rising + [rising[-1] - 1])))

    def test_squeeze_narrow_range(self):
        self.assertIn("squeeze", signals.detect(bars([10.0, 10.3] * 15)))
        self.assertNotIn("squeeze", signals.detect(bars([10.0, 11.0] * 15)))

    def test_golden_cross_only_recent(self):
        series = [200 - i * (100 / 300) for i in range(300)] + [100 + i * 3 for i in range(1, 120)]
        hits = [n for n in range(250, len(series)) if "golden" in signals.detect(bars(series[:n]))]
        self.assertTrue(hits, "golden cross never detected")
        self.assertLessEqual(len(hits), 5)
        self.assertNotIn("golden", signals.detect(bars(series)))

    def test_double_bottom(self):
        down = [100 - i * (20 / 15) for i in range(16)]      # 100 → 80
        up = [80 + i for i in range(1, 11)]                   # → 90
        down2 = [90 - i * 0.95 for i in range(1, 11)]         # → 80.5
        up2 = [80.5 + i * 0.55 for i in range(1, 11)]         # → 86
        sig = signals.detect(bars(down + up + down2 + up2))
        self.assertIn("doublebottom", sig)
        self.assertNotIn("doubletop", sig)

    def test_double_top_mirror(self):
        up = [80 + i * (20 / 15) for i in range(16)]
        dn = [100 - i for i in range(1, 11)]
        up2 = [90 + i * 0.95 for i in range(1, 11)]
        dn2 = [99.5 - i * 0.55 for i in range(1, 11)]
        self.assertIn("doubletop", signals.detect(bars(up + dn + up2 + dn2)))

    def test_short_or_empty_history(self):
        self.assertEqual(signals.detect([]), [])
        self.assertIsInstance(signals.detect(bars([10.0] * 5)), list)


class Events(unittest.TestCase):
    def test_cash_dividend(self):
        e = signals.normalize_event({"code": "HNA", "type": "DIVIDEND", "locale": "VN", "typeDesc": "Cổ tức bằng tiền",
                                     "note": "Trả cổ tức năm 2025 (1600 đ/cp)", "dividend": 1600.0, "ratio": 16.0,
                                     "effectiveDate": "2027-01-04", "expiredDate": "2027-01-20"})
        self.assertEqual(e, {"c": "HNA", "d": "2027-01-04", "type": "DIVIDEND", "label": "Cổ tức tiền mặt",
                             "note": "Trả cổ tức năm 2025 (1600 đ/cp)", "value": 1600.0, "pay": "2027-01-20"})

    def test_stock_dividend_ratio(self):
        e = signals.normalize_event({"code": "AFX", "type": "STOCKDIV", "locale": "VN", "note": "tỷ lệ 100:30",
                                     "ratio": 30.0, "effectiveDate": "2026-12-09"})
        self.assertEqual((e["label"], e["value"]), ("Cổ tức cổ phiếu", 30.0))

    def test_meeting_and_record_date(self):
        m = signals.normalize_event({"code": "TNC", "type": "MEETING", "locale": "VN", "note": "ĐHĐCĐ", "effectiveDate": "2027-01-15"})
        self.assertEqual(m["label"], "Họp ĐHCĐ")
        r = signals.normalize_event({"code": "IDV", "type": "meetingRight", "locale": "VN", "note": "x", "effectiveDate": "2026-12-07"})
        self.assertEqual(r["label"], "Chốt quyền ĐHCĐ")

    def test_unsupported_or_english_dropped(self):
        self.assertIsNone(signals.normalize_event({"code": "X", "type": "LISTED", "locale": "VN", "effectiveDate": "2027-01-01"}))
        self.assertIsNone(signals.normalize_event({"code": "X", "type": "DIVIDEND", "locale": "EN", "effectiveDate": "2027-01-01"}))
        self.assertIsNone(signals.normalize_event({"code": "X", "type": "DIVIDEND", "locale": "VN"}))


class Holders(unittest.TestCase):
    def raw(self, name, pct, role="Cổ đông lớn", typ="COMPANY"):
        return {"code": "FPT", "shareholderName": name, "roleType": role, "shareholderType": typ,
                "numberOfShares": pct * 1e6 if pct is not None else None, "ownershipPct": pct, "effectiveDate": "2026-09-21"}

    def test_sorted_and_limited(self):
        rows = [self.raw(f"N{i}", i) for i in range(20)]
        out = signals.top_holders(rows, 5)
        self.assertEqual([h["name"] for h in out], ["N19", "N18", "N17", "N16", "N15"])
        self.assertEqual(out[0], {"name": "N19", "role": "Cổ đông lớn", "type": "COMPANY", "shares": 19e6, "pct": 19, "date": "2026-09-21"})

    def test_missing_pct_goes_last(self):
        rows = [self.raw("A", None), self.raw("B", 1.5)]
        self.assertEqual([h["name"] for h in signals.top_holders(rows)], ["B", "A"])


class ReviewFixes(unittest.TestCase):
    def test_illiquid_flat_stock_is_not_squeeze(self):
        self.assertNotIn("squeeze", signals.detect(bars([10.0] * 60, vol=0)))
        self.assertNotIn("squeeze", signals.detect(bars([10.0, 10.3] * 15, vol=500)))

    def test_illiquid_gap_ignored(self):
        rows = bars([10.0] * 30, vol=300)
        rows.append(["2026-01-02", 10.5, 10.6, 10.4, 10.5, 300])
        self.assertNotIn("gapup", signals.detect(rows))

    def test_new_high_needs_a_year_of_history(self):
        self.assertNotIn("newhigh", signals.detect(bars([10 + i * 0.1 for i in range(100)])))

    def test_room_impossible_values_are_none(self):
        self.assertIsNone(signals.foreign_summary([frow("2026-11-01", 0, cur=300, tot=100)])["room"])
        self.assertIsNone(signals.foreign_summary([frow("2026-11-01", 0, cur=-5, tot=100)])["room"])

    def test_holders_dedupe_keep_latest_per_name(self):
        rows = [
            {"shareholderName": "Nguyễn Minh Nhật", "roleType": "Chủ tịch", "ownershipPct": 4.32, "numberOfShares": 1, "effectiveDate": "2023-12-31"},
            {"shareholderName": "Nguyễn Minh Nhật", "roleType": "Chủ tịch", "ownershipPct": 4.32, "numberOfShares": 1, "effectiveDate": "2023-12-31"},
            {"shareholderName": "nguyễn minh nhật ", "roleType": "Chủ tịch", "ownershipPct": 3.0, "numberOfShares": 1, "effectiveDate": "2026-06-30"},
            {"shareholderName": "SCIC", "roleType": "Cổ đông lớn", "ownershipPct": 3.5, "numberOfShares": 1, "effectiveDate": "2020-01-01"},
        ]
        out = signals.top_holders(rows)
        self.assertEqual([(h["name"], h["pct"]) for h in out], [("SCIC", 3.5), ("nguyễn minh nhật", 3.0)])

    def test_fetch_rsi_flat_is_50(self):
        import fetch
        self.assertEqual(fetch.rsi([10.0] * 30), 50.0)
