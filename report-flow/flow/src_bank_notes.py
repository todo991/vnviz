"""Thuyết minh BCTC ngân hàng (CASA, nợ theo nhóm) từ Vietcap IQ.

Endpoint công khai của trang nghiên cứu Vietcap (iq.vietcap.com.vn), không cần khoá:
  /api/iq-insight-service/v1/company/<mã>/financial-statement?section=NOTE
trả về các năm (lengthReport=5) và các quý (lengthReport=1..4), mỗi dòng là {mã chỉ tiêu: giá trị}.
Tên chỉ tiêu lấy từ /financial-statement/metrics. Chỉ tiêu cần dùng được chọn theo tên tiếng Việt,
nếu không đọc được tên thì dùng mã dự phòng bên dưới. Đây là endpoint nội bộ của công ty chứng khoán,
không có cam kết, nên mỗi lượt chạy ghi lại bản thăm dò để thấy ngay khi nguồn đổi.
"""
import json
import re
import time
import unicodedata

from net import get_json

BASE = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/company"
SOURCE = "Vietcap IQ"
HEADERS = {"Referer": "https://trading.vietcap.com.vn/", "Origin": "https://trading.vietcap.com.vn",
           "Accept": "application/json"}

# item chuẩn -> (các cụm tên tiếng Việt cần có, mã dự phòng)
TARGETS = {
    "casa":     (["tien gui khong ky han"], "nob66"),
    "loan_g1":  (["no du tieu chuan"], None),
    "loan_g2":  (["no can chu y"], "nob41"),
    "loan_g3":  (["no duoi tieu chuan"], "nob42"),
    "loan_g4":  (["no nghi ngo"], "nob43"),
    "loan_g5":  (["no co kha nang mat von"], "nob44"),
}


def _plain(s):
    s = unicodedata.normalize("NFD", str(s or "")).replace("đ", "d").replace("Đ", "D")
    s = re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip().lower()
    return re.sub(r"^(((\d+|[ivxl]+)[.)]\s*)|[-–•*+\s]+)+", "", s)   # bỏ số thứ tự đầu dòng


def _get(path, params=None):
    # Hạn chờ ngắn và ít lần thử: nguồn này không cam kết, treo thì bỏ qua chứ không giữ cả lượt chạy.
    return get_json(f"{BASE}/{path}", params, headers=HEADERS, tries=2, timeout=25)


def section(ticker, sec="NOTE"):
    d = _get(f"{ticker}/financial-statement", {"section": sec})
    if not d.get("successful", True) or not isinstance(d.get("data"), dict):
        raise RuntimeError(f"{ticker} {sec}: nguồn từ chối ({str(d)[:200]})")
    return (d["data"].get("years") or []) + (d["data"].get("quarters") or [])


CODE_RE = re.compile(r"^(nob|noa|bsb|bsa|isb|isa|cfb|cfa)\d+$")


def metric_names(ticker="VCB"):
    """{mã: tên tiếng Việt} đọc từ metrics, đi qua mọi dict có một trường giống mã chỉ tiêu."""
    try:
        d = _get(f"{ticker}/financial-statement/metrics")
    except Exception:  # noqa: BLE001
        return {}
    names = {}

    def walk(x):
        if isinstance(x, dict):
            code = next((v for v in x.values() if isinstance(v, str) and CODE_RE.match(v)), None)
            title = next((x[k] for k in ("titleVi", "titleVn", "vnName", "nameVi", "title", "name", "titleEn")
                          if isinstance(x.get(k), str) and not CODE_RE.match(x[k])), None)
            if code and title:
                names.setdefault(code, title)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    return names


def pick_codes(names):
    """Chọn mã cho từng item theo tên; một tên khớp nhiều mã thì lấy mã nhỏ nhất (dòng tổng đứng trước)."""
    plain = {c: _plain(n) for c, n in names.items() if c.startswith("nob")}
    chosen = {}
    for item, (needles, fallback) in TARGETS.items():
        hits = sorted((c for c, n in plain.items() if any(n.startswith(k) or n == k for k in needles)),
                      key=lambda c: int(re.sub(r"\D", "", c)))
        chosen[item] = hits[0] if hits else fallback
    return chosen


def period_of(row):
    n = int(row.get("lengthReport") or 0)
    y = int(row.get("yearReport") or 0)
    if 1 <= n <= 4:
        return f"{y}-Q{n}"
    return str(y) if n == 5 else None


