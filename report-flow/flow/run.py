#!/usr/bin/env python3
"""Chạy luồng thu thập: python3 flow/run.py [all|market|macro|fin] [--days 60] [--db data/market.db]

Mỗi bước chạy độc lập: nguồn nào lỗi thì ghi vào etl_run và đi tiếp, không làm hỏng cả lượt.
"""
import argparse
import csv
import datetime as dt
import os
import sys
import traceback
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import db  # noqa: E402
import fin_map  # noqa: E402
import src_fin  # noqa: E402
import src_bank_notes  # noqa: E402
import src_macro  # noqa: E402
import src_vnd_fin  # noqa: E402
import src_vn_macro  # noqa: E402
import src_us_macro  # noqa: E402
import src_vndirect as vnd  # noqa: E402


def step(con, run_id, job, fn):
    started = db.now()
    try:
        n = fn()
        db.log_run(con, run_id, job, started, n, "ok")
        print(f"[ok]   {job}: {n:,} dòng", flush=True)
        return n
    except Exception as e:  # noqa: BLE001
        db.log_run(con, run_id, job, started, 0, "error", f"{type(e).__name__}: {e}")
        print(f"[lỗi] {job}: {e}", flush=True)
        traceback.print_exc(limit=2)
        return 0


def run_market(con, run_id, days, out_dir=None):
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    S = vnd.SOURCE
    step(con, run_id, "A.securities", lambda: db.upsert(con, "dim_security", vnd.securities(), S))

    def chunks():  # tải theo tháng để mỗi truy vấn gọn
        a = start
        while a <= end:
            b = min(end, (a.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1))
            yield a, b
            a = b + dt.timedelta(days=1)

    step(con, run_id, "A.prices", lambda: sum(db.upsert(con, "fact_price_daily", vnd.prices(a, b), S) for a, b in chunks()))
    step(con, run_id, "A.indices", lambda: db.upsert(con, "fact_index_daily", vnd.indices(start), S))
    step(con, run_id, "B.foreign", lambda: sum(db.upsert(con, "fact_foreign_daily", vnd.foreign(a, b), S) for a, b in chunks()))
    step(con, run_id, "B.prop", lambda: sum(db.upsert(con, "fact_prop_daily", vnd.proprietary(a, b), S) for a, b in chunks()))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        step(con, run_id, "B.prop_probe", lambda: vnd.probe_prop(os.path.join(out_dir, "prop_probe.txt")))


def run_ratios_latest(con, run_id):
    codes = [r[0] for r in con.execute("SELECT ticker FROM dim_security WHERE listed=1 ORDER BY ticker")]
    if codes:
        step(con, run_id, "D.ratios_latest", lambda: db.upsert(con, "fact_fin_ratio", vnd.ratios_latest(codes), vnd.SOURCE))


def run_fin(con, run_id):
    raw = [dict(r) for r in con.execute("SELECT * FROM fact_fin_raw WHERE source=?", (src_vnd_fin.SOURCE,))]
    if raw:
        shares = {r[0]: r[1] for r in con.execute(
            "SELECT ticker, value FROM fact_fin_ratio WHERE ratio='shares_out' AND method='source'")}
        step(con, run_id, "D.fin_items_vndirect",
             lambda: db.upsert(con, "fact_fin_item", fin_map.standardize(raw, shares), src_vnd_fin.SOURCE))
    items = src_fin.load_csv()
    if items:
        step(con, run_id, "D.fin_items_manual", lambda: db.upsert(con, "fact_fin_item", items))
    all_items = [dict(r) for r in con.execute("SELECT * FROM fact_fin_item")]
    if all_items:
        banks = {r[0] for r in con.execute("SELECT ticker FROM dim_security WHERE is_bank=1")}
        last = {r[0]: r[1] * 1000 for r in con.execute(
            "SELECT ticker, close FROM fact_price_daily p WHERE trade_date=(SELECT MAX(trade_date) FROM fact_price_daily)")}
        step(con, run_id, "D.ratios_computed",
             lambda: db.upsert(con, "fact_fin_ratio", src_fin.ratios_from_items(all_items, last, banks), "computed"))


def fin_universe(con, n_top):
    banks = [r[0] for r in con.execute("SELECT ticker FROM dim_security WHERE is_bank=1 ORDER BY ticker")]
    top = [r[0] for r in con.execute(
        "SELECT ticker FROM fact_fin_ratio WHERE ratio='market_cap' AND value IS NOT NULL "
        "GROUP BY ticker ORDER BY MAX(value) DESC LIMIT ?", (n_top,))]
    return list(dict.fromkeys(banks + top))


