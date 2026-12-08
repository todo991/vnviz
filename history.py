"""Định dạng lưu lịch sử giá dài hạn theo cột, số nguyên (nhỏ gọn cho web).

Một hàng đầy đủ: [date 'YYYY-MM-DD', open, high, low, close (nghìn đồng, đã điều chỉnh), volume, foreign_net (đồng)].
Mã hoá: t0 = ngày đầu; dd = số ngày cách phiên trước; o/h/l/c = giá × 100; v = khối lượng; f = ròng khối ngoại (triệu đồng).
"""
import datetime as dt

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
