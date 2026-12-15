"""Nhóm C, phần Việt Nam: tự đọc số từ các trang công khai.

- Cục Thống kê (nso.gov.vn): báo cáo tình hình kinh tế – xã hội hằng tháng (đầu tháng sau).
  Đọc CPI so tháng trước, so cùng kỳ, CPI bình quân từ đầu năm, lạm phát cơ bản, IIP, và GDP khi là báo cáo quý.
- S&P Global (pmi.spglobal.com): thông cáo PMI sản xuất Việt Nam (ngày làm việc đầu tháng).
- NHNN (sbv.gov.vn): tỷ giá trung tâm (hằng ngày) và tổng phương tiện thanh toán (M2, hằng tháng).
  Cổng thống kê tín dụng và lãi suất liên ngân hàng (dttktt.sbv.gov.vn) không trả lời máy chạy GitHub, nên chỉ dò;
  tín dụng, liên ngân hàng, TPCP vẫn lấy từ file tay.

Số đọc được ghi với release_date là ngày đăng bài, period_date là ngày cuối kỳ, nên số tháng không bị lặp thành số ngày.
Trang nào không đọc được thì bỏ qua và ghi lý do vào file probe; file tay inputs/vn_macro.csv vẫn là lớp dự phòng.
"""
import datetime as dt
import html
import json
import re
import unicodedata
import urllib.parse

from net import get_text

NSO = "https://www.nso.gov.vn"
# Bài đã đọc được (12/2026), dùng làm mốc thử khi tìm kiếm không ra.
NSO_SEED = [NSO + "/bai-top/2026/12/bao-cao-tinh-hinh-kinh-te-xa-hoi-thang-muoi-mot-va-11-thang-nam-2026/"]
NSO_SLUG = "bao-cao-tinh-hinh-kinh-te"

PMI_HOME = "https://www.pmi.spglobal.com/"
PMI_SEED = ["https://www.pmi.spglobal.com/Public/Home/PressRelease/80f2fb0a24ff41c8b6a9bcea0ac48e14"]

SBV_SEED = "https://sbv.gov.vn/en/tien-mat-luu-thong-tren-tong-phuong-tien-thanh-toan"
SBV_WANT = ("tỷ giá trung tâm", "lãi suất thị trường liên ngân hàng", "tín dụng", "phương tiện thanh toán")

MONTHS_EN = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4}



# ---------- tiện ích ----------
def html_to_text(s):
    s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[ \t ]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s)


def vn_num(s):
    """'1,41' -> 1.41 ; '1.234,5' -> 1234.5"""
    return float(s.replace(".", "").replace(",", "."))


_PCT = r"(tăng|giảm)\s+(\d+(?:,\d+)?)\s*%"


def _signed(verb, num):
    v = vn_num(num)
    return -v if verb.lower() == "giảm" else v


def pct_after(text, start_pat, target, window=400):
    """Tìm câu bắt đầu bằng start_pat, lấy '(tăng|giảm) x% <target>' đầu tiên trong cửa sổ sau đó."""
    for m in re.finditer(start_pat, text):
        seg = text[m.start(): m.start() + window]
        seg = re.split(r"\.\s", seg)[0]  # gói trong một câu (số Việt dùng dấu chấm ngăn nghìn, không có khoảng trắng)
        mm = re.search(_PCT + r"\s*" + re.escape(target), seg) if target else re.search(_PCT, seg)
        if mm:
            return _signed(mm.group(1), mm.group(2))
    return None


def month_end(y, m):
    nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
    return nxt - dt.timedelta(days=1)


