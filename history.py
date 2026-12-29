"""Định dạng lưu lịch sử giá dài hạn theo cột, số nguyên (nhỏ gọn cho web).

Một hàng đầy đủ: [date 'YYYY-MM-DD', open, high, low, close (nghìn đồng, đã điều chỉnh), volume, foreign_net (đồng)].
Mã hoá: t0 = ngày đầu; dd = số ngày cách phiên trước; o/h/l/c = giá × q (q = 100, hoặc 10000 với mã có giá điều chỉnh rất thấp, khi đó mới ghi q); v = khối lượng; f = ròng khối ngoại (triệu đồng).
"""
import datetime as dt
import gzip

COLS = ("o", "h", "l", "c")


def encode(rows, q=None):
    if q is None:
        q = 10000 if any(0 < (r[i] or 0) < 2 for r in rows for i in (3, 4)) else 100
    out = {"t0": rows[0][0] if rows else None, "dd": [], "o": [], "h": [], "l": [], "c": [], "v": [], "f": []}
    prev = None
    for r in rows:
        d = dt.date.fromisoformat(r[0])
        out["dd"].append(0 if prev is None else (d - prev).days)
        prev = d
        for i, k in enumerate(COLS, 1):
            out[k].append(int(round((r[i] or 0) * q)))
        out["v"].append(int(r[5] or 0))
        out["f"].append(int(round((r[6] if len(r) > 6 and r[6] else 0) / 1e6)))
    if q != 100:
        out["q"] = q
    return out


def decode(e):
    rows, d, q = [], None, e.get("q", 100)
    for i, step in enumerate(e["dd"]):
        d = dt.date.fromisoformat(e["t0"]) if d is None else d + dt.timedelta(days=step)
        rows.append([d.isoformat(), e["o"][i] / q, e["h"][i] / q, e["l"][i] / q, e["c"][i] / q,
                     e["v"][i], e["f"][i] * 1000000])
    return rows


def merge(*parts):
    """Gộp nhiều danh sách hàng, mỗi ngày một hàng (bản đến sau thắng), sắp theo ngày."""
    by = {}
    for p in parts:
        for r in p:
            by[r[0]] = r
    return [by[k] for k in sorted(by)]


# ---------- gói nhị phân cho dashboard một file ----------
STREAMS = ("dd", "o", "h", "l", "c", "v", "f")


def _varint(out, n):
    """Số nguyên có dấu -> zigzag, 7 bit mỗi byte."""
    n = n * 2 if n >= 0 else -n * 2 - 1
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    out.append(n)


def pack(group):
    """{MÃ: encode(...)} -> (danh sách [mã, ngày đầu, số phiên, q], bytes nén gzip). Không mất dữ liệu so với encode().
    Giá ghi theo chênh lệch: c và o so với giá đóng cửa phiên trước, h và l so với thân nến. Bản giải mã JS ở build_single.py."""
    s, meta = {k: bytearray() for k in STREAMS}, []
    for code, e in group.items():
        meta.append([code, e["t0"], len(e["c"]), e.get("q", 100)])
        prev = 0
        for dd, o, h, l, c, v, f in zip(*(e[k] for k in STREAMS)):
            for k, n in zip(STREAMS, (dd, o - prev, h - max(o, c), min(o, c) - l, c - prev, v, f)):
                _varint(s[k], n)
            prev = c
    return meta, gzip.compress(b"".join(bytes(s[k]) for k in STREAMS), 9, mtime=0)


def unpack(meta, data):
    """Ngược lại của pack()."""
    u, p, g = gzip.decompress(data), 0, {}
    for code, t0, _, q in meta:
        g[code] = {"t0": t0, **({"q": q} if q != 100 else {})}
    for k in STREAMS:
        for code, _, n, _ in meta:
            a = g[code][k] = []
            for _ in range(n):
                x = shift = 0
                while u[p] > 127:
                    x |= (u[p] & 127) << shift
                    shift += 7
                    p += 1
                x |= u[p] << shift
                p += 1
                a.append(-(x + 1) // 2 if x & 1 else x // 2)
    for e in g.values():
        prev = 0
        for i in range(len(e["c"])):
            e["o"][i] += prev
            e["c"][i] += prev
            e["h"][i] += max(e["o"][i], e["c"][i])
            e["l"][i] = min(e["o"][i], e["c"][i]) - e["l"][i]
            prev = e["c"][i]
    return g


# ---------- giữ giá điều chỉnh đúng khi mã chia tách sau ngày tải ----------
AD = ("adOpen", "adHigh", "adLow", "adClose")


def factor(steps, day):
    """Giá gốc / giá điều chỉnh hiện hành tại `day` (xem fetch.adjust_steps: mỗi đoạn ghi ngày CUỐI)."""
    return next((v for d, v in steps or [] if day <= d), 1.0)


def to_last_close(rows):
    """Đưa giá điều chỉnh về mức của phiên mới nhất trong `rows` (tăng dần theo ngày).
    Tối trước ngày giao dịch không hưởng quyền, nguồn đã trừ sẵn cổ tức của ngày hôm sau vào giá điều chỉnh,
    nên giá trên biểu đồ thấp hơn giá đóng cửa thật của chính phiên đó."""
    last = next((r for r in reversed(rows) if r.get("close") and r.get("adClose")), None)
    k = last["close"] / last["adClose"] if last else 1.0
    if abs(k - 1) > .0005:
        for r in rows:
            for f in AD:
                if r.get(f):
                    r[f] = round(r[f] * k, 4)
    return k


def uneven(rows, steps, since):
    """Có phiên nào kể từ `since` mà giá điều chỉnh không đúng mức hiện hành không."""
    return any(abs(r["close"] / r["adClose"] / factor(steps, r["date"]) - 1) > max(.006, .01 / r["adClose"])
               for r in rows if r["date"] >= since and r.get("close") and r.get("adClose"))


def drift(rows, steps, since):
    """Giá điều chỉnh đã lưu lệch bao nhiêu lần so với hiện hành (1.0 = đúng). Đo ở 20 phiên cũ nhất kể từ `since`,
    vì sự kiện mới làm thay đổi mọi phiên trước nó."""
    k = sorted(r["close"] / r["adClose"] / factor(steps, r["date"]) for r in
               [r for r in rows if r["date"] >= since and r.get("close") and r.get("adClose")][:20])
    return k[len(k) // 2] if k else 1.0


def rescale(rows, steps, since, k):
    """Quy giá điều chỉnh đã lưu về mức hiện hành: từ `since` tính theo hệ số từng ngày, trước đó nhân đều k."""
    for r in rows:
        if r.get("close") and r.get("adClose"):
            m = r["close"] / r["adClose"] / factor(steps, r["date"]) if r["date"] >= since else k
            for f in AD:
                if r.get(f):
                    r[f] = round(r[f] * m, 4)


def splice(rows, old, anchor):
    """Nối lịch sử trước 2013 (giá đã điều chỉnh về ngày `anchor`) vào `rows` (dòng của nguồn chính, tăng dần theo ngày)."""
    a = next((r for r in rows if r["date"] == anchor and r.get("close") and r.get("adClose")), None)
    if not a:
        return []
    k = a["adClose"] / a["close"]
    return [[r[0], *(round(x * k, 4) for x in r[1:5]), r[5], 0] for r in old if r[0] < rows[0]["date"]]
