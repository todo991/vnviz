#!/usr/bin/env python3
"""Thu thập lịch sử dài nhất có thể từ API công khai VNDirect finfo:
  - giá ngày cổ phiếu (từ 01/2013), cả giá gốc và giá điều chỉnh; phần 2000-2012 nối từ static/pre2013.json
  - mua/bán của khối ngoại (từ 08/2018)
  - chỉ số VN-Index, VN30, HNX, HNX30, UPCoM (từ 2017)

Chạy:  python3 fetch_full.py
Lưu đệm từng tháng ở data/raw/ (chạy lại sẽ tiếp tục, chỉ tải lại tháng hiện tại).
Kết quả:
  data/full/<AB>.json      lịch sử theo cột cho website, gộp theo 2 ký tự đầu của mã
  export/*.csv.gz          toàn bộ dữ liệu dạng CSV, gồm cả mã đã huỷ niêm yết
"""
import base64, csv, datetime as dt, gzip, json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

import history
import signals

BASE = "https://api-finfo.vndirect.com.vn/v4"
ROOT = os.path.dirname(os.path.abspath(__file__))
RAW, FULL, EXPORT = (os.path.join(ROOT, p) for p in ("data/raw", "data/full", "export"))
PRICE_START, FOREIGN_START = dt.date(2013, 1, 1), dt.date(2018, 1, 1)
INDICES = ["VNINDEX", "VN30", "HNX", "HNX30", "UPCOM"]
PRICE_FIELDS = "code,floor,date,open,high,low,close,average,nmVolume,nmValue,ptVolume,ptValue,adOpen,adHigh,adLow,adClose,basicPrice,ceilingPrice,floorPrice"
FOREIGN_FIELDS = "code,floor,tradingDate,buyVol,sellVol,netVol,buyVal,sellVal,netVal,currentRoom,totalRoom"


def get(path, params, tries=5):
    url = f"{BASE}/{path}?" + urllib.parse.urlencode(params, safe=":~,")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "vnviz-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  thử lại {path} ({e})", file=sys.stderr)
            time.sleep(3 * (i + 1))


def get_all(path, q, fields, size=50000):
    """Lấy hết mọi trang của một truy vấn."""
    first = get(path, {"q": q, "size": size, "page": 1, "fields": fields})
    rows, pages = first["data"], first.get("totalPages", 1)
    for p in range(2, pages + 1):
        rows += get(path, {"q": q, "size": size, "page": p, "fields": fields})["data"]
    assert len(rows) == first.get("totalElements", len(rows)), (path, q, len(rows), first.get("totalElements"))
    return rows


def months(start):
    a, end, out = start, dt.date.today(), []
    while a <= end:
        b = min(end, (a.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1))
        out.append((a, b))
        a = b + dt.timedelta(days=1)
    return out


def cached_month(kind, m, fetcher):
    os.makedirs(os.path.join(RAW, kind), exist_ok=True)
    path = os.path.join(RAW, kind, f"{m[0]:%Y-%m}.json.gz")
    # Tải lại tháng hiện tại; đầu tháng tải lại cả tháng trước, phòng khi phiên cuối tháng chưa kịp lấy.
    current = m[1] >= dt.date.today() - dt.timedelta(days=10)
    if os.path.exists(path) and not current:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    rows = fetcher(m)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    return rows


def collect(kind, start, fetcher):
    ms, out, done = months(start), [], 0
    with ThreadPoolExecutor(4) as ex:
        for rows in ex.map(lambda m: cached_month(kind, m, fetcher), ms):
            out += rows
            done += 1
            if done % 12 == 0 or done == len(ms):
                print(f"  {kind}: {done}/{len(ms)} tháng, {len(out):,} dòng", flush=True)
    return out


def load_json(path, none):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return none


