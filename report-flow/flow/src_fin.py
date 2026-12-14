"""Nhóm D: báo cáo tài chính và chỉ số.

Hiện có:
  - Chỉ số nguồn tính sẵn (P/E, P/B, ROE/ROA TTM, EPS, vốn hoá…): src_vndirect.ratios_latest (đã kiểm chứng).
  - Nạp BCTC từ file CSV chuẩn hoá (inputs/fin_items.csv hoặc file xuất từ nguồn khác),
    rồi tự tính chỉ số theo công thức cố định bên dưới.
  - BCTC quý từ VNDirect finfo (src_vnd_fin.py), chuẩn hoá ở fin_map.py.
  - vnstock 6 (nguồn FHSC) chỉ chạy khi có khoá FHSC_API_KEY.

Mã chỉ tiêu chuẩn hoá (cột item):
  Chung : total_assets, total_equity, total_debt (vay ngắn+dài hạn), cash (tiền + tương đương + đầu tư NH),
          revenue, gross_profit, ebit, ebitda, net_income (LNST cổ đông công ty mẹ), shares_out,
          cfo, cfi, cff, capex (số âm như trên BCLCTT)
  Ngân hàng: nii (thu nhập lãi thuần), toi (tổng thu nhập hoạt động), opex (chi phí hoạt động, số dương),
          loans (dư nợ cho vay KH, gộp), deposits (tiền gửi KH), casa (tiền gửi không kỳ hạn),
          npl (nợ nhóm 3-5), llr (dự phòng rủi ro cho vay), earning_assets (tài sản sinh lãi)
          Từ thuyết minh (Vietcap IQ, src_bank_notes.py): casa, loan_g1..loan_g5, npl, loans_classified (nhóm 1-5);
          llr_cust = chỉ dự phòng rủi ro cho vay KH (CĐKT VNDirect).
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FIN_CSV = os.path.join(HERE, "..", "inputs", "fin_items.csv")


def load_csv(path=FIN_CSV):
    """CSV: ticker,period_type,fiscal_year,fiscal_q,period_end,statement,item,value,release_date,source_note"""
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(row for row in f if not row.startswith("#")):
            if not r.get("value"):
                continue
            out.append({"ticker": r["ticker"], "period_type": r["period_type"], "fiscal_year": int(r["fiscal_year"]),
                        "fiscal_q": int(r.get("fiscal_q") or 0), "period_end": r.get("period_end"),
                        "statement": r.get("statement"), "item": r["item"], "value": float(r["value"]),
                        "release_date": r.get("release_date"), "source": "manual: " + r.get("source_note", "")})
    return out


def _div(a, b):
    return None if a is None or b in (None, 0) else a / b


def _avg(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return (a + b) / 2


def compute(cur, prev=None, prev_year=None, annualize=1, price=None, is_bank=False):
    """Tính chỉ số cho một kỳ.
    cur, prev (kỳ liền trước, để lấy bình quân số dư), prev_year (cùng kỳ năm trước, để tính tăng trưởng): dict item->value.
    annualize: 4 cho số quý (nhân dòng KQKD lên năm), 1 cho số năm.
    price: giá thị trường (đồng/cp) để tính P/E, P/B, EV/EBITDA."""
    prev = prev or {}
    py = prev_year or {}
    g = cur.get
    avg = lambda k: _avg(g(k), prev.get(k))  # noqa: E731
    flow = lambda k: None if g(k) is None else g(k) * annualize  # noqa: E731
    r = {}
    r["roe"] = _div(flow("net_income"), avg("total_equity"))
    r["roa"] = _div(flow("net_income"), avg("total_assets"))
    nd = None if g("total_debt") is None else g("total_debt") - (g("cash") or 0)
    r["net_debt"] = nd
    r["de"] = _div(g("total_debt"), g("total_equity"))
    if g("ebit") is not None:
        invested = None if g("total_equity") is None else g("total_equity") + (nd or 0)
        r["roic"] = _div(flow("ebit") * (1 - 0.2), invested)  # thuế suất giả định 20%
    r["gross_margin"] = _div(g("gross_profit"), g("revenue"))
    if g("cfo") is not None and not is_bank:   # FCF không có nghĩa với ngân hàng
        r["fcf"] = g("cfo") + (g("capex") or 0)
    r["eps"] = _div(flow("net_income"), g("shares_out"))
    r["bvps"] = _div(g("total_equity"), g("shares_out"))
    if price:
        r["pe"] = _div(price, r["eps"]) if r["eps"] and r["eps"] > 0 else None
        r["pb"] = _div(price, r["bvps"])
        if g("shares_out") and g("ebitda"):
            r["ev_ebitda"] = _div(price * g("shares_out") + (nd or 0), flow("ebitda"))
    for k in ("revenue", "net_income", "total_assets"):
        if g(k) is not None and py.get(k):
            r[f"{k}_yoy"] = g(k) / py[k] - 1
    if is_bank:
        r["nim"] = _div(flow("nii"), avg("earning_assets"))
        r["cir"] = _div(g("opex"), g("toi"))
        r["ldr"] = _div(g("loans"), g("deposits"))
        r["casa"] = _div(g("casa"), g("deposits"))
        r["npl"] = _div(g("npl"), g("loans_classified") or g("loans"))   # nợ nhóm 3-5 / dư nợ đã phân loại
        r["coverage"] = _div(g("llr_cust") or g("llr"), g("npl"))        # dự phòng cho vay KH / nợ nhóm 3-5
        if py.get("loans"):
            r["credit_yoy"] = _div(g("loans"), py["loans"]) - 1 if g("loans") else None
        if py.get("deposits"):
            r["deposit_yoy"] = _div(g("deposits"), py["deposits"]) - 1 if g("deposits") else None
    return {k: v for k, v in r.items() if v is not None}


FLOW_ITEMS = ("revenue", "gross_profit", "ebit", "ebitda", "net_income", "cfo", "cfi", "cff", "capex",
              "nii", "toi", "opex", "provision")


def _prev_q(y, q, n=1):
    i = y * 4 + (q - 1) - n
    return i // 4, i % 4 + 1


def ratios_from_items(items, prices=None, banks=()):
    """items: các dòng fact_fin_item. Trả về dòng fact_fin_ratio (method=computed).
    Số quý: dòng KQKD/LCTT lấy tổng 4 quý gần nhất (TTM) khi đủ 4 quý liên tiếp, nếu không thì nhân 4.
    Tăng trưởng doanh thu, lợi nhuận: so quý cùng kỳ năm trước. Số dư bình quân: kỳ này và cùng kỳ năm trước."""
    by = {}
    for it in items:
        key = (it["ticker"], it["period_type"], it["fiscal_year"], it["fiscal_q"])
        by.setdefault(key, {"period_end": it.get("period_end"), "v": {}})["v"][it["item"]] = it["value"]
    out = []
    for (t, pt, y, q), rec in sorted(by.items()):
        cur = rec["v"]
        py = by.get((t, pt, y - 1, q), {}).get("v")
        if pt == "Q":
            quarters = [by.get((t, pt) + _prev_q(y, q, n), {}).get("v") for n in range(4)]
            if all(quarters):
                cur = dict(cur)
                for k in FLOW_ITEMS:
                    if all(qv.get(k) is not None for qv in quarters):
                        cur[k] = sum(qv[k] for qv in quarters)
                ann = 1
            else:
                ann = 4
            prev = py   # bình quân số dư đầu và cuối 12 tháng
        else:
            prev, ann = by.get((t, pt, y - 1, 0), {}).get("v"), 1
        price = (prices or {}).get(t)
        res = compute(cur, prev, None, ann, price, is_bank=t in banks)
        if py:   # tăng trưởng theo quý cùng kỳ (doanh thu, LN) và số dư (tài sản, tín dụng, huy động)
            g = compute(rec["v"], None, py, 1, None, is_bank=t in banks)
            res.update({k: v for k, v in g.items() if k.endswith("_yoy")})
        as_of = rec["period_end"] or (f"{y}-12-31" if pt == "Y" else f"{y}-Q{q}")
        for k, v in res.items():
            out.append({"ticker": t, "as_of": as_of, "period_type": pt, "ratio": k, "value": v, "method": "computed"})
    return out
