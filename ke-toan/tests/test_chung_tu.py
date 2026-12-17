import datetime as dt, os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import chung_tu as ct
import xlsx

MST = "9999999901"


def hdon_xml(so="1", ngay="2026-11-05", ban=("CTY MAU BAN", "9999999902"), mua=("HKD MAU", MST),
             lines=((1, "Gạo", "kg", 10, 20000, 200000, "10%"),), tcthue=200000, tthue=20000, tong=220000,
             mccqt="M1-26-ABCDE-00000000001", ns=True, khhdon="C26TAA"):
    dl = "".join(f"<HHDVu><TChat>{t}</TChat><STT>{i + 1}</STT><THHDVu>{n}</THHDVu><DVTinh>{u}</DVTinh>"
                 f"<SLuong>{q}</SLuong><DGia>{p}</DGia><ThTien>{a}</ThTien><TSuat>{r}</TSuat></HHDVu>"
                 for i, (t, n, u, q, p, a, r) in enumerate(lines))
    xmlns = ' xmlns="http://laphoadon.gdt.gov.vn/2014/09/invoicexml/v1"' if ns else ""
    cqt = f"<MCCQT>{mccqt}</MCCQT>" if mccqt else ""
    return (f'<?xml version="1.0" encoding="UTF-8"?><HDon{xmlns}><DLHDon Id="data"><TTChung><PBan>2.0.1</PBan>'
            f"<THDon>HÓA ĐƠN GIÁ TRỊ GIA TĂNG</THDon><KHMSHDon>1</KHMSHDon><KHHDon>{khhdon}</KHHDon>"
            f"<SHDon>{so}</SHDon><NLap>{ngay}</NLap><DVTTe>VND</DVTTe></TTChung><NDHDon>"
            f"<NBan><Ten>{ban[0]}</Ten><MST>{ban[1]}</MST></NBan><NMua><Ten>{mua[0]}</Ten><MST>{mua[1]}</MST></NMua>"
            f"<DSHHDVu>{dl}</DSHHDVu><TToan><TgTCThue>{tcthue}</TgTCThue><TgTThue>{tthue}</TgTThue>"
            f"<TgTTTBSo>{tong}</TgTTTBSo></TToan></NDHDon></DLHDon>{cqt}</HDon>")


class Numbers(unittest.TestCase):
    def test_money(self):
        for s, v in [("1,234,567", 1234567), ("1.234.567", 1234567), ("-500,000", -500000), ("1.234.567,50", 1234567.5),
                     ("1,234,567.50", 1234567.5), ("2.000 VND", 2000), ("", 0), (None, 0), (1500.0, 1500),
                     ("12,5", 12.5), ("(300,000)", -300000)]:
            self.assertEqual(ct.money(s), v, s)

    def test_date(self):
        for s in ["05/11/2026", "05-11-2026", "2026-11-05", "05/11/2026 14:22:01", "2026-11-05T08:00:00", 46331]:
            self.assertEqual(ct.parse_date(s), dt.date(2026, 11, 5), s)
        self.assertIsNone(ct.parse_date("Tổng cộng"))

    def test_norm(self):
        self.assertEqual(ct.norm("  Số tiền GHI NỢ "), "so tien ghi no")
        self.assertEqual(ct.norm("Đường"), "duong")


class Invoices(unittest.TestCase):
    def test_parse_with_namespace_and_direction(self):
        hd = ct.parse_invoices(hdon_xml().encode(), "a.xml", MST)
        self.assertEqual(len(hd), 1)
        h = hd[0]
        self.assertEqual((h["huong"], h["so"], h["ky_hieu"], h["ngay"]), ("vao", "1", "1C26TAA", dt.date(2026, 11, 5)))
        self.assertEqual((h["tien_hang"], h["thue"], h["tong"]), (200000, 20000, 220000))
        self.assertEqual(h["ban_mst"], "9999999902")
        self.assertEqual(h["dong"][0]["ten"], "Gạo")

    def test_output_direction_and_wrapper(self):
        x = hdon_xml(ban=("HKD MAU", MST), mua=("Khách lẻ", ""), ns=False)
        wrapped = "<TDiep><DLieu>" + x.split("?>", 1)[1] + "</DLieu></TDiep>"
        self.assertEqual(ct.parse_invoices(wrapped.encode(), "b.xml", MST)[0]["huong"], "ra")

    def test_read_folder_and_zip(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "1.xml"), "w", encoding="utf-8").write(hdon_xml(so="1"))
            with zipfile.ZipFile(os.path.join(d, "p.zip"), "w") as z:
                z.writestr("inv/2.xml", hdon_xml(so="2"))
                z.writestr("readme.txt", "x")
            open(os.path.join(d, "hong.xml"), "w").write("<not-xml")
            hd, errs = ct.read_invoices([d], MST)
            self.assertEqual(sorted(h["so"] for h in hd), ["1", "2"])
            self.assertEqual(len(errs), 1)