def write_catalog(con, out_dir):
    cat = con.execute(
        "SELECT source, statement, item_key, item_name, MIN(level), COUNT(DISTINCT ticker), MAX(period) "
        "FROM fact_fin_raw GROUP BY source, statement, item_key ORDER BY source, statement, MIN(rowid)").fetchall()
    with open(os.path.join(out_dir, "fin_items_catalog.txt"), "w", encoding="utf-8") as f:
        f.write("source\tstatement\titem_key\titem_name\tlevel\tso_ma\tky_moi_nhat\n")
        for r in cat:
            f.write("\t".join("" if x is None else str(x) for x in r) + "\n")
        f.write("\nSố dòng theo mã và báo cáo:\n")
        for r in con.execute("SELECT ticker, statement, COUNT(*), MIN(period), MAX(period) FROM fact_fin_raw "
                             "GROUP BY ticker, statement ORDER BY ticker, statement"):
            f.write("\t".join(str(x) for x in r) + "\n")


def run_vnd_fin(con, run_id, out_dir, n_top):
    os.makedirs(out_dir, exist_ok=True)
    step(con, run_id, "D.vnd_fin_probe", lambda: src_vnd_fin.probe(os.path.join(out_dir, "vnd_fin_probe.txt")))
    syms = fin_universe(con, n_top)
    step(con, run_id, f"D.vnd_fin_raw({len(syms)} mã)",
         lambda: db.upsert(con, "fact_fin_raw", src_vnd_fin.load(syms), src_vnd_fin.SOURCE))
    write_catalog(con, out_dir)


def run_vnstock(con, run_id, out_dir, n_top):
    """BCTC theo quý từ vnstock 6: cần khoá FHSC_API_KEY (tài khoản chứng khoán Finhay). Không có khoá thì bỏ qua."""
    if not os.environ.get("FHSC_API_KEY"):
        print("[bỏ qua] D.vnstock: chưa có FHSC_API_KEY")
        return
    try:
        import src_vnstock as vs
        ver = vs.version()
    except Exception as e:  # noqa: BLE001
        print(f"[bỏ qua] D.vnstock: chưa cài vnstock ({e})")
        return
    print(f"vnstock {ver}")
    os.makedirs(out_dir, exist_ok=True)
    step(con, run_id, "D.vnstock_probe", lambda: vs.probe(["VCB", "FPT"], os.path.join(out_dir, "vnstock_probe.txt")))
    syms = fin_universe(con, n_top)
    step(con, run_id, f"D.vnstock_raw({len(syms)} mã)",
         lambda: db.upsert(con, "fact_fin_raw", vs.fetch(syms), f"vnstock {ver}"))
    write_catalog(con, out_dir)


def run_bank_notes(con, run_id, out_dir):
    """CASA và nợ theo nhóm từ thuyết minh BCTC ngân hàng (Vietcap IQ)."""
    os.makedirs(out_dir, exist_ok=True)
    step(con, run_id, "D.bank_notes_probe", lambda: src_bank_notes.probe(os.path.join(out_dir, "bank_notes_probe.txt")))
    banks = [r[0] for r in con.execute("SELECT ticker FROM dim_security WHERE is_bank=1 AND listed=1 ORDER BY ticker")]
    if not banks:
        return
    got = {}

    def fetch():
        raw, names = src_bank_notes.load(banks)
        got["raw"], got["codes"] = raw, src_bank_notes.pick_codes(names)
        print(f"  mã thuyết minh dùng: {got['codes']}")
        return db.upsert(con, "fact_fin_raw", raw, src_bank_notes.SOURCE)
    step(con, run_id, f"D.bank_notes_raw({len(banks)} mã)", fetch)
    if got.get("raw"):
        step(con, run_id, "D.bank_notes_items",
             lambda: db.upsert(con, "fact_fin_item", src_bank_notes.standardize(got["raw"], got["codes"]), src_bank_notes.SOURCE))


MACRO_CACHE_DAYS = 500


def load_macro_cache(con, path):
    """Nạp số tự động đã lưu ở lượt trước; số tải mới hôm nay có release_date mới hơn nên sẽ được ưu tiên."""
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as f:
        rows = [dict(r, value=float(r["value"]), source=(r.get("source") or "") + " (bản lưu)") for r in csv.DictReader(f)]
    known = {r[0] for r in con.execute("SELECT series_id FROM dim_macro_series")}
    return db.upsert(con, "fact_macro_obs", [r for r in rows if r["series_id"] in known])


def save_macro_cache(con, path):
    cutoff = (dt.date.today() - dt.timedelta(days=MACRO_CACHE_DAYS)).isoformat()
    rows = con.execute(
        "SELECT series_id, period_date, period_label, value, release_date, "
        "REPLACE(source, ' (bản lưu)', '') AS source FROM v_macro_latest "
        "WHERE (source IS NULL OR source NOT LIKE 'manual%') AND period_date >= ? ORDER BY series_id, period_date",
        (cutoff,)).fetchall()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["series_id", "period_date", "period_label", "value", "release_date", "source"])
        w.writerows([tuple(r) for r in rows])
    return len(rows)


