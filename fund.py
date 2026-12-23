"""Hàm thuần (không gọi mạng) cho dữ liệu doanh nghiệp: báo cáo tài chính, chỉ số suy ra,
khuyến nghị, giao dịch nội bộ, tin tức. fetch_more.py lo phần tải về."""
import re

# Mô hình báo cáo của VNDirect: (cân đối kế toán, kết quả kinh doanh, lưu chuyển tiền tệ)
FORMS = {1: "NF", 2: "NF", 3: "NF", 101: "BK", 102: "BK", 103: "BK", 89: "SC", 90: "SC", 91: "SC",
         411: "IN", 412: "IN", 413: "IN"}

# khoá chuẩn -> mã chỉ tiêu, theo từng loại hình. Khoá ở COST được đổi thành số dương.
_COMMON = {"pbt": 23800, "tax": 22070, "pat": 23003, "ni": 23000, "ta": 12700, "liab": 13000, "eq": 14000,
           "chart": 14110, "mino": 14240, "cfo": 32000, "cfi": 33000, "cff": 34000, "iss": 33100}
ITEMS = {
    "NF": {"rev": 21001, "cogs": 22100, "gp": 23100, "sell": 22110, "adm": 22200, "finr": 21500, "finx": 22500,
           "int": 22510, "op": 23110, "ca": 11000, "cash": 11100, "sti": 11200, "rec": 11300, "inv": 11400,
           "fa": 12200, "cl": 13100, "std": 13110, "ltd": 13340, "dep": 22230, "capex": 32100, **_COMMON},
    "BK": {"nii": 421900, "fee": 423200, "rev": 421701, "adm": 22200, "ppop": 88888, "prov": 422900,
           "loan": 412100, "llr": 412200, "depo": 413300, "capex": 32100, **_COMMON},
    "SC": {"rev": 21001, "fvtpl": 700039, "mgn": 700044, "brk": 621110, "cogs": 622100, "gp": 23100, "adm": 22200,
           "finr": 21500, "finx": 22500, "int": 22509, "op": 23110, "ca": 11000, "cl": 13100, "std": 13110,
           "ltd": 13340, **_COMMON},
    "IN": {"rev": 21001, "prem": 21440, "gp": 23100, "sell": 22110, "adm": 22200, "finr": 21500, "finx": 22500,
           "op": 23110, "ca": 11000, "cash": 11100, "sti": 11200, "cl": 13100, **_COMMON},
}
COST = {"cogs", "sell", "adm", "finx", "int", "prov", "llr", "capex"}
STOCKS_ = {"ta", "liab", "eq", "chart", "mino", "ca", "cash", "sti", "rec", "inv", "fa", "cl", "std", "ltd", "loan", "llr", "depo"}
ITEM_CODES = sorted({c for m in ITEMS.values() for c in m.values()})
_BACK = {f: {c: k for k, c in m.items()} for f, m in ITEMS.items()}


def rnd(v):
    """Làm tròn gọn cho JSON: tỷ đồng, đủ 3 chữ số có nghĩa."""
    if v is None:
        return None
    a = abs(v)
    v = round(v, 2 if a < 10 else 1 if a < 1000 else 0)
    return int(v) if v == int(v) else v


def period(fiscal_date, report_type):
    y, m = int(fiscal_date[:4]), int(fiscal_date[5:7])
    return f"{y}-Q{(m - 1) // 3 + 1}" if report_type == "QUARTER" else str(y)