def load(tickers, pause=0.4, log=print):
    """Trả về (dòng fact_fin_raw, tên chỉ tiêu). statement='VCI_NOTE'."""
    names = metric_names(tickers[0] if tickers else "VCB")
    raw, fails = [], 0
    for i, t in enumerate(tickers):
        try:
            rows = section(t, "NOTE")
            fails = 0
        except Exception as e:  # noqa: BLE001
            log(f"  [bỏ qua] thuyết minh {t}: {e}")
            fails += 1
            if fails >= 3 and not raw:
                raise RuntimeError(f"Vietcap IQ không trả lời 3 mã liền: {e}") from e
            continue
        for r in rows:
            p = period_of(r)
            if not p:
                continue
            for k, v in r.items():
                if isinstance(k, str) and k.startswith("nob") and isinstance(v, (int, float)):
                    raw.append({"ticker": t, "statement": "VCI_NOTE", "period": p, "item_key": k,
                                "item_name": names.get(k), "level": None, "value": float(v)})
        if (i + 1) % 7 == 0 or i + 1 == len(tickers):
            log(f"  thuyết minh Vietcap: {i + 1}/{len(tickers)} mã, {len(raw):,} dòng")
        time.sleep(pause)
    return raw, names


def quarter_end(y, q):
    import calendar
    m = q * 3
    return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def standardize(raw, codes):
    """fact_fin_raw (VCI_NOTE) -> fact_fin_item: casa, loan_g1..g5, npl (nhóm 3-5), loans_classified (nhóm 1-5)."""
    vals = {}
    for r in raw:
        if "-Q" not in r["period"] or r["value"] is None:
            continue
        vals.setdefault((r["ticker"], r["period"]), {})[r["item_key"]] = r["value"]
    out = []
    for (t, p), v in vals.items():
        it = {item: v[c] for item, c in codes.items() if c and c in v}
        g = [it.get(f"loan_g{n}") for n in range(1, 6)]
        if all(x is not None for x in g[2:]):
            it["npl"] = sum(g[2:])
            if all(x is not None for x in g):
                it["loans_classified"] = sum(g)
        if not any(it.get(k) for k in ("casa", "npl")):
            continue   # dòng rỗng (nguồn điền 0 cho kỳ chưa có thuyết minh)
        y, q = int(p[:4]), int(p[-1])
        for name, value in it.items():
            if value is None:
                continue
            out.append({"ticker": t, "period_type": "Q", "fiscal_year": y, "fiscal_q": q, "period_end": quarter_end(y, q),
                        "statement": "NOTE", "item": name, "value": value, "release_date": None, "source": SOURCE})
    return out


def probe(out_path, ticker="VCB"):
    """Ghi tên chỉ tiêu thuyết minh và số kỳ mới nhất của một ngân hàng, để kiểm mã và đơn vị."""
    lines = []
    names = metric_names(ticker)
    lines.append(f"== metrics {ticker}: {len(names)} mã có tên; mã thuyết minh: {sum(c.startswith('nob') for c in names)}")
    lines.append(f"Mã chọn theo tên: {json.dumps(pick_codes(names), ensure_ascii=False)}")
    try:
        rows = section(ticker, "NOTE")
        qs = sorted((r for r in rows if 1 <= int(r.get("lengthReport") or 0) <= 4),
                    key=lambda r: (r.get("yearReport"), r.get("lengthReport")))
        lines.append(f"== NOTE {ticker}: {len(rows)} dòng; quý mới nhất {period_of(qs[-1]) if qs else '-'}; "
                     f"khoá đầu: {sorted(rows[0].keys())[:12] if rows else '-'}")
        if qs:
            last = qs[-1]
            lines.append("Tiêu đề dòng: " + json.dumps({k: v for k, v in last.items() if not CODE_RE.match(str(k))},
                                                     ensure_ascii=False)[:600])
            for k in sorted((k for k in last if str(k).startswith("nob")), key=lambda c: int(re.sub(r"\D", "", c))):
                lines.append(f"{k}\t{last[k]}\t{names.get(k, '')}")
    except Exception as e:  # noqa: BLE001
        lines.append(f"== NOTE {ticker}: LỖI {type(e).__name__}: {e}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)
