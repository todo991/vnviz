#!/usr/bin/env python3
"""Kiểm tra nhanh chất lượng dữ liệu sau mỗi lượt chạy -> in ra (và ghi file nếu có --out)."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    con = db.connect(a.db)
    L = []
    p = lambda *x: L.append(" ".join(str(i) for i in x))  # noqa: E731
    q = lambda s, *x: con.execute(s, x).fetchall()  # noqa: E731
    D = q("SELECT MAX(trade_date) FROM fact_price_daily")[0][0]
    p("Phiên mới nhất (giá):", D)
    p("Số mã có giá phiên mới nhất:", q("SELECT COUNT(*) FROM fact_price_daily WHERE trade_date=?", D)[0][0])
    p("Số mã có khối ngoại phiên mới nhất:", q("SELECT COUNT(*) FROM fact_foreign_daily WHERE trade_date=?", D)[0][0])
    p("Mã thiếu ngành:", q("SELECT COUNT(*) FROM dim_security WHERE sector_l2 IS NULL")[0][0],
      "/", q("SELECT COUNT(*) FROM dim_security")[0][0])
    p("Số ngân hàng:", q("SELECT COUNT(*) FROM dim_security WHERE is_bank=1")[0][0],
      q("SELECT GROUP_CONCAT(ticker) FROM dim_security WHERE is_bank=1")[0][0])
    p("Ngành cấp 2:", "; ".join(r[0] or "?" for r in q("SELECT DISTINCT sector_l2 FROM dim_security ORDER BY 1")))
    p("\nDòng tiền thị trường 5 phiên gần nhất (tỷ đ): ngày | GT khớp | NN ròng | A/D | KL tăng/giảm")
    for r in q("SELECT trade_date, mkt_value/1e9, foreign_net/1e9, advances, declines, up_down_volume_ratio "
               "FROM v_flow_market_daily ORDER BY trade_date DESC LIMIT 5"):
        p(" ", r[0], f"{r[1]:,.0f}", f"{r[2]:,.0f}", f"{r[3]}/{r[4]}", f"{(r[5] or 0):.2f}")
    p("\nChỉ số VNINDEX 5 phiên: ngày | đóng cửa | GT (tỷ) | tăng/giảm")
    for r in q("SELECT trade_date, close, value/1e9, advances, declines FROM fact_index_daily WHERE index_code='VNINDEX' "
               "ORDER BY trade_date DESC LIMIT 5"):
        p(" ", r[0], r[1], f"{r[2]:,.0f}", f"{r[3]}/{r[4]}")
    p("\nChỉ số nguồn của VCB, FPT, HPG (kiểm đơn vị):")
    for r in q("SELECT ticker, ratio, value, as_of FROM fact_fin_ratio WHERE ticker IN ('VCB','FPT','HPG') AND method='source' "
               "ORDER BY ticker, ratio"):
        p(" ", r[0], r[1], r[2], r[3])
    p("\nBCTC chuẩn hoá: số mã, kỳ đầu, kỳ cuối:", *q("SELECT COUNT(DISTINCT ticker), MIN(period_end), MAX(period_end) FROM fact_fin_item")[0])
    p("Chỉ tiêu chuẩn VCB, TCB, FPT, HPG kỳ mới nhất (tỷ đ):")
    for r in q("SELECT ticker, period_end, item, value/1e9 FROM fact_fin_item f WHERE ticker IN ('VCB','TCB','FPT','HPG') "
               "AND period_end=(SELECT MAX(period_end) FROM fact_fin_item WHERE ticker=f.ticker) ORDER BY ticker, item"):
        p(" ", r[0], r[1], r[2], f"{r[3]:,.1f}")
    p("Chỉ số tự tính, kỳ mới nhất:")
    for r in q("SELECT ticker, as_of, ratio, value FROM fact_fin_ratio f WHERE method='computed' AND ticker IN ('VCB','TCB','MBB','FPT','HPG') "
               "AND as_of=(SELECT MAX(as_of) FROM fact_fin_ratio WHERE ticker=f.ticker AND method='computed') ORDER BY ticker, ratio"):
        p(" ", r[0], r[1], r[2], round(r[3], 4))
    p("\nVĩ mô (bản mới nhất mỗi chuỗi): chuỗi | kỳ | giá trị | ngày công bố")
    for r in q("SELECT series_id, MAX(period_date), value, release_date FROM v_macro_latest GROUP BY series_id ORDER BY series_id"):
        p(" ", r[0], r[1], r[2], r[3])
    p("\nCác bước chạy:")
    for r in q("SELECT job, status, rows, message FROM etl_run ORDER BY finished_at DESC LIMIT 25"):
        p(" ", *r)
    txt = "\n".join(L)
    print(txt)
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(txt + "\n")


if __name__ == "__main__":
    main()
