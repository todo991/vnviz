"""Nhóm C, phần Mỹ: nguồn thay cho FRED với lãi suất.

- Lợi suất trái phiếu chính phủ Mỹ (UST 1/2/5/10 năm): bảng lợi suất par hằng ngày của Bộ Tài chính Mỹ
  (home.treasury.gov), dạng XML, công khai, không cần khoá. Số của ngày giao dịch, đăng sau giờ đóng cửa.
- Lãi suất Fed funds hiệu dụng (EFFR) và biên trên mục tiêu: API công khai của Fed New York
  (markets.newyorkfed.org), không cần khoá. Số của ngày D đăng sáng ngày D+1 giờ Mỹ.
Dầu, đồng, chỉ số hàng hoá, CPI Mỹ và chỉ số USD vẫn lấy từ FRED.
"""
import datetime as dt
import json
import re

from net import get_text

TREASURY_XML = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
NYFED_EFFR = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json"

# thẻ trong XML Bộ Tài chính -> series_id
UST_TAGS = {"BC_1YEAR": "US_UST1Y", "BC_2YEAR": "US_UST2Y", "BC_5YEAR": "US_UST5Y", "BC_10YEAR": "US_UST10Y"}
COVERED = set(UST_TAGS.values()) | {"US_FFR_EFF", "US_FFR_UPPER"}


def parse_treasury_xml(xml, start):
    rows = []
    for block in re.findall(r"<m:properties>(.*?)</m:properties>", xml, re.S):
        d = re.search(r"<d:NEW_DATE[^>]*>(\d{4}-\d{2}-\d{2})", block)
        if not d or d.group(1) < start:
            continue
        day = d.group(1)
        for tag, sid in UST_TAGS.items():
            v = re.search(rf"<d:{tag}[^>]*>([-\d.]+)</d:{tag}>", block)
            if v:
                rows.append({"series_id": sid, "period_date": day, "period_label": day,
                             "value": float(v.group(1)), "release_date": day})
    return rows


def treasury(start, log):
    rows, today = [], dt.date.today()
    for year in sorted({int(start[:4]), today.year}):
        xml = get_text(TREASURY_XML, {"data": "daily_treasury_yield_curve", "field_tdr_date_value": year},
                       tries=3, timeout=90)
        got = parse_treasury_xml(xml, start)
        tags = sorted(set(re.findall(r"<d:(BC_\w+)", xml)))
        log.append(f"Bộ Tài chính Mỹ {year}: {len(got)} số; thẻ có trong XML: {tags[:16]}")
        rows += got
    return rows


def parse_nyfed(js):
    rows = []
    for r in js.get("refRates", []):
        day, v = r.get("effectiveDate"), r.get("percentRate")
        if not day or v is None:
            continue
        rows.append({"series_id": "US_FFR_EFF", "period_date": day, "period_label": day,
                     "value": float(v), "release_date": day})
        if r.get("targetRateTo") is not None:
            rows.append({"series_id": "US_FFR_UPPER", "period_date": day, "period_label": day,
                         "value": float(r["targetRateTo"]), "release_date": day})
    return rows


def nyfed(start, log):
    js = json.loads(get_text(NYFED_EFFR, {"startDate": start, "endDate": dt.date.today().isoformat()},
                             tries=3, timeout=90))
    rows = parse_nyfed(js)
    log.append(f"Fed New York: {len(rows)} số; trường: {sorted(js.get('refRates', [{}])[0].keys()) if js.get('refRates') else []}")
    return rows
