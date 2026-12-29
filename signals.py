"""Hàm thuần (không gọi mạng) dùng bởi fetch.py: dòng tiền khối ngoại, tín hiệu kỹ thuật,
chuẩn hoá sự kiện và cổ đông. Có unit test trong tests/test_signals.py."""


def foreign_summary(rows):
    """Tóm tắt giao dịch khối ngoại của một mã từ các dòng theo ngày (API foreigns)."""
    if not rows:
        return {}
    rows = sorted(rows, key=lambda r: r["tradingDate"])
    last = rows[-1]
    net = [r.get("netVal") or 0 for r in rows]
    tot = last.get("totalRoom") or 0
    return {"fnet": last.get("netVal") or 0, "fbuy": last.get("buyVal") or 0, "fsell": last.get("sellVal") or 0,
            "f5": sum(net[-5:]), "f20": sum(net[-20:]),
            "room": _room(last.get("currentRoom") or 0, tot)}


def _room(cur, tot):
    """Room ngoại còn lại (% room); None khi dữ liệu nguồn vô lý."""
    if not tot or cur < 0 or cur > tot:
        return None
    return cur / tot * 100


SIGNALS = {
    "breakout20": "Vượt đỉnh 20 phiên kèm khối lượng", "breakdown20": "Thủng đáy 20 phiên kèm khối lượng",
    "golden": "Cắt vàng (SMA50 cắt lên SMA200)", "death": "Cắt tử thần (SMA50 cắt xuống SMA200)",
    "cross20up": "Giá cắt lên SMA20", "cross20dn": "Giá cắt xuống SMA20",
    "squeeze": "Tích luỹ biên độ hẹp (20 phiên dưới 8%)",
    "doubletop": "Mô hình hai đỉnh", "doublebottom": "Mô hình hai đáy",
    "gapup": "Mở cửa nhảy giá tăng (gap up)", "gapdn": "Mở cửa nhảy giá giảm (gap down)",
    "newhigh": "Đỉnh mới 52 tuần", "newlow": "Đáy mới 52 tuần",
    "rsiob": "Quá mua (RSI trên 70)", "rsios": "Quá bán (RSI dưới 30)",
}