def refresh_adjusted(by, steps, today, fetch):
    """Mã có cổ tức/chia tách sau khi tháng cũ được lưu đệm sẽ có giá điều chỉnh cũ sai mức (biểu đồ gãy giả).
    Tải lại trọn lịch sử mã đó; nếu nguồn lỗi thì quy đổi bằng hệ số hiện hành. Trả về {mã: độ lệch}."""
    since = (today - dt.timedelta(days=380)).isoformat()
    folder, off, online = os.path.join(RAW, "rebased"), {}, True
    for code, rows in by.items():
        k = history.drift(rows, steps.get(code), since)
        if abs(k - 1) <= .005:
            # Tháng cũ đúng nhưng tháng hiện tại có thể đã bị nguồn trừ trước cổ tức của ngày mai.
            if history.uneven(rows, steps.get(code), since):
                history.rescale(rows, steps.get(code), since, 1.0)
            continue
        off[code] = round(k, 4)
        if online:
            try:
                fresh = fetch(code)
                os.makedirs(folder, exist_ok=True)
                with gzip.open(os.path.join(folder, f"{code}.json.gz"), "wt", encoding="utf-8") as f:
                    json.dump(fresh, f, ensure_ascii=False, separators=(",", ":"))
                apply_rebased(by, code, fresh)
                k = history.drift(by[code], steps.get(code), since)
            except Exception as e:  # noqa: BLE001
                online = False
                print(f"   không tải lại được {code} ({e}); quy đổi bằng hệ số", file=sys.stderr)
        if abs(k - 1) > .005 or history.uneven(by[code], steps.get(code), since):
            history.rescale(by[code], steps.get(code), since, k)
    return off


def apply_rebased(by, code, fresh):
    new = {r["date"]: r for r in fresh}
    for r in by.get(code, []):
        r.update({f: new[r["date"]][f] for f in history.AD if f in new.get(r["date"], {})})


def load_rebased(by):
    folder = os.path.join(RAW, "rebased")
    for f in os.listdir(folder) if os.path.isdir(folder) else []:
        with gzip.open(os.path.join(folder, f), "rt", encoding="utf-8") as fh:
            apply_rebased(by, f.split(".")[0], json.load(fh))


def load_old():
    """Lịch sử 2000-2012 (static/pre2013.json, tạo bằng make_pre2013.py): {mã: (ngày neo, các hàng)}."""
    o = load_json(os.path.join(ROOT, "static", "pre2013.json"), None)
    if not o:
        return {}
    return {c: (o["anchor"][c], history.decode(e)) for c, e in history.unpack(o["m"], base64.b64decode(o["b"])).items()}


def build_groups(by, listed, fnet, old):
    groups, spliced = {}, []
    for code, rows in by.items():
        if code not in listed:
            continue
        rows = [r for r in rows if r.get("adClose")]
        if not rows:
            continue
        early = history.splice(rows, old[code][1], old[code][0]) if code in old else []
        spliced += [[code] + r[:6] for r in early]
        hrows = history.merge(early, [[r["date"], r.get("adOpen") or r["adClose"], r.get("adHigh") or r["adClose"],
                                       r.get("adLow") or r["adClose"], r["adClose"], r.get("nmVolume") or 0,
                                       fnet.get((code, r["date"]), 0)] for r in rows])
        groups.setdefault(code[:2], {})[code] = history.encode(hrows)
    return groups, spliced


def write_groups(groups):
    """Mỗi file data/full/<2 ký tự đầu>.json chứa {MÃ: lịch sử theo cột} (ít file, tải nhỏ)."""
    os.makedirs(FULL, exist_ok=True)
    for f in os.listdir(FULL):
        if f.endswith(".json") and f != "_indices.json":
            os.remove(os.path.join(FULL, f))
    for k, g in groups.items():
        with open(os.path.join(FULL, f"{k}.json"), "w", encoding="utf-8") as f:
            json.dump(g, f, separators=(",", ":"))
    return sum(len(g) for g in groups.values())


def write_csv(name, header, rows):
    os.makedirs(EXPORT, exist_ok=True)
    path = os.path.join(EXPORT, name)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return path