class Bank(unittest.TestCase):
    def test_header_detection_with_preamble_and_debit_credit(self):
        rows = [["NGÂN HÀNG MẪU"], ["Sao kê tài khoản 0123"], [],
                ["STT", "Ngày giao dịch", "Số tham chiếu", "Số tiền ghi nợ", "Số tiền ghi có", "Số dư", "Nội dung"],
                ["1", "05/11/2026", "FT1", "", "1,100,000", "5,100,000", "KH A CHUYEN TIEN HD 15"],
                ["2", "06/11/2026", "FT2", "220,000", "", "4,880,000", "TT HD 1 CTY MAU BAN"],
                ["", "Tổng cộng", "", "220,000", "1,100,000", "", ""]]
        tx = ct.parse_bank_rows(rows)
        self.assertEqual(len(tx), 2)
        self.assertEqual((tx[0]["vao"], tx[0]["ra"]), (1100000, 0))
        self.assertEqual((tx[1]["vao"], tx[1]["ra"], tx[1]["so_du"]), (0, 220000, 4880000))
        self.assertEqual(tx[1]["noi_dung"], "TT HD 1 CTY MAU BAN")

    def test_signed_amount_column(self):
        rows = [["Date", "Description", "Amount", "Balance"],
                ["2026-11-05", "Salary", "-15,000,000", "1"], ["2026-11-06", "Payout Shopee", "3,000,000", "2"]]
        tx = ct.parse_bank_rows(rows)
        self.assertEqual([(t["vao"], t["ra"]) for t in tx], [(0, 15000000), (3000000, 0)])

    def test_no_header_raises(self):
        with self.assertRaises(ValueError):
            ct.parse_bank_rows([["a", "b"], ["c", "d"]])

    def test_classify(self):
        self.assertEqual(ct.classify("TRA LUONG THANG 11"), "Lương")
        self.assertEqual(ct.classify("Thu phi SMS Banking"), "Phí ngân hàng")
        self.assertEqual(ct.classify("NOP THUE NSNN"), "Thuế, ngân sách")
        self.assertEqual(ct.classify("Tien thue nha T11"), "Thuê mặt bằng")
        self.assertEqual(ct.classify("SHOPEE THANH TOAN"), "Sàn thương mại điện tử")
        self.assertEqual(ct.classify("abc"), "")


class Matching(unittest.TestCase):
    def test_match_by_amount_date_and_reference(self):
        hd = ct.parse_invoices(hdon_xml(so="15", ngay="2026-11-03", ban=("HKD", MST), mua=("KH A", "")), "x", MST) + \
             ct.parse_invoices(hdon_xml(so="1", ngay="2026-11-04"), "y", MST)
        tx = [{"ngay": dt.date(2026, 11, 5), "noi_dung": "KH A CK HD 15", "vao": 220000, "ra": 0, "so_du": None},
              {"ngay": dt.date(2026, 11, 6), "noi_dung": "TT HD 1", "vao": 0, "ra": 220000, "so_du": None},
              {"ngay": dt.date(2026, 11, 7), "noi_dung": "khac", "vao": 0, "ra": 220000, "so_du": None}]
        ct.match(hd, tx)
        self.assertIs(hd[0]["khop"], tx[0])
        self.assertIs(hd[1]["khop"], tx[1])
        self.assertIsNone(tx[2].get("khop"))

    def test_no_match_outside_window(self):
        hd = ct.parse_invoices(hdon_xml(ngay="2026-01-01"), "x", MST)
        tx = [{"ngay": dt.date(2026, 11, 5), "noi_dung": "", "vao": 0, "ra": 220000, "so_du": None}]
        ct.match(hd, tx)
        self.assertIsNone(hd[0]["khop"])