def _sma(xs, n):
    out = [None] * len(xs)
    s = 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n:
            s -= xs[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _rsi(xs, n=14):
    if len(xs) <= n:
        return None
    g = l = 0.0
    for i in range(1, n + 1):
        d = xs[i] - xs[i - 1]
        g += max(d, 0); l += max(-d, 0)
    g /= n; l /= n
    for i in range(n + 1, len(xs)):
        d = xs[i] - xs[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n
        l = (l * (n - 1) + max(-d, 0)) / n
    if l == 0:
        return 50.0 if g == 0 else 100.0
    return 100 - 100 / (1 + g / l)


def _crossed(a, b, last):
    """a cắt lên b trong `last` phiên gần nhất."""
    n = len(a)
    return any(a[i] is not None and b[i] is not None and a[i - 1] is not None and b[i - 1] is not None
               and a[i] > b[i] and a[i - 1] <= b[i - 1] for i in range(max(1, n - last), n))


def _pivots(xs, lo, hi, k, want_max):
    out = []
    for i in range(max(lo, k), min(hi, len(xs) - k)):
        w = xs[i - k:i + k + 1]
        if xs[i] == (max(w) if want_max else min(w)) and len(set(w)) > 1:
            out.append(i)
    return out


def _double(h, l, c, top):
    n = len(c)
    if n < 30:
        return False
    piv = _pivots(h if top else l, n - 60, n, 5, top)
    if len(piv) < 2:
        return False
    p1, p2 = piv[-2], piv[-1]
    if p2 - p1 < 10:
        return False
    src = h if top else l
    a, b = src[p1], src[p2]
    if abs(a - b) / max(a, b) > 0.03:
        return False
    if top:
        trough = min(l[p1:p2 + 1])
        return trough <= 0.95 * min(a, b) and c[-1] < b * 0.97
    peak = max(h[p1:p2 + 1])
    return peak >= 1.05 * max(a, b) and c[-1] > b * 1.03


def detect(rows):
    """Phát hiện tín hiệu kỹ thuật ở phiên cuối của chuỗi [date, o, h, l, c, v, ...] (giá điều chỉnh)."""
    rows = [r for r in rows if r[4]]
    n = len(rows)
    if n < 2:
        return []
    o = [r[1] or r[4] for r in rows]; h = [r[2] or r[4] for r in rows]; l = [r[3] or r[4] for r in rows]
    c = [r[4] for r in rows]; v = [r[5] or 0 for r in rows]
    out = []
    # mã ít thanh khoản: giá đứng/nhảy vì không ai giao dịch, không phải tín hiệu
    liquid = n >= 20 and sum(v[-20:]) / 20 >= 10000 and sum(1 for x in v[-20:] if x > 0) >= 15
    if n >= 21:
        avg = sum(v[-21:-1]) / 20
        volok = avg > 0 and v[-1] > 1.5 * avg
        if c[-1] > max(h[-21:-1]) and volok:
            out.append("breakout20")
        if c[-1] < min(l[-21:-1]) and volok:
            out.append("breakdown20")
        s20 = _sma(c, 20)
        if c[-2] <= s20[-2] and c[-1] > s20[-1]:
            out.append("cross20up")
        if c[-2] >= s20[-2] and c[-1] < s20[-1]:
            out.append("cross20dn")
    if liquid:
        lo20 = min(l[-20:])
        if lo20 > 0 and (max(h[-20:]) - lo20) / lo20 < 0.08:
            out.append("squeeze")
    if n >= 201:
        s50, s200 = _sma(c, 50), _sma(c, 200)
        if _crossed(s50, s200, 5):
            out.append("golden")
        if _crossed(s200, s50, 5):
            out.append("death")
    if liquid and _double(h, l, c, True):
        out.append("doubletop")
    if liquid and _double(h, l, c, False):
        out.append("doublebottom")
    if liquid and o[-1] > h[-2] * 1.02:
        out.append("gapup")
    if liquid and o[-1] < l[-2] * 0.98:
        out.append("gapdn")
    if n >= 240:
        if h[-1] > max(h[-250:-1]):
            out.append("newhigh")
        if l[-1] < min(l[-250:-1]):
            out.append("newlow")
    r = _rsi(c[-120:])
    if r is not None and r > 70:
        out.append("rsiob")
    if r is not None and r < 30:
        out.append("rsios")
    return out


def reprice(rt, rows, events):
    """Nguồn chỉ tính lại vốn hoá, P/E, P/B, P/S, tỷ suất cổ tức vào ban đêm, nên buổi tối chúng còn theo giá phiên trước.
    Tính lại theo giá đóng cửa phiên mới nhất (với UPCoM, nguồn còn dùng giá bình quân thay cho giá đóng cửa).
    Cổ tức cổ phiếu và cổ phiếu thưởng làm tăng số cổ phiếu ngay đêm chốt quyền: mã vừa có sự kiện đó thì phải biết chắc
    nguồn đang tính theo phiên nào (vốn hoá / số cổ phiếu trùng giá đóng cửa phiên đó), không chắc thì để nguyên.
    rt: chỉ số theo đơn vị gốc; rows: giá tăng dần theo ngày; events: sự kiện của mã (như data/events.json)."""
    px = [(r["date"], r["close"] * 1000) for r in rows if r.get("close")][-7:]
    if not px or not rt.get("mc") or not rt.get("sh"):
        return rt
    (today, p), src, grow = px[-1], rt["mc"] / rt["sh"], 1.0
    split = [e for e in events if e["type"] in ("STOCKDIV", "KINDDIV") and e.get("value") and px[0][0] < e["d"] <= today]
    if split:
        day = next((d for d, q in reversed(px) if abs(q / src - 1) < .0015), None)
        if day is None:
            return rt
        for e in split:
            if e["d"] > day:
                grow *= 1 + e["value"] / 100
    elif not .5 < p / src < 2:
        return rt
    if grow == 1 and abs(p / src - 1) < .0005:
        return rt
    out = dict(rt, sh=rt["sh"] * grow, mc=p * rt["sh"] * grow)
    k = out["mc"] / rt["mc"]
    for f in ("pe", "pb", "ps"):
        if out.get(f) is not None:
            out[f] *= k
    if out.get("dy") is not None:
        out["dy"] /= k
    return out


EVENT_LABELS = {"DIVIDEND": "Cổ tức tiền mặt", "STOCKDIV": "Cổ tức cổ phiếu", "KINDDIV": "Cổ phiếu thưởng",
                "ISSUE": "Phát hành thêm", "MEETING": "Họp ĐHCĐ", "meetingRight": "Chốt quyền ĐHCĐ"}


def normalize_event(raw):
    """Chuẩn hoá một sự kiện quyền (API events); None nếu không hỗ trợ."""
    t = raw.get("type")
    if t not in EVENT_LABELS or raw.get("locale") != "VN" or not raw.get("effectiveDate"):
        return None
    value = raw.get("dividend") if t == "DIVIDEND" else raw.get("price") if t == "ISSUE" else raw.get("ratio")
    e = {"c": raw.get("code"), "d": raw["effectiveDate"], "type": t, "label": EVENT_LABELS[t],
         "note": (raw.get("note") or "").strip(), "value": value}
    if t == "DIVIDEND":
        e["pay"] = raw.get("expiredDate")
    return e


def top_holders(rows, n=15):
    """Cổ đông lớn / ban lãnh đạo, sắp theo tỷ lệ sở hữu giảm dần (thiếu tỷ lệ xếp cuối)."""
    latest = {}
    for r in rows:  # nguồn có bản ghi trùng và cũ: giữ bản mới nhất cho mỗi tên
        k = " ".join((r.get("shareholderName") or "").lower().split())
        if k not in latest or (r.get("effectiveDate") or "") > (latest[k].get("effectiveDate") or ""):
            latest[k] = r
    rows = sorted(latest.values(), key=lambda r: -(r.get("ownershipPct") if r.get("ownershipPct") is not None else -1))
    return [{"name": (r.get("shareholderName") or "").strip(), "role": (r.get("roleType") or "").strip(),
             "type": r.get("shareholderType"), "shares": r.get("numberOfShares"), "pct": r.get("ownershipPct"),
             "date": r.get("effectiveDate")} for r in rows[:n]]


def recently_traded_missing(listed, last_dates, as_of, days=7):
    """Mã có giao dịch trong `days` ngày gần nhất nhưng không có trong danh sách niêm yết.

    Dùng cho đợt chuyển cổ phiếu niêm yết từ HNX sang HOSE (phiên cuối trên HNX 23/12/2026,
    tạm ngừng 24-25/12, giao dịch trên HOSE từ 28/12): trong lúc chuyển, nguồn có thể tạm bỏ
    các mã này khỏi danh sách `status:listed`. Giữ chúng lại để trang và lịch sử không mất mã.
    `last_dates`: {mã: ngày giao dịch gần nhất 'YYYY-MM-DD'}."""
    if not as_of:
        return []
    import datetime as _dt
    cut = (_dt.date.fromisoformat(as_of) - _dt.timedelta(days=days)).isoformat()
    listed = set(listed)
    return sorted(c for c, d in last_dates.items() if d and d >= cut and c not in listed)


def untraded_dates(rows, date="date", vol="nmVolume"):
    """Các ngày mà cả thị trường không khớp cổ phiếu nào.

    Trước giờ mở cửa, API đã trả sẵn dòng của phiên hôm nay với khối lượng 0; nếu giữ lại
    thì cả trang sẽ hiện "phiên hôm nay, mọi mã 0%"."""
    tot = {}
    for r in rows:
        tot[r[date]] = tot.get(r[date], 0) + (r.get(vol) or 0)
    return {d for d, v in tot.items() if not v}