def build_fin(rows, max_q=14, max_y=11):
    """rows của financial_statements -> {mã: {f, q:[kỳ], Q:{khoá:[…]}, y:[năm], Y:{…}}} (tỷ đồng, cũ → mới)."""
    raw, forms = {}, {}
    for r in rows:
        try:
            f = FORMS.get(int(r["modelType"]))
            code = int(r["itemCode"])
        except (TypeError, ValueError, KeyError):
            continue
        v = r.get("numericValue")
        if f is None or v is None or not r.get("fiscalDate"):
            continue
        k = _BACK[f].get(code)
        if not k:
            continue
        p = period(r["fiscalDate"], r["reportType"])
        forms.setdefault(r["code"], {})
        # một mã có thể đổi mẫu báo cáo: lấy mẫu của kỳ mới nhất
        if p[:4] >= forms[r["code"]].get("p", ""):
            forms[r["code"]] = {"p": p[:4], "f": f}
        raw.setdefault(r["code"], {}).setdefault(f, {}).setdefault(p, {})[k] = (abs(v) if k in COST else v) / 1e9
    out = {}
    for c, byf in raw.items():
        f = forms[c]["f"]
        per = byf.get(f, {})
        o = {"f": f}
        for tag, key, n in (("q", "Q", max_q), ("y", "Y", max_y)):
            # kỳ hợp lệ phải có kết quả kinh doanh hoặc tổng tài sản khác 0
            ps = sorted(p for p, d in per.items() if ("Q" in p) == (tag == "q") and (d.get("ta") or d.get("rev") or d.get("ni")))[-n:]
            o[tag] = ps
            cols = {}
            for k in ITEMS[f]:
                a = [rnd(per[p].get(k)) for p in ps]
                if any(a):
                    cols[k] = a
            o[key] = cols
        if o["q"] or o["y"]:
            out[c] = o
    return out


def prev_period(p, n=1):
    if "Q" not in p:
        return str(int(p) - n)
    i = int(p[:4]) * 4 + int(p[-1]) - 1 - n
    return f"{i // 4}-Q{i % 4 + 1}"


def _at(fin, k, p):
    ps, d = (fin["q"], fin["Q"]) if "Q" in p else (fin["y"], fin["Y"])
    if p not in ps or k not in d:
        return None
    return d[k][ps.index(p)]


def ttm(fin, k, p):
    """Tổng 4 quý liên tiếp kết thúc ở p; None nếu thiếu quý nào."""
    v = [_at(fin, k, prev_period(p, i)) for i in range(4)]
    return sum(v) if all(x is not None for x in v) else None


def growth(a, b):
    """% tăng trưởng; None khi nền so sánh ≤ 0 (tỷ lệ không có ý nghĩa)."""
    return None if a is None or b is None or b <= 0 else (a / b - 1) * 100


def _div(a, b):
    return None if a is None or not b else a / b


def fscore(fin, p):
    """Điểm Piotroski (0-9) trên 4 quý gần nhất so với 4 quý trước đó. Chỉ cho doanh nghiệp thường, đủ số liệu."""
    if fin["f"] != "NF" or "Q" not in p:
        return None
    q = prev_period(p, 4)
    g = lambda k, at: _at(fin, k, at)
    ta1, ta0 = g("ta", p), g("ta", q)
    ni1, ni0, cfo1 = ttm(fin, "ni", p), ttm(fin, "ni", q), ttm(fin, "cfo", p)
    r1, r0 = ttm(fin, "rev", p), ttm(fin, "rev", q)
    gp1, gp0 = ttm(fin, "gp", p), ttm(fin, "gp", q)
    ca1, ca0, cl1, cl0 = g("ca", p), g("ca", q), g("cl", p), g("cl", q)
    if None in (ni1, ni0, cfo1, gp1, gp0, ca1, ca0) or not all((ta1, ta0, r1, r0, cl1, cl0)):
        return None
    l1, l0 = (g("ltd", p) or 0) / ta1, (g("ltd", q) or 0) / ta0
    iss = ttm(fin, "iss", p) or 0
    return sum((ni1 > 0, cfo1 > 0, ni1 / ta1 > ni0 / ta0, cfo1 > ni1, l1 <= l0, ca1 / cl1 > ca0 / cl0,
                iss <= 0, gp1 / r1 > gp0 / r0, r1 / ta1 > r0 / ta0))