class Checks(unittest.TestCase):
    def issues(self, xmls, tx=None):
        hd = []
        for i, x in enumerate(xmls):
            hd += ct.parse_invoices(x.encode(), f"{i}.xml", MST)
        if tx is not None:
            ct.match(hd, tx)
        return ct.check(hd, tx)

    def test_clean_invoice_has_no_issue(self):
        self.assertEqual(self.issues([hdon_xml()]), [])

    def test_duplicate(self):
        out = self.issues([hdon_xml(), hdon_xml()])
        self.assertTrue(any("trùng" in i["noi_dung"] for i in out))

    def test_line_sum_and_total_mismatch(self):
        out = self.issues([hdon_xml(tcthue=210000, tong=231000, tthue=20000)])
        msgs = " ".join(i["noi_dung"] for i in out)
        self.assertIn("cộng tiền hàng", msgs)
        self.assertIn("tổng thanh toán", msgs)

    def test_missing_tax_code_and_foreign_invoice(self):
        out = self.issues([hdon_xml(mccqt=""), hdon_xml(so="9", mua=("NGUOI KHAC", "1111111111"))])
        msgs = " ".join(i["noi_dung"] for i in out)
        self.assertIn("mã của cơ quan thuế", msgs)
        self.assertIn("không có mã số thuế", msgs)

    def test_large_input_not_paid_by_bank(self):
        big = hdon_xml(lines=((1, "Máy", "cái", 1, 8000000, 8000000, "10%"),), tcthue=8000000, tthue=800000,
                       tong=8800000)
        out = self.issues([big], tx=[])
        self.assertTrue(any("không dùng tiền mặt" in i["noi_dung"] for i in out))
        self.assertFalse(any("không dùng tiền mặt" in i["noi_dung"] for i in self.issues([big])))  # không có sao kê

    def test_discount_lines_subtract(self):
        x = hdon_xml(lines=((1, "A", "c", 1, 300000, 300000, "10%"), (3, "Chiết khấu", "", 0, 0, 100000, "10%")))
        self.assertEqual(self.issues([x]), [])


class Workbook(unittest.TestCase):
    def test_xlsx_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.xlsx")
            xlsx.ghi(p, [("Sổ: 1/2", [["Ngày", "Số tiền", "Ghi chú"], [dt.date(2026, 11, 5), 1500000, "a & <b>"],
                                      [None, 2.5, ""]]), ("Khác", [["x"]])])
            rows = xlsx.doc(p)
            self.assertEqual(rows[0], ["Ngày", "Số tiền", "Ghi chú"])
            self.assertEqual(xlsx.serial_to_date(rows[1][0]), dt.date(2026, 11, 5))
            self.assertEqual(rows[1][1:], [1500000, "a & <b>"])
            self.assertEqual(rows[2], [None, 2.5])

    def test_read_shared_strings(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.xlsx")
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("xl/workbook.xml", '<workbook xmlns="m" xmlns:r="r"><sheets><sheet name="S" sheetId="1" '
                                              'r:id="rId1"/></sheets></workbook>')
                z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rId1" '
                                                         'Target="/xl/worksheets/s.xml"/></Relationships>')
                z.writestr("xl/sharedStrings.xml", '<sst><si><t>Ngày</t></si><si><r><t>Số </t></r><r><t>dư</t></r></si></sst>')
                z.writestr("xl/worksheets/s.xml", '<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c>'
                                                  '<c r="C1" t="s"><v>1</v></c></row></sheetData></worksheet>')
            self.assertEqual(xlsx.doc(p), [["Ngày", None, "Số dư"]])

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "1.xml"), "w", encoding="utf-8").write(hdon_xml())
            sk = os.path.join(d, "sk.csv")
            with open(sk, "w", encoding="utf-8-sig") as f:
                f.write("Ngày,Nội dung,Ghi nợ,Ghi có\n06/11/2026,TT HD 1,220000,\n07/11/2026,Phi SMS,11000,\n")
            out = os.path.join(d, "kq.xlsx")
            summary = ct.run(MST, [os.path.join(d, "1.xml")], sk, out)
            self.assertEqual(summary["hoa_don"], 1)
            self.assertEqual(summary["giao_dich"], 2)
            self.assertEqual(summary["khop"], 1)
            with zipfile.ZipFile(out) as z:
                self.assertEqual(len([n for n in z.namelist() if n.startswith("xl/worksheets/")]), 5)


if __name__ == "__main__":
    unittest.main()
