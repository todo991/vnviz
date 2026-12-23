#!/usr/bin/env python3
"""Tạo static/pre2013.json và static/index_pre2017.json từ bộ dữ liệu công khai của CafeF. Chỉ cần chạy một lần.

  python3 make_pre2013.py <CafeF.SolieuGD.Upto….zip> <CafeF.SolieuGD.Raw.Upto….zip> <CafeF.Index.Upto….zip>

Chỉ nhận mã có phiên trùng với nguồn chính (data/raw/prices, năm 2013) và giá gốc hai bên khớp nhau, để không
nối nhầm hai công ty dùng chung một mã. Giá được quy về mức của "ngày neo" (phiên trùng đầu tiên).
"""
import base64, datetime as dt, gzip, io, json, os, sys, zipfile

import history

ROOT = os.path.dirname(os.path.abspath(__file__))
iso = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"


def load(path, until):
    out = {}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            for line in io.TextIOWrapper(z.open(i), "utf-8-sig"):
                p = line.rstrip().split(",")
                if line[0] != "<" and p[1] < until:
                    out.setdefault(p[0].upper(), {})[p[1]] = [float(x) for x in p[2:7]]
    return out


def clean(adj, raw):
    """Hàng [ngày, o, h, l, c, v] tăng dần. Sửa hai kiểu lỗi điều chỉnh, khi giá đổi quá xa biên độ sàn giữa hai phiên liền nhau:
    nguồn quên điều chỉnh (giá gốc và giá điều chỉnh cùng rơi trên 30%) hoặc điều chỉnh sai ngày (giá gốc gần như không đổi)."""
    days, rows, k, fixed = sorted(set(adj) & set(raw)), [], 1.0, []
    for i in range(len(days) - 1, -1, -1):
        d = days[i]
        o, h, l, c, _ = adj[d]
        if min(o, h, l, c) <= 0:
            continue
        rows.append([iso(d), *(x * k for x in (o, max(o, h, l, c), min(o, h, l, c), c)), int(raw[d][4])])
        if i > 3:
            p = days[i - 1]
            gap = (dt.date.fromisoformat(iso(d)) - dt.date.fromisoformat(iso(p))).days
            if gap <= 7 and adj[p][3] > 0 and raw[p][3] > 0:
                a, r = c / adj[p][3], raw[d][3] / raw[p][3]
                if a < .7 and abs(a / r - 1) < .03:
                    k *= a
                    fixed.append((iso(d), round(a, 2), "quên"))
                elif not .75 < a < 1.33 and .85 < r < 1.15:
                    k *= a / r
                    fixed.append((iso(d), round(a, 2), "sai ngày"))
    return rows[::-1], fixed


def main(adj_zip, raw_zip, index_zip):
    A, B, V = load(adj_zip, "20140101"), load(raw_zip, "20140101"), {}
    for m in range(1, 13):
        with gzip.open(os.path.join(ROOT, f"data/raw/prices/2013-{m:02d}.json.gz"), "rt") as f:
            for r in json.load(f):
                if r.get("adClose") and r.get("close") and r.get("nmVolume"):
                    V.setdefault(r["code"], {})[r["date"].replace("-", "")] = r["close"]
    group, anchor, skipped = {}, {}, []
    for c in sorted(A):
        if c not in B or min(A[c]) >= "20130101" or c not in V:
            continue
        common = sorted(set(V[c]) & set(A[c]) & set(B[c]))[:20]
        if not common or sum(abs(V[c][d] - B[c][d][3]) < .06 for d in common) < .9 * len(common):
            skipped.append(c)
            continue
        a = common[0]
        rows, fixed = clean({d: v for d, v in A[c].items() if d <= a}, B[c])
        k = V[c][a] / A[c][a][3]
        rows = [[r[0], *(x * k for x in r[1:5]), r[5], 0] for r in rows if r[0] < "2013-01-01"]
        if fixed:
            print("  sửa điều chỉnh", c, fixed)
        if rows:
            group[c], anchor[c] = history.encode(rows, 10000), iso(a)
    os.makedirs(os.path.join(ROOT, "static"), exist_ok=True)
    meta, data = history.pack(group)
    assert history.unpack(meta, data) == group
    with open(os.path.join(ROOT, "static", "pre2013.json"), "w") as f:
        json.dump({"anchor": anchor, "m": meta, "b": base64.b64encode(data).decode()}, f, separators=(",", ":"))
    print(len(group), "mã,", sum(m[2] for m in meta), "phiên; bỏ vì không đối chiếu được:", skipped)

    X, idx = load(index_zip, "20170824"), {}
    for c, name in (("VNINDEX", "VNINDEX"), ("HNX", "HNX-INDEX")):
        idx[c] = [[iso(d), o, max(o, h, l, cl), min(o, h, l, cl), cl, int(v)] for d, (o, h, l, cl, v) in sorted(X[name].items()) if min(o, h, l, cl) > 0]
        print(c, len(idx[c]), idx[c][0], idx[c][-1])
    with open(os.path.join(ROOT, "static", "index_pre2017.json"), "w") as f:
        json.dump(idx, f, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