def derive(fin, mc=None):
    """Các chỉ số đưa vào bảng lọc. mc: vốn hoá (tỷ đồng)."""
    o = {}
    qs, ys = fin["q"], fin["y"]
    p = qs[-1] if qs else None
    if p:
        o["fq"] = p
        o["revQ"] = growth(_at(fin, "rev", p), _at(fin, "rev", prev_period(p, 4)))
        o["niQ"] = growth(_at(fin, "ni", p), _at(fin, "ni", prev_period(p, 4)))
        rev, ni = ttm(fin, "rev", p), ttm(fin, "ni", p)
        o["revT"], o["niT"] = rev, ni
        o["revG"], o["niG"] = growth(rev, ttm(fin, "rev", prev_period(p, 4))), growth(ni, ttm(fin, "ni", prev_period(p, 4)))
        if rev and rev > 0 and ni is not None and abs(ni) < rev * 10:   # doanh thu gần 0 thì biên không có ý nghĩa
            o["npm"] = ni / rev * 100
        eq = _at(fin, "eq", p)
        if fin["f"] in ("NF", "SC") and eq and eq > 0:
            o["de"] = max(0, (_at(fin, "std", p) or 0) + (_at(fin, "ltd", p) or 0)) / eq
        if fin["f"] == "NF":
            cr = _div(_at(fin, "ca", p), _at(fin, "cl", p))
            if cr:
                o["cr"] = cr
            cfo, cap = ttm(fin, "cfo", p), ttm(fin, "capex", p)
            if cfo is not None:
                o["fcf"] = cfo - (cap or 0)
                if mc:
                    o["fcfy"] = o["fcf"] / mc * 100
            pbt, dep = ttm(fin, "pbt", p), ttm(fin, "dep", p)
            if pbt is not None and dep is not None:
                e = pbt + (ttm(fin, "int", p) or 0) + dep
                if mc and e > 0:
                    ev = mc + (_at(fin, "std", p) or 0) + (_at(fin, "ltd", p) or 0) + (_at(fin, "mino", p) or 0) \
                        - (_at(fin, "cash", p) or 0) - (_at(fin, "sti", p) or 0)
                    if ev > 0:
                        o["eve"] = ev / e
            o["fs"] = fscore(fin, p)
        # số quý có lãi liên tiếp tính từ quý mới nhất
        n = 0
        while (_at(fin, "ni", prev_period(p, n)) or 0) > 0:
            n += 1
        o["pq"] = n
    if len(ys) >= 4:
        a, b = _at(fin, "ni", ys[-1]), _at(fin, "ni", prev_period(ys[-1], 3))
        if a and b and a > 0 and b > 0:
            o["ni3"] = ((a / b) ** (1 / 3) - 1) * 100
    if "revG" in o and o["revG"] is None and len(ys) >= 2:
        o["revG"] = growth(_at(fin, "rev", ys[-1]), _at(fin, "rev", prev_period(ys[-1])))
    if "niG" in o and o["niG"] is None and len(ys) >= 2 and o.get("niT") is None:
        o["niG"] = growth(_at(fin, "ni", ys[-1]), _at(fin, "ni", prev_period(ys[-1])))
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in o.items() if v is not None}


# ---------- khuyến nghị ----------
REC = {"BUY": "Mua", "ADD": "Mua", "OUTPERFORM": "Khả quan", "ACCUMULATE": "Tích luỹ", "HOLD": "Nắm giữ", "NEUTRAL": "Trung lập",
       "MARKET PERFORM": "Trung lập", "MARKETPERFORM": "Trung lập", "UNDERPERFORM": "Kém khả quan", "REDUCE": "Giảm", "SELL": "Bán"}


def adj_factor(steps, day):
    """steps: [[ngày CUỐI của đoạn, giá gốc/giá điều chỉnh], …] tăng dần (xem fetch.adjust_steps).
    Hệ số tại `day` là của đoạn đầu tiên kết thúc từ ngày đó trở đi."""
    for d, v in steps or []:
        if day <= d:
            return v
    return 1.0


def clean_ratios(s):
    """Bỏ các tỷ lệ không thể đúng mà nguồn đôi khi trả về (free float âm, cổ tức 2.000%…)."""
    for k, lo, hi in (("ff", 0, 100), ("fo", 0, 100), ("room", 0, 100), ("dy", 0, 60), ("gm", -1000, 100)):
        if s.get(k) is not None and not lo <= s[k] <= hi:
            s[k] = None
    return s


def recs(rows, steps):
    """Chuẩn hoá khuyến nghị, giá mục tiêu quy về giá điều chỉnh (nghìn đồng), mới trước."""
    out, seen = [], set()
    for r in sorted(rows, key=lambda r: r.get("reportDate") or "", reverse=True):
        k = (r.get("firm"), r.get("reportDate"))
        if not r.get("reportDate") or k in seen:
            continue
        seen.add(k)
        f = adj_factor(steps, r["reportDate"])
        t = r.get("targetPrice")
        ty = (r.get("type") or "").upper()
        out.append({"d": r["reportDate"], "f": r.get("firm") or "", "r": REC.get(ty, (r.get("type") or "").title()),
                    "t": round(t / f, 2) if t else None, "o": round(t, 2) if t and abs(f - 1) > .005 else None})
    return out