# ---------- Cục Thống kê ----------
def nso_period(title, url):
    """Kỳ dữ liệu (năm, tháng) của một báo cáo tháng/quý."""
    t = unicodedata.normalize("NFC", title or "").lower()
    m = re.search(r"(\d{1,2})\s+tháng(?:\s+đầu)?\s+năm\s+(\d{4})", t)
    if m:
        return int(m.group(2)), int(m.group(1))
    m = re.search(r"quý\s+(iv|iii|ii|i)\s+và\s+năm\s+(\d{4})", t)
    if m:
        return int(m.group(2)), ROMAN[m.group(1)] * 3
    m = re.search(r"va-(\d{1,2})-thang(?:-dau)?-nam-(\d{4})", url)
    if m:
        return int(m.group(2)), int(m.group(1))
    m = re.search(r"quy-(iv|iii|ii|i)-va-nam-(\d{4})", url)
    if m:
        return int(m.group(2)), ROMAN[m.group(1)] * 3
    m = re.search(r"/(\d{4})/(\d{2})/", url)  # báo cáo đăng đầu tháng sau
    if m and re.search(r"thang-mot-nam|thang-1-nam", url):
        return int(m.group(1)), 1
    return None


def parse_nso(text, year, month):
    """Trả về {series_id: giá trị} đọc được từ nội dung báo cáo."""
    out = {}
    cpi = r"Chỉ số giá tiêu dùng \(CPI\) (?:tháng|bình quân tháng)"
    out["VN_CPI_MOM"] = pct_after(text, cpi, "so với tháng trước")
    out["VN_CPI_YOY"] = pct_after(text, cpi, "so với cùng kỳ")
    m = re.search(r"Bình quân[^.;\n]{0,60}?năm \d{4},\s*CPI\s+" + _PCT, text, re.I)
    if m:
        out["VN_CPI_YTD_AVG"] = _signed(m.group(1), m.group(2))
        tail = text[m.end(): m.end() + 160]
        mm = re.search(r"lạm phát cơ bản\s+" + _PCT, tail, re.I)
        if mm:
            out["VN_CORE_CPI_YTD_AVG"] = _signed(mm.group(1), mm.group(2))
    out["VN_CORE_CPI_YOY"] = pct_after(text, r"Lạm phát cơ bản tháng", "so với cùng kỳ")
    iip = r"Chỉ số sản xuất (?:toàn ngành )?công nghiệp \(IIP\)"
    out["VN_IIP_MOM"] = pct_after(text, iip, "so với tháng trước", 300)
    out["VN_IIP_YOY"] = pct_after(text, iip, "so với cùng kỳ", 300)
    if month in (3, 6, 9, 12):
        out["VN_GDP_YOY"] = pct_after(text, r"Tổng sản phẩm trong nước \(GDP\) quý", "so với cùng kỳ", 300)
    return {k: v for k, v in out.items() if v is not None}


def _published(raw_html):
    for pat in (r'article:published_time"[^>]*?content="(\d{4}-\d{2}-\d{2})',
                r'content="(\d{4}-\d{2}-\d{2})[^"]*"[^>]*article:published_time',
                r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})',
                r'<time[^>]+datetime="(\d{4}-\d{2}-\d{2})'):
        m = re.search(pat, raw_html)
        if m:
            return m.group(1)
    return None


NSO_DATES = {}  # link -> ngày đăng, lấy từ wp-json


def nso_find(log, limit=8):
    """Tìm link các báo cáo tình hình kinh tế – xã hội gần đây."""
    urls = []
    q = "Báo cáo tình hình kinh tế xã hội"
    try:
        js = json.loads(get_text(NSO + "/wp-json/wp/v2/posts", {"search": q, "per_page": 20}, tries=2, timeout=60, safe=""))
        for p in js:
            if isinstance(p, dict) and p.get("link"):
                urls.append(p["link"])
                NSO_DATES[p["link"].rstrip("/") + "/"] = (p.get("date") or "")[:10] or None
        log.append(f"NSO wp-json: {len(js)} bài")
    except Exception as e:  # noqa: BLE001
        log.append(f"NSO wp-json lỗi: {e}")
    try:
        page = get_text(NSO + "/", {"s": q}, tries=2, timeout=60, safe="")
        urls += re.findall(r'href="(https?://www\.nso\.gov\.vn/[^"#?]+)"', page)
        log.append("NSO trang tìm kiếm: đọc được")
    except Exception as e:  # noqa: BLE001
        log.append(f"NSO trang tìm kiếm lỗi: {e}")
    urls = [u for u in urls if NSO_SLUG in u] + NSO_SEED
    seen, out = set(), []
    for u in urls:
        u = u.rstrip("/") + "/"
        if u not in seen:
            seen.add(u)
            out.append(u)
    out.sort(key=lambda u: re.search(r"/(\d{4}/\d{2})/", u).group(1) if re.search(r"/(\d{4}/\d{2})/", u) else "", reverse=True)
    return out[:limit]


