import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import brief


def stock(c, pct, mc=5000, val=50e9, sec="Ngân hàng", fnet=0, sig=(), p=20, ce=22, fl=18, last="2026-12-16"):
    return {"c": c, "ex": "HOSE", "sec": sec, "pct": pct, "mc": mc, "val": val, "fnet": fnet,
            "sig": list(sig), "p": p, "ce": ce, "fl": fl, "last": last}


def market(stocks, as_of="2026-12-16"):
    return {"asOf": as_of, "signals": {"newhigh": "Đỉnh mới 52 tuần", "breakout20": "Vượt đỉnh 20 phiên"},
            "indices": {"VNINDEX": {"close": 1250.5, "chg": 10.2, "pct": 0.82, "adv": 200, "dec": 100, "unch": 50,
                                    "val": 20000e9},
                        "VN30": {"close": 1300.1, "chg": -3.0, "pct": -0.23}},
            "stocks": stocks}


class Breadth(unittest.TestCase):
    def test_counts_only_fresh_sessions_and_ceiling_floor(self):
        s = [stock("AAA", 6.9, p=22, ce=22), stock("BBB", -6.9, p=18, fl=18), stock("CCC", 0),
             stock("DDD", 1.0), stock("OLD", 5.0, last="2026-12-01"), dict(stock("NOTRADE", 0), vol=0)]
        b = brief.breadth(s, "2026-12-16")
        self.assertEqual(b, {"up": 2, "down": 1, "flat": 1, "ceil": 1, "floor": 1})


class Sectors(unittest.TestCase):
    def test_cap_weighted_and_sorted(self):
        s = [stock("A", 2.0, mc=1000, sec="X"), stock("B", 0.0, mc=3000, sec="X"),
             stock("C", -1.0, mc=1000, sec="Y")]
        out = brief.sector_moves(s, "2026-12-16")
        self.assertEqual([n for n, _ in out], ["X", "Y"])
        self.assertAlmostEqual(out[0][1], 0.5)


class Movers(unittest.TestCase):
    def test_filters_small_and_illiquid(self):
        s = [stock("BIG", 5.0), stock("TINY", 7.0, mc=100), stock("DRY", 6.0, val=1e9), stock("DOWN", -4.0)]
        up, down = brief.movers(s, "2026-12-16", n=5)
        self.assertEqual([x["c"] for x in up], ["BIG"])
        self.assertEqual([x["c"] for x in down], ["DOWN"])


class Foreign(unittest.TestCase):
    def test_total_and_top(self):
        s = [stock("A", 0, fnet=50e9), stock("B", 0, fnet=-80e9), stock("C", 0, fnet=10e9)]
        f = brief.foreign(s, "2026-12-16", n=2)
        self.assertEqual(f["total"], -20e9)
        self.assertEqual([x["c"] for x in f["buy"]], ["A", "C"])
        self.assertEqual([x["c"] for x in f["sell"]], ["B"])


class Upcoming(unittest.TestCase):
    def test_window_and_liquid_only(self):
        ev = [{"c": "AAA", "d": "2026-12-15", "label": "Cổ tức tiền mặt"},
              {"c": "AAA", "d": "2026-12-18", "label": "Cổ tức tiền mặt", "value": 1500},
              {"c": "TINY", "d": "2026-12-18", "label": "Họp ĐHCĐ"},
              {"c": "AAA", "d": "2027-01-30", "label": "Họp ĐHCĐ"}]
        s = [stock("AAA", 0), stock("TINY", 0, mc=100)]
        out = brief.upcoming(ev, s, "2026-12-16", days=7)
        self.assertEqual([(e["c"], e["d"]) for e in out], [("AAA", "2026-12-18")])


class Render(unittest.TestCase):
    def setUp(self):
        s = [stock("FPT", 3.1, fnet=40e9, sig=["newhigh"]), stock("VCB", -2.0, fnet=-60e9, sec="Ngân hàng")]
        self.b = brief.build(market(s), [], site="https://example.com/vnviz/")

    def test_markdown_has_core_sections_and_disclaimer(self):
        md = self.b["md"]
        self.assertIn("16/12/2026", md)
        self.assertIn("VN-Index", md)
        self.assertIn("1.250,50", md)
        self.assertIn("FPT", md)
        self.assertIn("Khối ngoại", md)
        self.assertIn("không phải khuyến nghị", md)

    def test_telegram_html_is_escaped_and_short(self):
        tg = self.b["tg"]
        self.assertLessEqual(len(tg), 4096)
        self.assertIn("<b>", tg)
        self.assertIn('href="https://example.com/vnviz/#ma-FPT"', tg)
        self.assertNotIn("**", tg)

    def test_escape(self):
        self.assertEqual(brief.esc("a<b>&"), "a&lt;b&gt;&amp;")

    def test_number_format(self):
        self.assertEqual(brief.vn(1234567.891, 2), "1.234.567,89")
        self.assertEqual(brief.pct(1.5), "+1,50%")
        self.assertEqual(brief.pct(-0.256), "-0,26%")
        self.assertEqual(brief.bil(-12.3e9), "-12,3 tỷ")


if __name__ == "__main__":
    unittest.main()
