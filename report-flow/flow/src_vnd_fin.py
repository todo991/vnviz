"""BCTC theo mã và kỳ từ VNDirect finfo (cùng nguồn công khai với giá và khối ngoại, không cần khoá).

financial_statements trả từng dòng (mã, loại báo cáo, mô hình, ngày kỳ, mã chỉ tiêu, giá trị);
financial_models cho tên chỉ tiêu theo từng mô hình (doanh nghiệp, ngân hàng, chứng khoán, bảo hiểm).
"""
import json
import time
import urllib.error

from net import get_json

BASE = "https://api-finfo.vndirect.com.vn/v4"
SOURCE = "VNDirect finfo"


def _get(path, params):
    return get_json(f"{BASE}/{path}", params)


def statements(codes, since="2022-01-01", report_type="QUARTER"):
    q = f"code:{','.join(codes)}~reportType:{report_type}~fiscalDate:gte:{since}"
    out, page = [], 1
    while True:
        d = _get("financial_statements", {"q": q, "size": 10000, "page": page, "sort": "fiscalDate"})
        out += d.get("data", [])
        if page >= d.get("totalPages", 1):
            return out
        page += 1


NOTES = "TT199/2014/TT-BTC,TT334/2016/TT-BTC,TT49/2014/TT-NHNN,TT200/2014/TT-BTC"
_MODEL_Q = None   # cách truy vấn financial_models chạy được


def _model_queries(mt, code):
    return [f"codeList:{code}~modelType:{mt}~note:{NOTES}~languageCode:vi",
            f"codeList:{code}~modelType:{mt}~languageCode:vi",
            f"modelType:{mt}~note:{NOTES}~languageCode:vi",
            f"modelType:{mt}~languageCode:vi",
            f"modelType:{mt}"]


def models(model_type, code):
    global _MODEL_Q
    mt = int(float(model_type))
    qs = _model_queries(mt, code)
    if _MODEL_Q is not None:
        qs = [qs[_MODEL_Q]] + qs
    for i, q in enumerate(qs):
        try:
            d = _get("financial_models", {"q": q, "size": 3000, "sort": "displayOrder:asc"})
        except Exception:  # noqa: BLE001
            continue
        if d.get("data"):
            if _MODEL_Q is None:
                _MODEL_Q = i
            return d["data"]
    return []


def _ikey(v):
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return str(v)


def period_of(fiscal_date, report_type):
    y, m = fiscal_date[:4], int(fiscal_date[5:7])
    return f"{y}-Q{(m - 1) // 3 + 1}" if report_type == "QUARTER" else y


def load(codes, since="2022-01-01", batch=10, pause=0.3, log=print):
    rows, names = [], {}
    for i in range(0, len(codes), batch):
        part = codes[i:i + batch]
        try:
            data = statements(part, since)
        except Exception as e:  # noqa: BLE001
            log(f"  [bỏ qua] {part[0]}…: {e}")
            continue
        for r in data:
            mt = int(float(r["modelType"])) if r.get("modelType") is not None else None
            if mt is not None and mt not in names:
                try:
                    names[mt] = {_ikey(m.get("itemCode")): (m.get("itemVnName") or m.get("itemEnName"),
                                                             m.get("displayLevel")) for m in models(mt, r["code"])}
                except Exception as e:  # noqa: BLE001
                    names[mt] = {}
                    log(f"  không lấy được tên chỉ tiêu mô hình {mt}: {e}")
            nm, lvl = names.get(mt, {}).get(_ikey(r.get("itemCode")), (None, None))
            rows.append({"ticker": r["code"], "statement": str(mt), "period": period_of(r["fiscalDate"], r.get("reportType", "QUARTER")),
                         "item_key": _ikey(r.get("itemCode")), "item_name": nm, "level": lvl, "value": r.get("numericValue")})
        log(f"  BCTC VNDirect: {min(i + batch, len(codes))}/{len(codes)} mã, {len(rows):,} dòng")
        time.sleep(pause)
    return rows


def probe(out_path, codes=("VCB", "FPT")):
    lines = []
    for code in codes:
        try:
            d = _get("financial_statements", {"q": f"code:{code}~reportType:QUARTER~fiscalDate:gte:2025-01-01",
                                              "size": 3000, "sort": "fiscalDate"})
            data = d.get("data", [])
            lines.append(f"== {code}: {d.get('totalElements')} dòng; khoá: {sorted(data[0].keys()) if data else '-'}")
            mts = sorted({r.get('modelType') for r in data}, key=str)
            lines.append(f"modelType: {mts}; kỳ: {sorted({r.get('fiscalDate') for r in data})}")
            for r in data[:5]:
                lines.append(json.dumps(r, ensure_ascii=False))
            for mt in mts:
                ms = models(mt, code)
                lines.append(f"   (cách truy vấn tên chỉ tiêu: {_MODEL_Q})")
                lines.append(f"-- mô hình {mt}: {len(ms)} chỉ tiêu; khoá {sorted(ms[0].keys()) if ms else '-'}")
                for m in ms[:6]:
                    lines.append("   " + json.dumps(m, ensure_ascii=False))
        except urllib.error.HTTPError as e:
            lines.append(f"== {code}: HTTP {e.code} {e.read()[:300]!r}")
        except Exception as e:  # noqa: BLE001
            lines.append(f"== {code}: LỖI {type(e).__name__}: {e}")
    # Danh mục đầy đủ chỉ tiêu của các mô hình hay gặp (doanh nghiệp, ngân hàng, chứng khoán, bảo hiểm)
    for mt in (1, 2, 3, 101, 102, 103):
        ms = models(mt, codes[0])
        lines.append(f"\n## Mô hình {mt}: {ms[0].get('modelVnDesc') if ms else ''} ({len(ms)} chỉ tiêu)")
        for m in ms:
            lines.append(f"{_ikey(m.get('itemCode'))}\t{m.get('displayLevel')}\t{m.get('itemVnName')}\t{m.get('companyForm')}\t{m.get('note')}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)