def consensus(rs, price, since):
    """Trung bình giá mục tiêu mới nhất của mỗi công ty chứng khoán kể từ ngày `since`."""
    last = {}
    for r in rs:
        if r["d"] >= since and r["t"] and r["f"] not in last:
            last[r["f"]] = r["t"]
    if not last or not price:
        return {}
    avg = sum(last.values()) / len(last)
    return {"tp": round(avg, 2), "tpn": len(last), "up": round((avg / price - 1) * 100, 2)}


# ---------- tin tức và giao dịch nội bộ ----------
def news_kind(group, typ, title=""):
    """Nhóm tin hiển thị trên trang."""
    if group in ("analytic_report", "daily_report"):
        return "bc"                                      # báo cáo phân tích
    if typ in ("investor_transaction", "investor_trans_register", "treasury_stock"):
        return "nb"                                      # giao dịch nội bộ, cổ đông lớn
    if typ in ("dividend", "issue", "other_rights", "meeting") or group == "rights_disclosure":
        return "qu"                                      # quyền, cổ tức, đại hội
    if typ in ("financialstatement", "annual_report", "management_reports", "auditor"):
        return "tc"                                      # tài chính, kiểm toán
    if group == "disclosure":
        return "cb"                                      # công bố khác
    if group == "macro_news":
        return "vm"                                      # vĩ mô
    return "dn"                                          # báo chí: doanh nghiệp, hàng hoá, quốc tế


NOISE = {"etf", "os", "contact", "prospectus", "bond", "charter"}
_QTY = re.compile(r"(đã mua|đã bán|đăng ký mua|đăng ký bán)\s+([\d.,]+)\s*(?:CP|cổ phiếu)", re.I)
_HOSE = re.compile(r"(?:người nội bộ|cổ đông lớn|ngày không còn là cổ đông lớn|ngày trở thành cổ đông lớn|của CĐL)\s*[-:–]?\s*(.+)$", re.I)


def strip_code(title, code):
    t = " ".join((title or "").split())
    return t[len(code) + 1:].strip() if code and t.upper().startswith(code.upper() + ":") else t


def insider(title, code, typ):
    """Tách tiêu đề công bố thành {act, who, role, qty}. act: mua/ban/dkmua/dkban/khac."""
    t = strip_code(title, code)
    reg = typ == "investor_trans_register"
    m = _QTY.search(t)
    if m:
        verb = m.group(1).lower()
        act = ("dk" if "đăng ký" in verb else "") + ("mua" if "mua" in verb else "ban")
        parts = [x.strip() for x in t[:m.start()].strip(" -–").split(" - ") if x.strip()]
        return {"act": act, "who": parts[0] if parts else "", "role": ", ".join(parts[1:]),
                "qty": int(re.sub(r"\D", "", m.group(2)) or 0)}
    act = "dk" if reg else "bc"
    low = t.lower()
    if "trở thành cổ đông lớn" in low:
        act = "vao"
    elif "không còn là cổ đông lớn" in low:
        act = "ra"
    if low.endswith("cổ đông lớn") and act in ("vao", "ra"):
        who = re.split(r"\s+(?:không còn|trở thành|đã trở thành)", t, flags=re.I)[0]
        return {"act": act, "who": who, "role": "Cổ đông lớn", "qty": None}
    m = _HOSE.search(t)
    if not m or len(m.group(1)) > 90:
        return {"act": act, "who": "", "role": "", "qty": None}
    role = "Cổ đông lớn" if "cổ đông lớn" in low or "cđl" in low else "Người liên quan" if "liên quan" in low else "Người nội bộ"
    return {"act": act, "who": m.group(1).strip(), "role": role, "qty": None}


def percentile(xs, v):
    """Vị trí của v trong chuỗi xs (0-100)."""
    xs = [x for x in xs if x is not None]
    if v is None or len(xs) < 24:
        return None
    return round(sum(x <= v for x in xs) / len(xs) * 100)


def dividend_years(divs, today):
    """Số năm liên tiếp có chi cổ tức tiền mặt (năm nay chưa chi thì tính từ năm trước)."""
    ys = {int(d["d"][:4]) for d in divs if d["type"] == "DIVIDEND" and d["d"] <= today}
    y = int(today[:4])
    if y not in ys:
        y -= 1
    n = 0
    while y in ys:
        n += 1
        y -= 1
    return n
