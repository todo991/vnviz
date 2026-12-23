#!/usr/bin/env python3
"""Thu thập phần "doanh nghiệp và thị trường" cho VNViz, chạy sau fetch.py:
  data/fin/<A-Z>.json    báo cáo tài chính quý và năm (tỷ đồng)
  data/info/<A-Z>.json   hồ sơ, khuyến nghị, cổ tức, tự doanh, P/E và P/B theo tháng, cổ đông
  data/tin/<A-Z>.json    tin và công bố thông tin theo mã
  data/news.json         tin mới của toàn thị trường
  data/insider.json      giao dịch nội bộ và cổ đông lớn
  data/flow.json         chỉ số (OHLC), độ rộng, khối ngoại, tự doanh theo phiên
  data/macro.json        hàng hoá và tỷ giá
và thêm các chỉ số suy ra (tăng trưởng, D/E, F-score, giá mục tiêu…) vào data/market.json.

Mỗi phần tự lưu bản tốt gần nhất ở data/raw/more/; nguồn lỗi thì dùng lại bản đó, không làm hỏng lần chạy.
Chạy:  python3 fetch_more.py            (tất cả)
       python3 fetch_more.py fin news   (chỉ vài phần, để thử)
"""
import calendar, datetime as dt, glob, gzip, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

import fund
from fetch import get

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT, KEEP = os.path.join(ROOT, "data"), os.path.join(ROOT, "data", "raw", "more")
TZ = dt.timezone(dt.timedelta(hours=7))


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def by_letter(folder, data):
    files = {}
    for c, v in data.items():
        files.setdefault(c[0], {})[c] = v
    for k, v in files.items():
        dump(os.path.join(OUT, folder, f"{k}.json"), v)


def pages(path, q, fields=None, size=50000, sort=None):
    p = {"q": q, "size": size, "page": 1}
    if fields:
        p["fields"] = fields
    if sort:
        p["sort"] = sort
    d = get(path, p)
    rows = d["data"]
    for i in range(2, (d.get("totalPages") or 1) + 1):
        rows += get(path, {**p, "page": i})["data"]
    return rows


