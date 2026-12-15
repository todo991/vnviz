"""Nhóm C: vĩ mô.

- Lợi suất UST: Bộ Tài chính Mỹ; Fed funds: Fed New York (src_us_macro.py), vì FRED hay không trả lời máy chạy GitHub.
- Dầu, đồng, chỉ số hàng hoá, CPI Mỹ, chỉ số USD: FRED (CSV công khai, không cần khoá).
- Vàng và tỷ giá USD/VND tham khảo quốc tế: gói npm @fawazahmed0/currency-api qua CDN jsDelivr
  (số đóng cửa ngày hôm trước; không phải tỷ giá NHNN).
- Việt Nam: CPI, lạm phát cơ bản, IIP, GDP (Cục Thống kê), tỷ giá trung tâm, M2 (NHNN) và PMI (S&P Global)
  đọc tự động ở src_vn_macro.py. Liên ngân hàng, TPCP, tín dụng vẫn nạp từ file inputs/vn_macro.csv
  (mỗi dòng ghi rõ kỳ dữ liệu, ngày công bố và nguồn); file này cũng là lớp dự phòng cho các số tự động.

Quy ước: period_date là ngày cuối kỳ (tháng -> ngày cuối tháng), release_date là ngày công bố/ngày lấy số.
Số tháng chỉ có một dòng mỗi kỳ, không bị trải ra thành dữ liệu ngày.
"""
import calendar
import csv
import datetime as dt
import io
import json
import os

from net import get_text

HERE = os.path.dirname(os.path.abspath(__file__))
MANUAL = os.path.join(HERE, "..", "inputs", "vn_macro.csv")

# series_id, tên, nước, đơn vị, tần suất, loại giá trị, nguồn, mã ở nguồn
SERIES = [
    # --- Việt Nam (file tay) ---
    ("VN_USDVND_CENTRAL", "Tỷ giá trung tâm USD/VND", "VN", "VND/USD", "D", "level", "NHNN (tự động) + file tay", ""),
    ("VN_IB_ON", "Lãi suất liên ngân hàng qua đêm", "VN", "%/năm", "D", "rate", "manual:SBV/VIRA", ""),
    ("VN_IB_1W", "Lãi suất liên ngân hàng 1 tuần", "VN", "%/năm", "D", "rate", "manual:SBV/VIRA", ""),
    ("VN_IB_1M", "Lãi suất liên ngân hàng 1 tháng", "VN", "%/năm", "D", "rate", "manual:SBV/VIRA", ""),
    ("VN_GB_1Y", "Lợi suất TPCP 1 năm", "VN", "%/năm", "D", "rate", "manual:HNX/VIRA", ""),
    ("VN_GB_2Y", "Lợi suất TPCP 2 năm", "VN", "%/năm", "D", "rate", "manual:HNX/VIRA", ""),
    ("VN_GB_5Y", "Lợi suất TPCP 5 năm", "VN", "%/năm", "D", "rate", "manual:HNX/VIRA", ""),
    ("VN_GB_10Y", "Lợi suất TPCP 10 năm", "VN", "%/năm", "D", "rate", "manual:HNX/VIRA", ""),
    ("VN_CPI_YOY", "CPI so cùng kỳ", "VN", "%", "M", "yoy", "NSO (tự động) + file tay", ""),
    ("VN_CPI_MOM", "CPI so tháng trước", "VN", "%", "M", "mom", "NSO (tự động) + file tay", ""),
    ("VN_CPI_YTD_AVG", "CPI bình quân từ đầu năm so cùng kỳ", "VN", "%", "M", "ytd", "NSO (tự động) + file tay", ""),
    ("VN_CORE_CPI_YOY", "Lạm phát cơ bản so cùng kỳ", "VN", "%", "M", "yoy", "NSO (tự động) + file tay", ""),
    ("VN_PMI_MFG", "PMI sản xuất", "VN", "điểm", "M", "level", "S&P Global (tự động) + file tay", ""),
    ("VN_CREDIT_YTD", "Tăng trưởng tín dụng từ đầu năm", "VN", "%", "M", "ytd", "manual:SBV", ""),
    ("VN_M2_YTD", "Tăng trưởng M2 so cuối năm trước", "VN", "%", "M", "ytd", "NHNN (tự động) + file tay", ""),
    ("VN_M2_BAL", "Tổng phương tiện thanh toán (số dư)", "VN", "tỷ đồng", "M", "level", "NHNN (tự động)", ""),
    ("VN_GDP_YOY", "GDP so cùng kỳ", "VN", "%", "Q", "yoy", "NSO (tự động) + file tay", ""),
    ("VN_IIP_YOY", "IIP so cùng kỳ", "VN", "%", "M", "yoy", "NSO (tự động) + file tay", ""),
    # Việt Nam đọc tự động từ Cục Thống kê (thêm ở src_vn_macro)
    ("VN_CORE_CPI_YTD_AVG", "Lạm phát cơ bản bình quân từ đầu năm so cùng kỳ", "VN", "%", "M", "ytd", "NSO (tự động)", ""),
    ("VN_IIP_MOM", "IIP so tháng trước", "VN", "%", "M", "mom", "NSO (tự động)", ""),
    # --- Thế giới (tự động) ---
    ("US_FFR_EFF", "Fed funds hiệu dụng", "US", "%", "D", "rate", "Fed New York", "EFFR"),
    ("US_FFR_UPPER", "Fed funds trần mục tiêu", "US", "%", "D", "rate", "Fed New York", "targetRateTo"),
    ("US_UST1Y", "Lợi suất UST 1 năm", "US", "%", "D", "rate", "Bộ Tài chính Mỹ", "BC_1YEAR"),
    ("US_UST2Y", "Lợi suất UST 2 năm", "US", "%", "D", "rate", "Bộ Tài chính Mỹ", "BC_2YEAR"),
    ("US_UST5Y", "Lợi suất UST 5 năm", "US", "%", "D", "rate", "Bộ Tài chính Mỹ", "BC_5YEAR"),
    ("US_UST10Y", "Lợi suất UST 10 năm", "US", "%", "D", "rate", "Bộ Tài chính Mỹ", "BC_10YEAR"),
    ("US_USD_BROAD", "Chỉ số USD rộng (Fed, thay cho DXY)", "US", "điểm", "D", "level", "FRED", "DTWEXBGS"),
    ("GL_WTI", "Dầu WTI", "GLOBAL", "USD/thùng", "D", "level", "FRED", "DCOILWTICO"),
    ("GL_BRENT", "Dầu Brent", "GLOBAL", "USD/thùng", "D", "level", "FRED", "DCOILBRENTEU"),
    ("GL_COPPER", "Đồng (giá TB tháng)", "GLOBAL", "USD/tấn", "M", "level", "FRED", "PCOPPUSDM"),
    ("GL_COMMOD_IDX", "Chỉ số giá hàng hoá IMF (TB tháng)", "GLOBAL", "điểm", "M", "level", "FRED", "PALLFNFINDEXM"),
    ("US_CPI", "CPI Mỹ (chỉ số)", "US", "điểm", "M", "level", "FRED", "CPIAUCSL"),
    ("GL_GOLD", "Vàng thế giới", "GLOBAL", "USD/oz", "D", "level", "currency-api", "xau"),
    ("VN_USDVND_MKT", "USD/VND tham khảo quốc tế", "VN", "VND/USD", "D", "level", "currency-api", "vnd"),
]