def nso(log):
    rows = []
    for url in nso_find(log):
        try:
            raw = get_text(url, tries=2, timeout=60)
        except Exception as e:  # noqa: BLE001
            log.append(f"NSO lỗi {url}: {e}")
            continue
        text = html_to_text(raw)
        tm = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", raw) or re.search(r"(?is)<title>(.*?)</title>", raw)
        title = html_to_text(tm.group(1)).strip() if tm else ""
        per = nso_period(title, url)
        if not per:
            log.append(f"NSO không rõ kỳ: {title[:80]} ({url})")
            continue
        y, mth = per
        if (dt.date.today() - month_end(y, mth)).days > 400:  # chỉ giữ báo cáo trong khoảng 13 tháng gần nhất
            log.append(f"NSO bỏ báo cáo cũ {y}-{mth:02d}")
            continue
        rel = NSO_DATES.get(url) or _published(raw) or dt.date.today().isoformat()
        vals = parse_nso(text, y, mth)
        log.append(f"NSO {y}-{mth:02d} ({title[:70]}): {vals}")
        for sid, v in vals.items():
            if sid == "VN_GDP_YOY":
                pdate, label = month_end(y, mth), f"{y}Q{mth // 3}"
            else:
                pdate, label = month_end(y, mth), f"{y}-{mth:02d}"
            rows.append({"series_id": sid, "period_date": pdate.isoformat(), "period_label": label,
                         "value": v, "release_date": rel, "source": "Cục Thống kê: " + url})
    return rows


# ---------- S&P Global PMI ----------
def parse_pmi(text, release_date):
    if "Vietnam Manufacturing PMI" not in text:
        return None
    m = re.search(r"(?:at|to|from)\s+(\d{2}\.\d)\s+in\s+(" + "|".join(MONTHS_EN) + r")", text)
    if not m:
        return None
    mth = MONTHS_EN[m.group(2)]
    rd = dt.date.fromisoformat(release_date)
    y = rd.year - (1 if mth > rd.month else 0)
    return {"series_id": "VN_PMI_MFG", "period_date": month_end(y, mth).isoformat(), "period_label": f"{y}-{mth:02d}",
            "value": float(m.group(1)), "release_date": release_date}


def _pmi_release_date(text):
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTHS_EN) + r")\s+(\d{4})", text)
    if m:
        return dt.date(int(m.group(3)), MONTHS_EN[m.group(2)], int(m.group(1))).isoformat()
    return None


def pmi(log):
    links = []
    try:
        home = get_text(PMI_HOME, tries=2, timeout=60)
        for href, label in re.findall(r'href="([^"]*PressRelease[^"]*)"[^>]*>(.*?)</a>', home, re.S):
            if "vietnam" in (href + label).lower():
                links.append(urllib.parse.urljoin(PMI_HOME, href))
        log.append(f"PMI trang chủ: {len(links)} link Vietnam")
    except Exception as e:  # noqa: BLE001
        log.append(f"PMI trang chủ lỗi: {e}")
    rows = []
    for url in list(dict.fromkeys(links + PMI_SEED))[:6]:
        try:
            text = html_to_text(get_text(url, tries=2, timeout=60))
        except Exception as e:  # noqa: BLE001
            log.append(f"PMI lỗi {url}: {e}")
            continue
        rd = _pmi_release_date(text)
        r = parse_pmi(text, rd) if rd else None
        log.append(f"PMI {url[-32:]}: ngày {rd}, {r and (r['period_label'], r['value'])}")
        if r:
            r["source"] = "S&P Global: " + url
            rows.append(r)
    return rows


# ---------- NHNN ----------
SBV_FALLBACK = {
    "tỷ giá trung tâm": "https://sbv.gov.vn/tỷ-giá",
    "tổng phương tiện thanh toán": "https://sbv.gov.vn/tổng-phương-tiện-thanh-toán-và-tiền-gửi-của-khách-hàng-tại-tctd",
}


