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


if __name__ == "__main__":
    unittest.main()