COLS = ["series_id", "name", "country", "unit", "frequency", "value_kind", "source", "source_code"]


def catalog():
    return [dict(zip(COLS, s)) for s in SERIES]


def month_end(y, m):
    return dt.date(y, m, calendar.monthrange(y, m)[1])


def fred(series_id, code, freq, start):
    txt = get_text("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": code, "cosd": start}, tries=2, timeout=40)
    rows = []
    today = dt.date.today().isoformat()
    for r in csv.DictReader(io.StringIO(txt)):
        d = r.get("observation_date") or r.get("DATE")
        v = r.get(code)
        if not d or v in (None, "", "."):
            continue
        date = dt.date.fromisoformat(d)
        if freq == "M":  # FRED ghi ngày đầu tháng; chuẩn hoá về cuối kỳ
            pdate, label = month_end(date.year, date.month), d[:7]
        else:
            pdate, label = date, d
        rows.append({"series_id": series_id, "period_date": pdate.isoformat(), "period_label": label,
                     "value": float(v), "release_date": today})
    return rows


def currency_api(days=10):
    """Vàng (USD/oz) và USD/VND cho `days` ngày gần nhất. Gói ngày D chứa số đóng cửa ngày D-1."""
    out = []
    today = dt.date.today()
    for k in range(days):
        pkg_day = today - dt.timedelta(days=k)
        url = f"https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{pkg_day:%Y.%-m.%-d}/v1/currencies/usd.min.json"
        try:
            usd = json.loads(get_text(url, tries=2))["usd"]
        except Exception:  # noqa: BLE001  (ngày chưa có gói)
            continue
        obs = (pkg_day - dt.timedelta(days=1)).isoformat()
        if usd.get("xau"):
            out.append({"series_id": "GL_GOLD", "period_date": obs, "period_label": obs,
                        "value": round(1 / usd["xau"], 2), "release_date": pkg_day.isoformat()})
        if usd.get("vnd"):
            out.append({"series_id": "VN_USDVND_MKT", "period_date": obs, "period_label": obs,
                        "value": round(usd["vnd"], 1), "release_date": pkg_day.isoformat()})
    return out


def manual(path=MANUAL):
    """File tay: series_id, period_label, value, release_date, source_note.
    period_label: 'YYYY-MM-DD' (ngày), 'YYYY-MM' (tháng), 'YYYYQn' (quý)."""
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(row for row in f if not row.startswith("#")):
            if not r.get("value"):
                continue
            lab = r["period_label"].strip()
            if len(lab) == 10:
                pdate = lab
            elif "Q" in lab:
                y, q = int(lab[:4]), int(lab[-1])
                pdate = month_end(y, q * 3).isoformat()
            else:
                pdate = month_end(int(lab[:4]), int(lab[5:7])).isoformat()
            out.append({"series_id": r["series_id"].strip(), "period_date": pdate, "period_label": lab,
                        "value": float(r["value"]), "release_date": r["release_date"].strip(),
                        "source": "manual: " + r.get("source_note", "").strip()})
    return out
