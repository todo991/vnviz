"""Định dạng lưu lịch sử giá dài hạn theo cột, số nguyên (nhỏ gọn cho web).

Một hàng đầy đủ: [date 'YYYY-MM-DD', open, high, low, close (nghìn đồng, đã điều chỉnh), volume, foreign_net (đồng)].
Mã hoá: t0 = ngày đầu; dd = số ngày cách phiên trước; o/h/l/c = giá × 100; v = khối lượng; f = ròng khối ngoại (triệu đồng).
"""
import datetime as dt
import gzip

COLS = ("o", "h", "l", "c")


def encode(rows):
    out = {"t0": rows[0][0] if rows else None, "dd": [], "o": [], "h": [], "l": [], "c": [], "v": [], "f": []}
    prev = None
    for r in rows:
        d = dt.date.fromisoformat(r[0])
        out["dd"].append(0 if prev is None else (d - prev).days)
        prev = d
        for i, k in enumerate(COLS, 1):
            out[k].append(int(round((r[i] or 0) * 100)))
        out["v"].append(int(r[5] or 0))
        out["f"].append(int(round((r[6] if len(r) > 6 and r[6] else 0) / 1e6)))
    return out


def decode(e):
    rows, d = [], None
    for i, step in enumerate(e["dd"]):
        d = dt.date.fromisoformat(e["t0"]) if d is None else d + dt.timedelta(days=step)
        rows.append([d.isoformat(), e["o"][i] / 100, e["h"][i] / 100, e["l"][i] / 100, e["c"][i] / 100,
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
    """{MÃ: encode(...)} -> (danh sách [mã, ngày đầu, số phiên], bytes nén gzip). Không mất dữ liệu so với encode().
    Giá ghi theo chênh lệch: c và o so với giá đóng cửa phiên trước, h và l so với thân nến. Bản giải mã JS ở build_single.py."""
    s, meta = {k: bytearray() for k in STREAMS}, []
    for code, e in group.items():
        meta.append([code, e["t0"], len(e["c"])])
        prev = 0
        for dd, o, h, l, c, v, f in zip(*(e[k] for k in STREAMS)):
            for k, n in zip(STREAMS, (dd, o - prev, h - max(o, c), min(o, c) - l, c - prev, v, f)):
                _varint(s[k], n)
            prev = c
    return meta, gzip.compress(b"".join(bytes(s[k]) for k in STREAMS), 9, mtime=0)
