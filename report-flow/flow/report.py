#!/usr/bin/env python3
"""Dựng report mẫu từ data/market.db -> report/report-YYYY-MM-DD.html (một file, mở thẳng bằng trình duyệt).

python3 flow/report.py [--db data/market.db] [--out report/]
"""
import argparse
import datetime as dt
import html
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db  # noqa: E402

E = html.escape


# ---------- định dạng ----------
def num(x, d=2):
    if x is None:
        return "–"
    s = f"{x:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x, d=2, sign=True):
    if x is None:
        return "–"
    return (("+" if x > 0 and sign else "") + num(x, d)) + "%"


def ty(x, d=0):  # đồng -> tỷ đồng
    return "–" if x is None else num(x / 1e9, d)


def cls(x):
    return "" if x is None or x == 0 else ("up" if x > 0 else "dn")


def vdate(s):
    try:
        return dt.date.fromisoformat(s[:10]).strftime("%d/%m/%Y")
    except Exception:  # noqa: BLE001
        return s or "–"


# ---------- biểu đồ SVG ----------
def svg_line_bars(dates, line, bars, w=760, h=240, line_label="", bar_label=""):
    """Đường (trục trái) + cột (trục phải, phần dưới)."""
    n = len(dates)
    if n < 2:
        return "<p class='muted'>Chưa đủ dữ liệu để vẽ.</p>"
    pad_l, pad_r, pad_t, pad_b = 52, 52, 14, 26
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    lv = [v for v in line if v is not None]
    lo, hi = min(lv), max(lv)
    rng = (hi - lo) or 1
    bmax = max([abs(b) for b in bars if b is not None] or [1])
    x = lambda i: pad_l + iw * i / (n - 1)  # noqa: E731
    y = lambda v: pad_t + ih * 0.62 * (1 - (v - lo) / rng)  # noqa: E731
    bw = max(2, iw / n * 0.6)
    base = pad_t + ih
    parts = []
    for i, b in enumerate(bars):
        if b is None:
            continue
        bh = ih * 0.33 * abs(b) / bmax
        parts.append(f"<rect x='{x(i) - bw / 2:.1f}' y='{base - bh:.1f}' width='{bw:.1f}' height='{bh:.1f}' class='bar{' neg' if b < 0 else ''}'/>")
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(line) if v is not None)
    parts.append(f"<polyline points='{pts}' class='ln'/>")
    for v in (lo, hi):
        parts.append(f"<text x='{pad_l - 6}' y='{y(v) + 4:.1f}' class='ax' text-anchor='end'>{num(v, 0)}</text>")
    for i in sorted({0, n // 2, n - 1}):
        parts.append(f"<text x='{x(i):.1f}' y='{h - 6}' class='ax' text-anchor='middle'>{vdate(dates[i])[:5]}</text>")
    legend = f"<text x='{pad_l}' y='{pad_t + 2}' class='lg'>— {E(line_label)}   ▮ {E(bar_label)}</text>"
    return f"<svg viewBox='0 0 {w} {h}' class='chart' role='img'>{''.join(parts)}{legend}</svg>"


def svg_bars(labels, vals, w=760, h=220, fmt=lambda v: num(v, 0)):
    n = len(vals)
    if not n:
        return "<p class='muted'>Chưa có dữ liệu.</p>"
    pad_l, pad_r, pad_t, pad_b = 52, 10, 10, 26
    iw, ih = w - pad_l - pad_r, h - pad_t - pad_b
    m = max(abs(v) for v in vals) or 1
    mid = pad_t + ih / 2
    bw = iw / n * 0.7
    parts = [f"<line x1='{pad_l}' x2='{w - pad_r}' y1='{mid}' y2='{mid}' class='zero'/>"]
    for i, v in enumerate(vals):
        bh = ih / 2 * abs(v) / m
        xx = pad_l + iw * (i + 0.15) / n
        yy = mid - bh if v > 0 else mid
        parts.append(f"<rect x='{xx:.1f}' y='{yy:.1f}' width='{bw:.1f}' height='{bh:.1f}' class='bar{' neg' if v < 0 else ''}'><title>{E(labels[i])}: {fmt(v)}</title></rect>")
    for i in sorted({0, n // 2, n - 1}):
        parts.append(f"<text x='{pad_l + iw * (i + 0.5) / n:.1f}' y='{h - 6}' class='ax' text-anchor='middle'>{E(labels[i])}</text>")
    parts.append(f"<text x='{pad_l - 6}' y='{pad_t + 8}' class='ax' text-anchor='end'>{fmt(m)}</text>")
    parts.append(f"<text x='{pad_l - 6}' y='{pad_t + ih}' class='ax' text-anchor='end'>{fmt(-m)}</text>")
    return f"<svg viewBox='0 0 {w} {h}' class='chart' role='img'>{''.join(parts)}</svg>"


def table(head, rows, num_cols=()):
    th = "".join(f"<th{' class=n' if i in num_cols else ''}>{E(h)}</th>" for i, h in enumerate(head))
    body = []
    for r in rows:
        tds = []
        for i, c in enumerate(r):
            if isinstance(c, tuple):  # (text, css)
                tds.append(f"<td class='{'n ' if i in num_cols else ''}{c[1]}'>{E(c[0])}</td>")
            else:
                tds.append(f"<td{' class=n' if i in num_cols else ''}>{E(str(c))}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    return f"<div class='tw'><table><thead><tr>{th}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"


# ---------- dữ liệu ----------
# Phiên đầu tiên cổ phiếu chuyển từ HNX giao dịch trên HOSE (thông báo của VNX ngày 09/12/2026).
HOSE_MERGE = "2026-12-28"


def q(con, sql, *a):
    return [dict(r) for r in con.execute(sql, a)]


def build(con):
    S = []  # các phần HTML
    idx_dates = [r["trade_date"] for r in q(con, "SELECT DISTINCT trade_date FROM fact_index_daily ORDER BY trade_date")]
    px_dates = [r["trade_date"] for r in q(con, "SELECT DISTINCT trade_date FROM fact_price_daily ORDER BY trade_date")]
    D = (px_dates or idx_dates or [dt.date.today().isoformat()])[-1]
    notes = []

    # ===== 1. Thị trường =====
    rows = []
    for code in ("VNINDEX", "VN30", "HNX", "HNX30", "UPCOM"):
        # Bỏ phiên khối lượng 0 (HNX, HNX30 phẳng từ 24/12/2026 sau khi cổ phiếu chuyển sang HOSE).
        hist = q(con, "SELECT * FROM fact_index_daily WHERE index_code=? AND trade_date<=? "
                      "AND (volume IS NULL OR volume<>0) ORDER BY trade_date", code, D)
        if not hist:
            continue
        last = hist[-1]
        gap = (dt.date.fromisoformat(D) - dt.date.fromisoformat(last["trade_date"])).days
        if gap > 10:  # chỉ số đã ngừng tính (HNX, HNX30 từ 28/12/2026)
            continue
        if gap > 0:  # chậm hơn phiên mới nhất, ví dụ HNX lúc cổ phiếu chuyển sàn tạm ngừng 24-25/12/2026
            code = f"{code} (phiên {vdate(last['trade_date'])})"
        c = lambda k: hist[-1 - k]["close"] if len(hist) > k else None  # noqa: E731
        r5, r20 = c(5), c(20)
        v20 = [h["value"] for h in hist[-21:-1] if h["value"]]
        avgv = statistics.mean(v20) if v20 else None
        rows.append([code, num(last["close"]), (pct(last["pct_change"]), cls(last["pct_change"])),
                     (pct((last["close"] / r5 - 1) * 100) if r5 else "–", cls(last["close"] - r5 if r5 else 0)),
                     (pct((last["close"] / r20 - 1) * 100) if r20 else "–", cls(last["close"] - r20 if r20 else 0)),
                     ty(last["value"]), pct((last["value"] / avgv - 1) * 100) if avgv and last["value"] else "–",
                     f"{last['advances'] or 0}/{last['declines'] or 0}/{last['unchanged'] or 0}"])
    vni = q(con, "SELECT trade_date, close, value FROM fact_index_daily WHERE index_code='VNINDEX' ORDER BY trade_date")[-60:]
    S.append("<h2>1. Thị trường</h2>")
    S.append(f"<p class='muted'>Phiên {vdate(D)}. Thanh khoản là giá trị khớp lệnh toàn sàn/rổ theo nguồn. "
             "So với TB20 là so với trung bình 20 phiên trước đó.</p>")
    if HOSE_MERGE <= D and HOSE_MERGE in idx_dates[-21:]:
        S.append(f"<p class='muted'>Từ {vdate(HOSE_MERGE)}, cổ phiếu niêm yết HNX chuyển sang HOSE: VN-Index và GT khớp HOSE gồm cả các mã này, "
                 "nên GT của VN-Index so với TB20 và biểu đồ thanh khoản HOSE bị gián đoạn ở mốc đó; HNX, HNX30 ngừng tính.</p>")
    S.append(table(["Chỉ số", "Đóng cửa", "1 phiên", "5 phiên", "20 phiên", "GT (tỷ đ)", "So với TB20", "Tăng/Giảm/Đứng"],
                   rows, num_cols=(1, 2, 3, 4, 5, 6)))
    if vni:
        S.append(svg_line_bars([r["trade_date"] for r in vni], [r["close"] for r in vni],
                               [(r["value"] or 0) / 1e9 for r in vni], line_label="VN-Index", bar_label="GT khớp HOSE (tỷ đ)"))

    # ===== 2. Dòng tiền =====
    S.append("<h2>2. Dòng tiền</h2>")
    mk = q(con, "SELECT * FROM v_flow_market_daily ORDER BY trade_date")
    if mk:
        last = mk[-1]
        pd = q(con, "SELECT trade_date, SUM(net_val) net, COUNT(*) n FROM fact_prop_daily GROUP BY trade_date ORDER BY trade_date")
        if pd:
            p5, p20 = sum(r["net"] for r in pd[-5:]), sum(r["net"] for r in pd[-20:])
            lab = "Tự doanh mua ròng (tỷ đ)" + ("" if pd[-1]["trade_date"] == last["trade_date"]
                                                else f", phiên có số gần nhất {vdate(pd[-1]['trade_date'])}")
            prop_row = [lab, (ty(pd[-1]["net"]), cls(pd[-1]["net"])), (ty(p5), cls(p5)), (ty(p20), cls(p20))]
        else:
            prop_row = ["Tự doanh mua ròng (tỷ đ)", "chưa có số", "", ""]
        f5 = sum(r["foreign_net"] for r in mk[-5:])
        f20 = sum(r["foreign_net"] for r in mk[-20:])
        S.append(table(["Chỉ tiêu (toàn bộ cổ phiếu 3 sàn)", "Phiên " + vdate(last["trade_date"]), "5 phiên", "20 phiên"], [
            ["GT khớp lệnh (tỷ đ)", ty(last["mkt_value"]), ty(sum(r["mkt_value"] for r in mk[-5:])), ty(sum(r["mkt_value"] for r in mk[-20:]))],
            ["Khối ngoại mua ròng (tỷ đ)", (ty(last["foreign_net"]), cls(last["foreign_net"])), (ty(f5), cls(f5)), (ty(f20), cls(f20))],
            ["Mua ròng / GT khớp", pct(last["foreign_net_to_mkt"] * 100 if last["foreign_net_to_mkt"] is not None else None),
             pct(f5 / sum(r["mkt_value"] for r in mk[-5:]) * 100), pct(f20 / sum(r["mkt_value"] for r in mk[-20:]) * 100)],
            ["Tỷ trọng giao dịch khối ngoại", pct((last["foreign_participation"] or 0) * 100, sign=False), "", ""],
            prop_row,
            ["Số mã tăng / giảm (A/D)", f"{last['advances']}/{last['declines']} ({num(last['ad_ratio'])})", "", ""],
            ["KL mã tăng / KL mã giảm", num(last["up_down_volume_ratio"]), "", ""],
        ], num_cols=(1, 2, 3)))
        m20 = mk[-20:]
        S.append("<h3>Khối ngoại mua/bán ròng 20 phiên (tỷ đ)</h3>")
        S.append(svg_bars([vdate(r["trade_date"])[:5] for r in m20], [r["foreign_net"] / 1e9 for r in m20]))

        top = q(con, "SELECT ticker, sector_l2, close, pct_change, value, foreign_net, foreign_net_to_value FROM v_flow_stock_daily "
                     "WHERE trade_date=? AND foreign_net IS NOT NULL ORDER BY foreign_net DESC", last["trade_date"])
        def trow(r):
            return [r["ticker"], r["sector_l2"] or "", num(r["close"]), (pct(r["pct_change"]), cls(r["pct_change"])),
                    ty(r["value"], 1), (ty(r["foreign_net"], 1), cls(r["foreign_net"])),
                    pct((r["foreign_net_to_value"] or 0) * 100, 1)]
        hd = ["Mã", "Ngành", "Giá", "%", "GT (tỷ)", "NN ròng (tỷ)", "NN ròng/GT mã"]
        S.append("<div class='two'><div><h3>Khối ngoại mua ròng nhiều nhất</h3>" + table(hd, [trow(r) for r in top[:10]], (2, 3, 4, 5, 6)) +
                 "</div><div><h3>Khối ngoại bán ròng nhiều nhất</h3>" + table(hd, [trow(r) for r in top[::-1][:10]], (2, 3, 4, 5, 6)) + "</div></div>")

        if pd:
            pdate = pd[-1]["trade_date"]
            ptop = q(con, "SELECT p.ticker, s.sector_l2, p.net_val, COALESCE(x.value,0)+COALESCE(x.pt_value,0) AS value FROM fact_prop_daily p "
                          "LEFT JOIN dim_security s ON s.ticker=p.ticker "
                          "LEFT JOIN fact_price_daily x ON x.ticker=p.ticker AND x.trade_date=p.trade_date "
                          "WHERE p.trade_date=? AND p.net_val<>0 ORDER BY p.net_val DESC", pdate)
            def prow(r):
                return [r["ticker"], r["sector_l2"] or "", (ty(r["net_val"], 1), cls(r["net_val"])),
                        pct((r["net_val"] / r["value"]) * 100, 1) if r["value"] else "–"]
            ph = ["Mã", "Ngành", "Tự doanh ròng (tỷ)", "Ròng/GT giao dịch mã"]
            S.append(f"<h3>Tự doanh phiên {vdate(pdate)}</h3>")
            S.append("<div class='two'><div><h4>Mua ròng nhiều nhất</h4>" + table(ph, [prow(r) for r in ptop[:10]], (2, 3)) +
                     "</div><div><h4>Bán ròng nhiều nhất</h4>" + table(ph, [prow(r) for r in ptop[::-1][:10]], (2, 3)) + "</div></div>")
            S.append("<p class='muted'>Tự doanh công ty chứng khoán theo VNDirect finfo, công bố sau giờ đóng cửa; "
                     "nguồn đôi khi thiếu trọn một phiên. GT giao dịch mã gồm khớp lệnh và thoả thuận, vì tự doanh hay mua bán thoả thuận.</p>")

        sec = q(con, "SELECT * FROM v_flow_sector_daily WHERE trade_date=? ORDER BY value DESC", last["trade_date"])
        sec5 = {r["sector_l2"]: r for r in q(con,
                "SELECT sector_l2, SUM(foreign_net) fn, SUM(value) v FROM v_flow_sector_daily WHERE trade_date IN "
                "(SELECT DISTINCT trade_date FROM fact_price_daily ORDER BY trade_date DESC LIMIT 5) GROUP BY sector_l2")}
        S.append("<h3>Dòng tiền theo ngành (ICB cấp 2)</h3>")
        S.append(table(["Ngành", "Số mã", "GT (tỷ)", "Tỷ trọng GT", "% (gia quyền GT)", "Tăng/Giảm", "NN ròng (tỷ)", "NN ròng 5 phiên (tỷ)"],
                       [[r["sector_l2"], r["n_stocks"], ty(r["value"]), pct(r["value_share"] * 100, 1, sign=False),
                         (pct(r["pct_change_value_wtd"]), cls(r["pct_change_value_wtd"])), f"{r['advances']}/{r['declines']}",
                         (ty(r["foreign_net"], 1), cls(r["foreign_net"])),
                         (ty(sec5.get(r["sector_l2"], {}).get("fn"), 1), cls(sec5.get(r["sector_l2"], {}).get("fn")))]
                        for r in sec if r["value"]], num_cols=(1, 2, 3, 4, 6, 7)))
    else:
        S.append("<p class='muted'>Chưa có dữ liệu giá theo mã.</p>")
        notes.append("Chưa có dữ liệu giá/khối ngoại theo mã.")

    # ===== 3. Hiệu suất ngành =====
    if len(px_dates) > 1:
        S.append("<h2>3. Hiệu suất nhóm ngành</h2>")
        need = {k: px_dates[-1 - k] for k in (1, 5, 20) if len(px_dates) > k}
        mcap = {r["ticker"]: r["value"] for r in q(con, "SELECT ticker, value FROM fact_fin_ratio WHERE ratio='market_cap'")}
        cur = {r["ticker"]: r for r in q(con, "SELECT p.ticker, p.adj_close, p.value, s.sector_l2 FROM fact_price_daily p "
                                             "LEFT JOIN dim_security s USING(ticker) WHERE trade_date=?", px_dates[-1])}
        past = {k: {r["ticker"]: r["adj_close"] for r in q(con, "SELECT ticker, adj_close FROM fact_price_daily WHERE trade_date=?", d)}
                for k, d in need.items()}
        agg = {}
        for t, r in cur.items():
            if not r["adj_close"] or not r["sector_l2"]:
                continue
            w = mcap.get(t) or 0
            a = agg.setdefault(r["sector_l2"], {"w": 0, **{k: [0, 0] for k in need}})
            a["w"] += w
            for k in need:
                p0 = past[k].get(t)
                if p0 and w:
                    a[k][0] += w * (r["adj_close"] / p0 - 1)
                    a[k][1] += w
        rows = []
        for s, a in agg.items():
            rr = [a[k][0] / a[k][1] * 100 if a[k][1] else None for k in need]
            rows.append((s, a["w"], rr))
        rows.sort(key=lambda r: -(r[2][0] or -999))
        S.append("<p class='muted'>Gia quyền theo vốn hoá (vốn hoá từ nguồn), dùng giá điều chỉnh.</p>")
        S.append(table(["Ngành", "Vốn hoá (nghìn tỷ)"] + [f"{k} phiên" for k in need],
                       [[s, num(w / 1e12, 0)] + [(pct(v), cls(v)) for v in rr] for s, w, rr in rows if w],
                       num_cols=tuple(range(1, 2 + len(need)))))

    # ===== 4. Vĩ mô =====
    S.append("<h2>4. Vĩ mô</h2>")
    S.append("<p class='muted'>Mỗi chỉ tiêu ghi đúng kỳ dữ liệu và ngày công bố; số tháng/quý không bị lặp thành số ngày.</p>")
    for title, freq_set in (("Lãi suất, tỷ giá, hàng hoá (ngày)", ("D", "W")), ("Chỉ tiêu tháng/quý", ("M", "Q", "Y"))):
        rows = []
        for s in q(con, "SELECT * FROM dim_macro_series ORDER BY country DESC, series_id"):
            if s["frequency"] not in freq_set:
                continue
            obs = q(con, "SELECT * FROM v_macro_latest WHERE series_id=? ORDER BY period_date", s["series_id"])
            if not obs:
                continue
            last, prev = obs[-1], (obs[-2] if len(obs) > 1 else None)
            ref = None
            if s["frequency"] == "D" and len(obs) > 1:  # so với khoảng 1 tháng trước
                cutoff = (dt.date.fromisoformat(last["period_date"]) - dt.timedelta(days=30)).isoformat()
                older = [o for o in obs if o["period_date"] <= cutoff]
                ref = older[-1] if older else obs[0]
            else:
                ref = prev
            chg = None if not ref else last["value"] - ref["value"]
            d = 2 if s["unit"] not in ("VND/USD", "USD/tấn", "tỷ đồng") else 0
            rows.append([s["name"], s["country"], last["period_label"], num(last["value"], d), E(s["unit"]),
                         (("+" if chg and chg > 0 else "") + num(chg, d)) if chg is not None else "–",
                         ref["period_label"] if ref else "–", vdate(last["release_date"]), (last["source"] or "")[:40]])
        if rows:
            S.append(f"<h3>{title}</h3>")
            S.append(table(["Chỉ tiêu", "Nước", "Kỳ", "Giá trị", "Đơn vị", "Thay đổi", "So với kỳ", "Ngày công bố/lấy số", "Nguồn"],
                           rows, num_cols=(3, 5)))
    miss = [s["name"] for s in q(con, "SELECT d.name FROM dim_macro_series d LEFT JOIN fact_macro_obs o USING(series_id) "
                                      "GROUP BY d.series_id HAVING COUNT(o.value)=0")]
    if miss:
        S.append("<p class='muted'>Chưa có số: " + E(", ".join(miss)) + ".</p>")

    # ===== 5. Định giá và BCTC =====
    S.append("<h2>5. Định giá và báo cáo tài chính</h2>")
    rat = {}
    for r in q(con, "SELECT ticker, ratio, value FROM fact_fin_ratio WHERE method='source'"):
        rat.setdefault(r["ticker"], {})[r["ratio"]] = r["value"]
    banks = [r["ticker"] for r in q(con, "SELECT ticker FROM dim_security WHERE is_bank=1 AND listed=1")]
    rows = []
    for t in banks:
        v = rat.get(t, {})
        if not v.get("market_cap"):
            continue
        rows.append([t, num(v.get("market_cap", 0) / 1e12, 0), num(v.get("pe"), 1), num(v.get("pb"), 2),
                     pct((v.get("roe_ttm") or 0) * 100, 1, sign=False) if v.get("roe_ttm") is not None else "–",
                     pct((v.get("roa_ttm") or 0) * 100, 2, sign=False) if v.get("roa_ttm") is not None else "–",
                     num(v.get("eps_ttm"), 0), pct((v.get("foreign_own") or 0) * 100, 1, sign=False) if v.get("foreign_own") is not None else "–"])
    rows.sort(key=lambda r: -float(r[1].replace(".", "").replace(",", ".") or 0))
    if rows:
        S.append("<h3>Ngân hàng niêm yết: chỉ số nguồn tính sẵn</h3>")
        S.append(table(["Mã", "Vốn hoá (nghìn tỷ)", "P/E", "P/B", "ROE TTM", "ROA TTM", "EPS TTM (đ)", "Sở hữu NN"],
                       rows, num_cols=(1, 2, 3, 4, 5, 6, 7)))
        S.append("<p class='muted'>ROE/ROA: bình quân 5 quý theo cách tính của nguồn.</p>")
    comp = q(con, "SELECT ticker, as_of, ratio, value FROM fact_fin_ratio WHERE method='computed'")
    if comp:
        by = {}
        for r in comp:
            by.setdefault(r["ticker"], {}).setdefault(r["as_of"], {})[r["ratio"]] = r["value"]
        latest = {t: (max(d), d[max(d)]) for t, d in by.items()}
        P = lambda v, d=1: pct(v * 100, d, sign=False) if v is not None else "–"  # noqa: E731
        G = lambda v: pct(v * 100, 1) if v is not None else "–"  # noqa: E731
        bank_set = set(banks)
        brows = []
        for t, (a, v) in latest.items():
            if t in bank_set and v.get("nim") is not None:
                brows.append([t, a[:7], P(v.get("nim"), 2), P(v.get("cir")), P(v.get("ldr")), P(v.get("casa")),
                              P(v.get("npl"), 2), P(v.get("coverage"), 0), G(v.get("credit_yoy")),
                              G(v.get("deposit_yoy")), G(v.get("net_income_yoy")), P(v.get("roe")), P(v.get("roa"), 2)])
        if brows:
            brows.sort(key=lambda r: r[0])
            S.append("<h3>Ngân hàng: chỉ số tự tính từ BCTC quý gần nhất</h3>")
            S.append(table(["Mã", "Kỳ", "NIM", "CIR", "Cho vay/Tiền gửi KH", "CASA", "Nợ xấu", "Bao phủ nợ xấu",
                            "Tín dụng YoY", "Huy động YoY", "LNST quý YoY", "ROE", "ROA"], brows, num_cols=tuple(range(2, 13))))
            S.append("<p class='muted'>NIM, ROE, ROA dùng thu nhập 4 quý gần nhất và số dư bình quân đầu và cuối 12 tháng. "
                     "Tài sản sinh lãi gồm tiền gửi NHNN, tiền gửi và cho vay TCTD, chứng khoán kinh doanh và đầu tư, cho vay KH gộp, mua nợ. "
                     "Cho vay/Tiền gửi KH là tỷ lệ thô từ bảng cân đối, không phải LDR theo quy định. "
                     "CASA = tiền gửi không kỳ hạn / tiền gửi KH; nợ xấu = nợ nhóm 3-5 / dư nợ cho vay KH đã phân loại; "
                     "bao phủ nợ xấu = dự phòng rủi ro cho vay KH / nợ nhóm 3-5. Số nhóm nợ và tiền gửi không kỳ hạn lấy từ "
                     "thuyết minh BCTC qua Vietcap IQ; ngân hàng nào nguồn chưa có thuyết minh thì để trống.</p>")
        crows = []
        cap = {t: v.get("market_cap") or 0 for t, v in rat.items()}
        for t, (a, v) in sorted(latest.items(), key=lambda kv: -cap.get(kv[0], 0)):
            if t in bank_set or v.get("revenue_yoy") is None and v.get("roe") is None:
                continue
            crows.append([t, a[:7], G(v.get("revenue_yoy")), G(v.get("net_income_yoy")), P(v.get("gross_margin")),
                          P(v.get("roe")), num(v.get("de"), 2), num((v.get("net_debt") or 0) / 1e9, 0) if v.get("net_debt") is not None else "–",
                          num((v.get("fcf") or 0) / 1e9, 0) if v.get("fcf") is not None else "–",
                          num(v.get("ev_ebitda"), 1)])
        if crows:
            S.append("<h3>Doanh nghiệp vốn hoá lớn: chỉ số tự tính từ BCTC quý gần nhất</h3>")
            S.append(table(["Mã", "Kỳ", "Doanh thu quý YoY", "LNST quý YoY", "Biên gộp TTM", "ROE", "Vay/VCSH",
                            "Nợ vay ròng (tỷ)", "FCF TTM (tỷ)", "EV/EBITDA"], crows[:30], num_cols=tuple(range(2, 10))))
            S.append("<p class='muted'>Nợ vay ròng = vay ngắn và dài hạn trừ tiền và đầu tư tài chính ngắn hạn. "
                     "FCF = lưu chuyển tiền từ kinh doanh trừ mua sắm TSCĐ, 4 quý. Công ty chứng khoán và bảo hiểm dùng mẫu BCTC khác, chưa chuẩn hoá.</p>")
    else:
        S.append("<p class='muted'>Chưa nạp BCTC chi tiết, nên NIM, CIR, ROE tự tính chưa có. "
                 "Công thức đã có sẵn trong flow/src_fin.py.</p>")
        notes.append("BCTC chi tiết chưa có.")

    # ===== Phụ lục =====
    runs = q(con, "SELECT job, status, rows, message, finished_at FROM etl_run WHERE run_id=(SELECT run_id FROM etl_run ORDER BY finished_at DESC LIMIT 1)")
    cover = q(con, "SELECT 'fact_price_daily' t, COUNT(*) n, MIN(trade_date) a, MAX(trade_date) b FROM fact_price_daily UNION ALL "
                   "SELECT 'fact_index_daily', COUNT(*), MIN(trade_date), MAX(trade_date) FROM fact_index_daily UNION ALL "
                   "SELECT 'fact_foreign_daily', COUNT(*), MIN(trade_date), MAX(trade_date) FROM fact_foreign_daily UNION ALL "
                   "SELECT 'fact_macro_obs', COUNT(*), MIN(period_date), MAX(period_date) FROM fact_macro_obs UNION ALL "
                   "SELECT 'fact_fin_ratio', COUNT(*), MIN(as_of), MAX(as_of) FROM fact_fin_ratio")
    S.append("<h2>Phụ lục: độ phủ dữ liệu</h2>")
    S.append(table(["Bảng", "Số dòng", "Từ", "Đến"], [[c["t"], num(c["n"], 0), c["a"] or "–", c["b"] or "–"] for c in cover], (1,)))
    if runs:
        S.append(table(["Bước", "Trạng thái", "Số dòng", "Ghi chú"],
                       [[r["job"], (r["status"], "up" if r["status"] == "ok" else "dn"), num(r["rows"], 0), r["message"] or ""] for r in runs], (2,)))
    return D, "\n".join(S), notes


CSS = """
:root{--fg:#1d1d1f;--mut:#6e6e73;--bd:#e3e3e8;--up:#0a8f3c;--dn:#d1242f;--ln:#2459c9;--bar:#9db4e8;--bg:#fff}
@media (prefers-color-scheme:dark){:root{--fg:#ececf1;--mut:#a0a0a8;--bd:#33333a;--up:#3fcf72;--dn:#ff6b6b;--ln:#7da2ff;--bar:#3d5390;--bg:#16161a}}
body{font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);max-width:1100px;margin:0 auto;padding:24px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:20px;margin:32px 0 8px;border-bottom:1px solid var(--bd);padding-bottom:4px}h3{font-size:16px;margin:18px 0 6px}
.muted{color:var(--mut);font-size:13px}.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:5px 8px;border-bottom:1px solid var(--bd);text-align:left;white-space:nowrap}th{font-weight:600;color:var(--mut)}
.n{text-align:right;font-variant-numeric:tabular-nums}.up{color:var(--up)}.dn{color:var(--dn)}
.chart{width:100%;height:auto;margin:8px 0}.ln{fill:none;stroke:var(--ln);stroke-width:2}.bar{fill:var(--bar)}.bar.neg{fill:var(--dn);opacity:.6}
.ax,.lg{font-size:11px;fill:var(--mut)}.zero{stroke:var(--bd)}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media (max-width:800px){.two{grid-template-columns:1fr}}.note{background:color-mix(in srgb,var(--ln) 8%,transparent);padding:10px 14px;border-radius:8px;font-size:13.5px}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "report"))
    ap.add_argument("--banner", default="", help="dòng ghi chú đặt đầu report")
    a = ap.parse_args()
    con = db.connect(a.db)
    D, body, notes = build(con)
    banner = f"<p class='note'>{E(a.banner)}</p>" if a.banner else ""
    doc = (f"<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>Report chứng khoán {vdate(D)}</title><style>{CSS}</style></head><body>"
           f"<h1>Report thị trường chứng khoán Việt Nam</h1><p class='muted'>Dữ liệu đến phiên {vdate(D)} · tạo lúc "
           f"{dt.datetime.now().strftime('%H:%M %d/%m/%Y')} · nguồn: VNDirect finfo, FRED, currency-api, số vĩ mô VN nhập tay</p>"
           f"{banner}{body}<p class='muted'>Số liệu tham khảo, chưa qua kiểm duyệt.</p></body></html>")
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"report-{D}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    print(path)


if __name__ == "__main__":
    main()
