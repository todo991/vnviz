"""Chuẩn hoá BCTC thô của VNDirect (fact_fin_raw) sang bộ chỉ tiêu chuẩn (fact_fin_item).

Mô hình VNDirect: 1/2/3 = CĐKT/KQKD/LCTT doanh nghiệp chung; 101/102/103 = ngân hàng.
Mã chỉ tiêu lấy từ danh mục financial_models (xem output/vnd_fin_probe.txt).
"""
import calendar

# item chuẩn -> danh sách (mô hình, mã chỉ tiêu, hệ số); cộng các thành phần có mặt
CORP = {
    "total_assets": [(1, 12700, 1)],
    "equity_all": [(1, 14000, 1)],
    "minority": [(1, 14240, 1)],
    "total_debt": [(1, 13110, 1), (1, 13340, 1)],
    "cash": [(1, 11100, 1), (1, 11200, 1)],
    "revenue": [(2, 21001, 1)],
    "gross_profit": [(2, 23100, 1)],
    "pbt": [(2, 23800, 1)],
    "interest_exp": [(2, 22510, 1)],
    "net_income": [(2, 23000, 1)],
    "depreciation": [(3, 22230, 1)],
    "cfo": [(3, 32000, 1)],
    "cfi": [(3, 33000, 1)],
    "cff": [(3, 34000, 1)],
    "capex": [(3, 32100, 1)],
}
BANK = {
    "total_assets": [(101, 12700, 1)],
    "equity_all": [(101, 14000, 1)],
    "minority": [(101, 14240, 1)],
    "net_income": [(102, 23000, 1)],
    "nii": [(102, 421900, 1)],
    "toi": [(102, 421701, 1)],
    "opex": [(102, 22200, 1)],
    "provision": [(102, 422900, 1)],
    "loans": [(101, 412100, 1), (101, 700491, 1)],      # cho vay KH gộp + mua nợ
    "llr": [(101, 412200, 1), (101, 700492, 1)],
    "llr_cust": [(101, 412200, 1)],                         # chỉ dự phòng cho vay KH, dùng cho bao phủ nợ xấu
    "deposits": [(101, 413300, 1)],
    "valuable_papers": [(101, 413600, 1)],
    "earning_assets": [(101, 411200, 1), (101, 411400, 1), (101, 411510, 1), (101, 412100, 1),
                       (101, 700491, 1), (101, 412310, 1), (101, 412320, 1)],
    "cfo": [(103, 32000, 1)],
    "cfi": [(103, 33000, 1)],
    "cff": [(103, 34000, 1)],
    "capex": [(103, 32100, 1)],
}
STATEMENT = {1: "BS", 2: "IS", 3: "CF", 101: "BS", 102: "IS", 103: "CF"}


def quarter_end(year, q):
    m = q * 3
    return f"{year}-{m:02d}-{calendar.monthrange(year, m)[1]:02d}"


def standardize(raw, shares=None, source="VNDirect finfo"):
    """raw: dòng fact_fin_raw (ticker, statement=mô hình, period 'YYYY-Qn', item_key, value).
    shares: {ticker: số cổ phiếu lưu hành hiện tại} (dùng cho mọi kỳ, là xấp xỉ)."""
    shares = shares or {}
    vals = {}
    models = {}
    for r in raw:
        try:
            mt, code = int(float(r["statement"])), int(float(r["item_key"]))
        except (TypeError, ValueError):
            continue
        if r["value"] is None or "-Q" not in r["period"]:
            continue
        key = (r["ticker"], r["period"])
        vals.setdefault(key, {})[(mt, code)] = r["value"]
        models.setdefault(r["ticker"], set()).add(mt)
    out = []
    for (t, p), v in vals.items():
        bank = bool(models[t] & {101, 102, 103})
        spec = BANK if bank else CORP
        if not bank and not (models[t] & {1, 2, 3}):
            continue   # chứng khoán, bảo hiểm: mô hình khác, chưa chuẩn hoá
        it = {}
        for name, parts in spec.items():
            got = [v[(mt, c)] * k for mt, c, k in parts if (mt, c) in v]
            if got:
                it[name] = sum(got)
        if "equity_all" in it:
            it["total_equity"] = it["equity_all"] - (it.get("minority") or 0)
        if bank:
            if "opex" in it:
                it["opex"] = abs(it["opex"])
            for k in ("llr", "llr_cust"):
                if k in it:
                    it[k] = abs(it[k])
        else:
            if "pbt" in it:
                it["ebit"] = it["pbt"] + abs(it.get("interest_exp") or 0)
                if "depreciation" in it:
                    it["ebitda"] = it["ebit"] + abs(it["depreciation"])
        if shares.get(t):
            it["shares_out"] = shares[t]
        y, q = int(p[:4]), int(p[-1])
        for name, value in it.items():
            if name in ("equity_all", "minority", "pbt", "interest_exp", "depreciation"):
                continue
            st = "BS" if name in ("total_assets", "total_equity", "total_debt", "cash", "loans", "llr", "llr_cust", "deposits",
                                  "earning_assets", "valuable_papers", "shares_out") else ("CF" if name in ("cfo", "cfi", "cff", "capex") else "IS")
            out.append({"ticker": t, "period_type": "Q", "fiscal_year": y, "fiscal_q": q, "period_end": quarter_end(y, q),
                        "statement": st, "item": name, "value": value, "release_date": None, "source": source})
    return out