def section(name, fn):
    """Chạy một phần; lỗi thì lấy bản lưu gần nhất. Trả về dữ liệu hoặc None."""
    keep = os.path.join(KEEP, f"{name}.json.gz")
    t = time.time()
    try:
        data = fn()
        if not data:
            raise ValueError("không có dữ liệu")
        os.makedirs(KEEP, exist_ok=True)
        with gzip.open(keep, "wt", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        print(f"  {name}: xong ({time.time() - t:.0f}s, {len(data)} mục)", flush=True)
        return data
    except Exception as e:  # noqa: BLE001
        print(f"  {name}: LỖI {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        if os.environ.get("VNVIZ_DEBUG"):
            traceback.print_exc()
        if os.path.exists(keep):
            with gzip.open(keep, "rt", encoding="utf-8") as f:
                print(f"  {name}: dùng bản lưu lần trước", file=sys.stderr)
                return json.load(f)
        return None


# ---------- từng phần ----------
def quarter_ends(n):
    y, m = dt.date.today().year, (dt.date.today().month - 1) // 3 * 3
    out = []
    while len(out) < n:
        if m == 0:
            y, m = y - 1, 12
        out.append(f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}")
        m -= 3
    return out


def get_fin():
    codes = ",".join(map(str, fund.ITEM_CODES))
    jobs = [("QUARTER", f"fiscalDate:{d}") for d in quarter_ends(14)]
    y = dt.date.today().year
    jobs += [("ANNUAL", f"fiscalDate:gte:{a}-01-01~fiscalDate:lte:{a}-12-31") for a in range(y - 11, y + 1)]
    F = "code,itemCode,modelType,reportType,numericValue,fiscalDate"
    rows = []
    with ThreadPoolExecutor(4) as ex:
        for part in ex.map(lambda j: pages("financial_statements", f"reportType:{j[0]}~{j[1]}~itemCode:{codes}", F), jobs):
            rows += part
    print(f"    {len(rows):,} dòng báo cáo")
    return fund.build_fin(rows)


def get_profiles():
    rows = pages("company_profiles", "floor:HOSE,HNX,UPCOM", size=2000)
    out = {}
    for r in rows:
        w = (r.get("website") or "").strip()
        out[r["code"]] = {k: v for k, v in {
            "s": " ".join((r.get("vnSummary") or "").split()), "w": w if w.startswith(("http://", "https://")) else ("https://" + w if "." in w else ""),
            "fd": r.get("foundDate"), "em": int(r["employees"]) if r.get("employees") else None,
            "ad": (r.get("vnAddress") or "").strip(), "ph": (r.get("phone") or "").strip(), "en": (r.get("enName") or "").strip()}.items() if v}
    return out


def get_recs():
    since = dt.date.today() - dt.timedelta(days=540)   # trong phạm vi lịch sử giá, để quy đổi được theo chia tách
    out = {}
    for r in pages("recommendations", f"reportDate:gte:{since}", size=10000):
        out.setdefault(r["code"], []).append({k: r.get(k) for k in ("firm", "type", "reportDate", "targetPrice", "reportPrice")})
    return out


def get_divs():
    rows = pages("events", "type:DIVIDEND,STOCKDIV,KINDDIV,ISSUE~locale:VN~effectiveDate:gte:2010-01-01", size=10000)
    out = {}
    for r in rows:
        if not r.get("effectiveDate"):
            continue
        v = r.get("dividend") if r["type"] == "DIVIDEND" else r.get("ratio")
        out.setdefault(r["code"], {})[(r["effectiveDate"], r["type"], v)] = {
            "d": r["effectiveDate"], "type": r["type"], "v": v, "n": " ".join((r.get("note") or "").split())[:140]}
    return {c: sorted(v.values(), key=lambda e: e["d"], reverse=True)[:40] for c, v in out.items()}


def get_prop():
    since = dt.date.today() - dt.timedelta(days=190)
    out = {}
    for r in pages("proprietary_trading", f"type:STOCK~date:gte:{since}", "code,date,netVal,buyingVal,sellingVal"):
        out.setdefault(r["code"], []).append([r["date"], int(r.get("netVal") or 0), int(r.get("buyingVal") or 0), int(r.get("sellingVal") or 0)])
    for v in out.values():
        v.sort()
    return out


def get_index():
    codes = "VNINDEX,VN30,HNX,HNX30,UPCOM"
    rows = pages("vnmarket_prices", f"code:{codes}", "code,date,open,high,low,close,accumulatedVol,nmValue,ptValue,advances,declines,noChange,ceilingStocks,floorStocks", size=20000)
    fr = {(r["code"], r["tradingDate"]): r.get("netVal") or 0 for r in pages("foreigns", f"code:{codes}", "code,tradingDate,netVal", size=20000)}
    idx, br, val = {}, {}, []
    for r in sorted(rows, key=lambda r: r["date"]):
        c = r["code"]
        if not r.get("close") or not r.get("accumulatedVol"):
            continue
        cl = r["close"]
        o, h, l = r.get("open") or cl, max(r.get("high") or cl, cl), min(r.get("low") or cl, cl)
        idx.setdefault(c, []).append([r["date"], o, max(h, o), min(l, o), cl, int(r["accumulatedVol"]), int(fr.get((c, r["date"]), 0))])
        if c in ("VNINDEX", "HNX", "UPCOM"):
            br.setdefault(c, []).append([r["date"]] + [int(r.get(k) or 0) for k in ("advances", "declines", "noChange", "ceilingStocks", "floorStocks")])
        if c == "VNINDEX":
            val.append([r["date"], int(r.get("nmValue") or 0), int(r.get("ptValue") or 0)])
    # Nguồn chính chỉ có chỉ số từ 24/08/2017; phần trước đó lấy từ static/index_pre2017.json.
    with open(os.path.join(ROOT, "static", "index_pre2017.json"), encoding="utf-8") as f:
        for c, old in json.load(f).items():
            if idx.get(c):
                idx[c] = [r + [0] for r in old if r[0] < idx[c][0][0]] + idx[c]
    return {"idx": idx, "br": {c: v[-260:] for c, v in br.items()}, "val": val[-260:]}


def month_ends(index_dates):
    last = {}
    for d in index_dates:
        last[d[:7]] = d
    return [last[k] for k in sorted(last)]


def get_valuation(days):
    """P/E và P/B vào phiên cuối mỗi tháng (từ 2018) và phiên mới nhất; tháng đã qua thì lưu đệm."""
    folder = os.path.join(ROOT, "data", "raw", "ratio")
    os.makedirs(folder, exist_ok=True)
    days = [d for d in days if d >= "2018-01-01"]

    def job(d):
        path = os.path.join(folder, f"{d}.json.gz")
        if os.path.exists(path):
            with gzip.open(path, "rt") as f:
                return d, json.load(f)
        rows = pages("ratios", f"ratioCode:PRICE_TO_EARNINGS,PRICE_TO_BOOK~reportDate:{d}", "code,ratioCode,value", size=10000)
        v = {}
        for r in rows:
            v.setdefault(r["code"], [None, None])[r["ratioCode"] == "PRICE_TO_BOOK"] = round(r["value"], 2) if r.get("value") else None
        if v and d[:7] < days[-1][:7]:
            with gzip.open(path, "wt") as f:
                json.dump(v, f)
        return d, v
    out = {}
    with ThreadPoolExecutor(4) as ex:
        for d, v in ex.map(job, days):
            for c, x in v.items():
                if len(c) == 3:
                    out.setdefault(c, []).append([d, *x])
    return out


NEWS_FIELDS = "newsId,newsGroup,newsType,tagCodes,newsTitle,newsDate,newsTime,newsSource,newsUrl,locale"


def get_news():
    """Tin 12 tháng gần nhất đã lọc bớt tin kỹ thuật (ETF, chứng quyền, trái phiếu)."""
    today, rows = dt.date.today(), []
    spans = [(today - dt.timedelta(days=30 * (i + 1) - 1), today - dt.timedelta(days=30 * i)) for i in range(12)]
    with ThreadPoolExecutor(3) as ex:
        for part in ex.map(lambda s: pages("news", f"newsDate:gte:{s[0]}~newsDate:lte:{s[1]}~locale:VN", NEWS_FIELDS, size=10000), spans):
            rows += part
    out, seen = [], set()
    for r in rows:
        t, u = " ".join((r.get("newsTitle") or "").split()), (r.get("newsUrl") or "").strip()
        if not t or r["newsType"] in fund.NOISE or r["newsId"] in seen or not u.startswith("http"):
            continue
        seen.add(r["newsId"])
        codes = [c.strip() for c in (r.get("tagCodes") or "").split(",") if c.strip()]
        press = r["newsGroup"] not in ("disclosure", "rights_disclosure")
        if not press and not any(len(c) == 3 for c in codes):
            continue
        tm = (r.get("newsTime") or "")[:5]
        out.append({"d": r["newsDate"] + ("" if tm in ("", "00:00") else " " + tm), "k": fund.news_kind(r["newsGroup"], r["newsType"], t), "ty": r["newsType"],
                    "c": [c for c in codes if len(c) == 3], "t": t, "u": u, "s": r.get("newsSource") or ""})
    out.sort(key=lambda n: n["d"], reverse=True)
    return out


GOODS = [("GEN1ST_BRENT_OIL", "Dầu Brent", "USD/thùng"), ("GEN1ST_WTI_OIL", "Dầu WTI", "USD/thùng"), ("SPOT_GOLDS", "Vàng", "USD/oz"),
         ("SPOT_SILVERS", "Bạc", "USD/oz"), ("GEN1ST_N_GAS", "Khí tự nhiên", "USD/MMBtu"), ("SPOT_IRON_QINGDAO", "Quặng sắt 62%", "USD/tấn"),
         ("FW3M_COPPER", "Đồng", "USD/tấn"), ("FW3M_ALUMI", "Nhôm", "USD/tấn"), ("GEN1ST_RUB_SHAI", "Cao su Thượng Hải", ""), ("GEN1ST_COFF_C", "Cà phê Arabica", "USD/lb"),
         ("GEN1ST_SUGAR11", "Đường", "cent/lb"), ("GEN1ST_SOY_MEAL", "Bột đậu nành", "USD/tấn ngắn")]
FX = [("USD_VND", "USD/VND"), ("EUR_VND", "EUR/VND"), ("JPY_VND", "JPY/VND"), ("CNY_VND", "CNY/VND")]


def get_macro():
    since, out = dt.date.today() - dt.timedelta(days=400), []
    for path, items in (("commodities", GOODS), ("currencies", [(c, n, "đồng") for c, n in FX])):
        rows = pages(path, f"code:{','.join(i[0] for i in items)}~tradingDate:gte:{since}~locale:VN", "code,tradingDate,closePrice", size=20000)
        by = {}
        for r in rows:
            if r.get("closePrice"):
                by.setdefault(r["code"], {})[r["tradingDate"]] = r["closePrice"]
        for code, name, unit in items:
            h = sorted(by.get(code, {}).items())
            if len(h) >= 2:
                out.append({"id": code, "n": name, "u": unit, "g": "fx" if path == "currencies" else "hh", "h": [[d, v] for d, v in h]})
    return out


# ---------- ghép vào trang ----------
def last_change(h, days):
    """% thay đổi so với giá gần nhất cách `days` ngày trở lên."""
    t = (dt.date.fromisoformat(h[-1][0]) - dt.timedelta(days=days)).isoformat()
    base = [v for d, v in h if d <= t]
    return round((h[-1][1] / base[-1] - 1) * 100, 2) if base and base[-1] else None


def main(only=None):
    want = lambda k: not only or k in only
    with open(os.path.join(OUT, "market.json"), encoding="utf-8") as f:
        market = json.load(f)
    stocks = {s["c"]: s for s in market["stocks"]}
    for s in stocks.values():
        fund.clean_ratios(s)
    as_of = market["asOf"]
    ago = lambda n: (dt.date.fromisoformat(as_of) - dt.timedelta(days=n)).isoformat()
    print(f"Dữ liệu doanh nghiệp, phiên {as_of}…")

    index = section("index", get_index) if want("index") else None
    fin = section("fin", get_fin) if want("fin") else None
    if fin:
        fin = {c: v for c, v in fin.items() if c in stocks}
        by_letter("fin", fin)
        for c, v in fin.items():
            stocks[c].update(fund.derive(v, stocks[c].get("mc")))

    if want("news"):
        news = section("news", get_news) or []
        per, ins, cut = {}, [], ago(120)
        for n in news:
            for c in n["c"]:
                if c in stocks and len(per.setdefault(c, [])) < 40:
                    per[c].append([n["d"], n["k"], fund.strip_code(n["t"], c), n["u"], n["s"]])
            if n["k"] == "nb" and n["d"] >= cut and n["c"] and n["c"][0] in stocks:
                c = n["c"][0]
                x = fund.insider(n["t"], c, n["ty"])
                # khối lượng 0 nghĩa là đăng ký rồi không giao dịch: vẫn giữ, đó là thông tin
                ins.append({"d": n["d"][:10], "c": c, "t": fund.strip_code(n["t"], c), "u": n["u"], **x})
        if news:
            by_letter("tin", per)
            dump(os.path.join(OUT, "insider.json"), ins)
            fresh = [n for n in news if n["d"] >= ago(14)]
            dump(os.path.join(OUT, "news.json"), [[n["d"], n["k"], n["c"], n["t"], n["u"], n["s"]] for n in fresh[:1200]])

    if want("info"):
        try:
            with open(os.path.join(OUT, "raw", "adjust.json")) as f:
                steps = json.load(f)
        except OSError:
            steps = {}
        prof, rec, divs, prop = (section(n, fn) or {} for n, fn in (("profiles", get_profiles), ("recs", get_recs), ("divs", get_divs), ("prop", get_prop)))
        dates = [r[0] for r in (index or {}).get("idx", {}).get("VNINDEX", []) if r[0] <= as_of]
        val = section("valuation", lambda: get_valuation(month_ends(dates))) or {} if dates else {}
        sessions = sorted({r[0] for v in prop.values() for r in v if r[0] <= as_of})
        holders = {}
        for p in glob.glob(os.path.join(OUT, "holders", "*.json")):
            with open(p, encoding="utf-8") as f:
                holders.update(json.load(f))
        info = {}
        for c, s in stocks.items():
            o = {"p": prof.get(c)}
            rs = fund.recs(rec.get(c, []), steps.get(c))
            if rs:
                o["r"] = rs[:20]
                s.update(fund.consensus(rs, s.get("p"), ago(365)))
            if divs.get(c):
                o["d"] = divs[c]
                s["dyr"] = fund.dividend_years(divs[c], as_of)
            tv = [r for r in prop.get(c, []) if r[0] <= as_of]
            if tv:
                o["t"] = tv[-120:]
                for k, n in (("t1", 1), ("t5", 5), ("t20", 20)):
                    days = set(sessions[-n:])
                    s[k] = sum(r[1] for r in tv if r[0] in days)
            v = val.get(c, [])
            if len(v) >= 6:
                o["v"] = v
                for k, i in (("pep", 1), ("pbp", 2)):
                    x = fund.percentile([r[i] for r in v[-61:] if r[i] and r[i] > 0], s.get("pe" if i == 1 else "pb"))
                    if x is not None and (s.get("pe" if i == 1 else "pb") or 0) > 0:
                        s[k] = x
            o["h"] = holders.get(c)
            o = {k: v for k, v in o.items() if v}
            if o:
                info[c] = o
        by_letter("info", info)
        if sessions:
            market["tdAsOf"] = sessions[-1]
        if index:
            tot = {}
            for v in prop.values():
                for r in v:
                    if r[0] <= as_of:
                        a = tot.setdefault(r[0], [0, 0, 0])
                        for i in range(3):
                            a[i] += r[i + 1]
            index["td"] = [[d, *tot[d]] for d in sorted(tot)]
    if index:
        for k in ("idx", "br"):
            index[k] = {c: [r for r in v if r[0] <= as_of] for c, v in index[k].items()}
        index["val"] = [r for r in index["val"] if r[0] <= as_of]
        dump(os.path.join(OUT, "flow.json"), index)

    if want("macro"):
        mac = section("macro", get_macro)
        if mac:
            dump(os.path.join(OUT, "macro.json"), mac)
            market["macro"] = [{"id": m["id"], "n": m["n"], "u": m["u"], "g": m["g"], "d": m["h"][-1][0], "v": m["h"][-1][1],
                                "p1": round((m["h"][-1][1] / m["h"][-2][1] - 1) * 100, 2), "pm": last_change(m["h"], 30), "py": last_change(m["h"], 365),
                                "h": [v for _, v in m["h"][-60:]]} for m in mac]
    dump(os.path.join(OUT, "market.json"), market)
    size = lambda d: sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs) / 1e6
    print("Xong: " + ", ".join(f"{d} {size(os.path.join(OUT, d)):.1f} MB" for d in ("fin", "info", "tin") if os.path.isdir(os.path.join(OUT, d))))


if __name__ == "__main__":
    main(set(sys.argv[1:]))