def main():
    print("1/4 Giá ngày cổ phiếu từ 2013…")
    prices = collect("prices", PRICE_START, lambda m: get_all(
        "stock_prices", f"type:STOCK~date:gte:{m[0]}~date:lte:{m[1]}", PRICE_FIELDS))
    print("2/4 Khối ngoại…")
    foreign = collect("foreign", FOREIGN_START, lambda m: get_all(
        "foreigns", f"type:STOCK~tradingDate:gte:{m[0]}~tradingDate:lte:{m[1]}", FOREIGN_FIELDS))
    print("3/4 Chỉ số…")
    idx = get_all("vnmarket_prices", f"code:{','.join(INDICES)}", "code,floor,date,open,high,low,close,change,pctChange,accumulatedVol,accumulatedVal,advances,declines,noChange")
    # Trước giờ mở cửa nguồn đã có dòng của phiên hôm nay với khối lượng 0: bỏ, không ghi vào lịch sử.
    empty = signals.untraded_dates(prices)
    prices = [r for r in prices if r["date"] not in empty]
    foreign = [r for r in foreign if r["tradingDate"] not in empty]
    idx = [r for r in idx if r["date"] not in empty]
    if empty:
        print(f"   bỏ {len(empty)} phiên không có giao dịch: {', '.join(sorted(empty)[-5:])}")
    print("4/4 Ghi file…")
    listed = {r["code"] for r in get("stocks", {"q": "type:stock~floor:HOSE,HNX,UPCOM~status:listed", "size": 5000, "fields": "code"})["data"]}
    # Đợt chuyển HNX sang HOSE: nguồn có thể tạm bỏ mã khỏi danh sách niêm yết; giữ mã vừa giao dịch để không mất lịch sử.
    last = {}
    for r in prices:
        if r.get("date") and r["date"] > last.get(r["code"], ""):
            last[r["code"]] = r["date"]
    keep = signals.recently_traded_missing(listed, last, max(last.values(), default=None))
    if keep:
        print(f"   giữ lại {len(keep)} mã có giao dịch gần đây nhưng nguồn không xếp vào niêm yết")
        listed |= set(keep)

    fnet = {(r["code"], r["tradingDate"]): r.get("netVal") or 0 for r in foreign}
    by = {}
    for r in prices:
        by.setdefault(r["code"], []).append(r)
    for rows in by.values():
        rows.sort(key=lambda r: r["date"])
    load_rebased(by)
    steps = load_json(os.path.join(RAW, "adjust.json"), None)
    if steps is not None:
        off = refresh_adjusted({c: v for c, v in by.items() if c in listed}, steps, dt.date.today(),
                               lambda c: get_all("stock_prices", f"code:{c}~type:STOCK", "code,date," + ",".join(history.AD)))
        if off:
            print(f"   cập nhật giá điều chỉnh của {len(off)} mã có sự kiện mới: {', '.join(sorted(off)[:20])}")
    groups, early = build_groups(by, listed, fnet, load_old())
    n_full = write_groups(groups)

    ix = {}
    for r in sorted(idx, key=lambda r: r["date"]):
        ix.setdefault(r["code"], []).append([r["date"], r["close"]])
    with open(os.path.join(FULL, "_indices.json"), "w", encoding="utf-8") as f:
        json.dump(ix, f, separators=(",", ":"))

    prices.sort(key=lambda r: (r["code"], r["date"]))
    cols = PRICE_FIELDS.split(",")
    p1 = write_csv("vn_stock_prices_daily.csv.gz", cols + ["listed_now"],
                   ([r.get(k) for k in cols] + [int(r["code"] in listed)] for r in prices))
    p0 = write_csv("vn_stock_prices_2000_2012_adjusted.csv.gz", ["code", "date", "adOpen", "adHigh", "adLow", "adClose", "volume"], sorted(early))
    foreign.sort(key=lambda r: (r["code"], r["tradingDate"]))
    fcols = FOREIGN_FIELDS.split(",")
    p2 = write_csv("vn_foreign_trading_daily.csv.gz", fcols, ([r.get(k) for k in fcols] for r in foreign))
    idx.sort(key=lambda r: (r["code"], r["date"]))
    icols = ["code", "floor", "date", "open", "high", "low", "close", "change", "pctChange", "accumulatedVol", "accumulatedVal", "advances", "declines", "noChange"]
    p3 = write_csv("vn_indices_daily.csv.gz", icols, ([r.get(k) for k in icols] for r in idx))

    span = lambda rows, k: (min(r[k] for r in rows), max(r[k] for r in rows)) if rows else ("—", "—")
    summary = {
        "generated": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M"),
        "prices": {"rows": len(prices), "codes": len(by), "listed_codes_with_history": n_full, "from_to": span(prices, "date")},
        "prices_2000_2012": {"rows": len(early), "codes": len({r[0] for r in early}), "from_to": span([{"date": r[1]} for r in early], "date")},
        "foreign": {"rows": len(foreign), "codes": len({r["code"] for r in foreign}), "from_to": span(foreign, "tradingDate")},
        "indices": {c: span([r for r in idx if r["code"] == c], "date") for c in INDICES},
        "files": {os.path.basename(p): os.path.getsize(p) for p in (p0, p1, p2, p3)},
    }
    with open(os.path.join(EXPORT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