def _vn_date(s):
    d, m, y = s.split("/")
    return dt.date(int(y), int(m), int(d)).isoformat()


def parse_sbv_central(text):
    m = re.search(r"áp dụng cho ngày\s+(\d{1,2}/\d{1,2}/\d{4})", text)
    v = re.search(r"1 Đô la Mỹ\s*=\s*(\d{2}\.\d{3})\s*VND", text)
    if not (m and v):
        return None
    day = _vn_date(m.group(1))
    rel = re.search(r"Ngày ban hành\s+(\d{1,2}/\d{1,2}/\d{4})", text)
    return {"series_id": "VN_USDVND_CENTRAL", "period_date": day, "period_label": day,
            "value": vn_num(v.group(1)), "release_date": _vn_date(rel.group(1)) if rel else day}


def parse_sbv_m2(text, release_date):
    m = re.search(r"THÁNG\s+(\d{1,2})\s+NĂM\s+(\d{4})", text, re.I)
    v = re.search(r"Tổng phương tiện thanh toán\s*(?:\(\*\))?\s*([\d.]+)\s+(-?\d+(?:,\d+)?)", text)
    if not (m and v):
        return []
    y, mth = int(m.group(2)), int(m.group(1))
    base = {"period_date": month_end(y, mth).isoformat(), "period_label": f"{y}-{mth:02d}", "release_date": release_date}
    return [dict(base, series_id="VN_M2_YTD", value=vn_num(v.group(2))),
            dict(base, series_id="VN_M2_BAL", value=vn_num(v.group(1)))]


def sbv(log):
    """Đọc tỷ giá trung tâm và tổng phương tiện thanh toán; dò thêm các trang thống kê khác."""
    pages = dict(SBV_FALLBACK)
    others = []
    try:
        page = get_text(SBV_SEED, tries=2, timeout=60)
        for href, label in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
            lab = html_to_text(label).strip().lower()
            url = urllib.parse.urljoin(SBV_SEED, href)
            if lab == "tỷ giá trung tâm":
                pages["tỷ giá trung tâm"] = url
            elif lab.startswith("tổng phương tiện thanh toán"):
                pages["tổng phương tiện thanh toán"] = url
            elif any(w in lab for w in SBV_WANT):
                others.append((url, lab[:60]))
    except Exception as e:  # noqa: BLE001
        log.append(f"NHNN lỗi trang mốc, dùng link đã biết: {e}")
    rows = []
    today = dt.date.today().isoformat()
    for key, url in pages.items():
        try:
            text = html_to_text(get_text(url, tries=2, timeout=90))
        except Exception as e:  # noqa: BLE001
            log.append(f"NHNN {key} lỗi: {e}")
            continue
        got = [parse_sbv_central(text)] if key == "tỷ giá trung tâm" else parse_sbv_m2(text, today)
        got = [r for r in got if r]
        log.append(f"NHNN {key}: {[(r['series_id'], r['period_label'], r['value']) for r in got] or 'không đọc được'}")
        for r in got:
            r["source"] = "NHNN: " + url
        rows += got
    for url, lab in list(dict.fromkeys(others))[:6]:
        try:
            raw = get_text(url, tries=1, timeout=90)
            nums = re.findall(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+,\d+", html_to_text(raw))[:12]
            log.append(f"  dò {lab} -> {len(raw)} ký tự, số thấy: {nums}")
        except Exception as e:  # noqa: BLE001
            log.append(f"  dò {lab} -> lỗi {e}")
    return rows


def fetch(probe_path=None):
    log, rows = [], []
    for name, fn in (("NSO", nso), ("NHNN", sbv), ("PMI", pmi)):
        try:
            rows += fn(log)
        except Exception as e:  # noqa: BLE001
            log.append(f"{name} lỗi: {type(e).__name__}: {e}")
    if probe_path:
        with open(probe_path, "w", encoding="utf-8") as f:
            f.write(f"Dò nguồn vĩ mô Việt Nam {dt.datetime.now():%Y-%m-%d %H:%M}\n\n" + "\n".join(log) + "\n")
    return rows