def new_obs(con, rows):
    """Bỏ các số đã có (cùng chuỗi, kỳ, giá trị) để ngày công bố giữ là ngày thấy số sớm nhất.
    Nếu số đã có mang ngày muộn hơn ngày công bố thật vừa đọc được thì thay bằng ngày thật."""
    out = []
    for r in rows:
        key = (r["series_id"], r["period_date"])
        same = [x[0] for x in con.execute(
            "SELECT release_date FROM fact_macro_obs WHERE series_id=? AND period_date=? AND ABS(value-?)<1e-9",
            (*key, r["value"]))]
        if not same:
            out.append(r)
        elif min(same) > r["release_date"]:
            con.execute("DELETE FROM fact_macro_obs WHERE series_id=? AND period_date=? AND ABS(value-?)<1e-9",
                        (*key, r["value"]))
            out.append(r)
    con.commit()
    return out


def run_macro(con, run_id, days, out_dir):
    db.upsert(con, "dim_macro_series", src_macro.catalog())
    cache = os.path.join(out_dir, "macro_cache.csv")
    step(con, run_id, "C.cache_load", lambda: load_macro_cache(con, cache))
    start = (dt.date.today() - dt.timedelta(days=max(days, 400))).isoformat()
    us_log = []
    for job, fn in (("C.ust_treasury", src_us_macro.treasury), ("C.effr_nyfed", src_us_macro.nyfed)):
        step(con, run_id, job, lambda fn=fn, job=job: db.upsert(con, "fact_macro_obs", fn(start, us_log),
                                                    {"C.ust_treasury": "Bộ Tài chính Mỹ", "C.effr_nyfed": "Fed New York"}[job]))
    with open(os.path.join(out_dir, "us_macro_probe.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(us_log) + "\n")
    fred_down = 0
    for s in src_macro.catalog():
        if s["source"] == "FRED" and s["series_id"] not in src_us_macro.COVERED:
            if fred_down >= 2:   # FRED treo hai chuỗi liền thì bỏ các chuỗi còn lại, dùng số đã lưu
                db.log_run(con, run_id, f"C.fred.{s['source_code']}", db.now(), 0, "error",
                           "bỏ qua: FRED không trả lời, dùng số lượt trước")
                continue
            n = step(con, run_id, f"C.fred.{s['source_code']}",
                     lambda s=s: db.upsert(con, "fact_macro_obs",
                                           src_macro.fred(s["series_id"], s["source_code"], s["frequency"], start), "FRED"))
            fred_down = fred_down + 1 if n == 0 else 0
    step(con, run_id, "C.currency_api", lambda: db.upsert(con, "fact_macro_obs", src_macro.currency_api(10), "currency-api"))
    step(con, run_id, "C.vn_auto", lambda: db.upsert(
        con, "fact_macro_obs", new_obs(con, src_vn_macro.fetch(os.path.join(out_dir, "vn_macro_probe.txt")))))
    step(con, run_id, "C.vn_manual", lambda: db.upsert(con, "fact_macro_obs", src_macro.manual()))
    step(con, run_id, "C.cache_save", lambda: save_macro_cache(con, cache))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job", nargs="?", default="all", choices=["all", "market", "macro", "fin"])
    ap.add_argument("--days", type=int, default=60, help="số ngày lịch sử cho dữ liệu thị trường")
    ap.add_argument("--db", default=None)
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output"))
    ap.add_argument("--fin-top", type=int, default=40, help="số mã vốn hoá lớn nhất lấy BCTC, ngoài các ngân hàng")
    a = ap.parse_args()
    con = db.connect(a.db)
    run_id = dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    if a.job in ("all", "market"):
        run_market(con, run_id, a.days, a.out_dir)
    if a.job in ("all", "macro"):
        run_macro(con, run_id, a.days, a.out_dir)
    if a.job in ("all", "fin"):
        run_ratios_latest(con, run_id)
        run_vnd_fin(con, run_id, a.out_dir, a.fin_top)
        run_vnstock(con, run_id, a.out_dir, a.fin_top)
        run_bank_notes(con, run_id, a.out_dir)
        run_fin(con, run_id)
    bad = con.execute("SELECT COUNT(*) FROM etl_run WHERE run_id=? AND status='error'", (run_id,)).fetchone()[0]
    print(f"Xong lượt {run_id}. Số bước lỗi: {bad}")


if __name__ == "__main__":
    main()
