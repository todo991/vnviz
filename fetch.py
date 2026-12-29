#!/usr/bin/env python3
"""Thu thập dữ liệu chứng khoán Việt Nam từ API công khai của VNDirect (finfo)
và xuất ra các file JSON tĩnh cho website VNViz.

Chạy:  python3 fetch.py            (mặc định 1 năm lịch sử)
       python3 fetch.py extras     (chỉ sự kiện quyền và cổ đông)
Kết quả: data/market.json  +  data/hist/<A-Z>.json
Chỉ dùng thư viện chuẩn của Python.
"""
import json, os, sys, time, math, datetime as dt, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import history as lib_history
import signals

BASE = "https://api-finfo.vndirect.com.vn/v4"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
INDICES = ["VNINDEX", "VN30", "HNX", "UPCOM"]
RATIOS = ["MARKETCAP", "PRICE_TO_EARNINGS", "PRICE_TO_BOOK", "PRICE_TO_SALES", "DIVIDEND_YIELD",
          "BETA", "ROAE_TR_AVG5Q", "ROAA_TR_AVG5Q", "EPS_TR", "BVPS_CR", "GROSS_MARGIN_TR",
          "OUTSTANDING_SHARES", "FREEFLOAT", "FOREIGN_OWNERSHIP"]
RKEY = {"MARKETCAP": "mc", "PRICE_TO_EARNINGS": "pe", "PRICE_TO_BOOK": "pb", "PRICE_TO_SALES": "ps",
        "DIVIDEND_YIELD": "dy", "BETA": "beta", "ROAE_TR_AVG5Q": "roe", "ROAA_TR_AVG5Q": "roa",
        "EPS_TR": "eps", "BVPS_CR": "bvps", "GROSS_MARGIN_TR": "gm", "OUTSTANDING_SHARES": "sh",
        "FREEFLOAT": "ff", "FOREIGN_OWNERSHIP": "fo"}


def get(path, params, tries=4, wait=2):
    url = f"{BASE}/{path}?" + urllib.parse.urlencode(params, safe=":~,")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "vnviz-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  thử lại ({e})", file=sys.stderr)
            time.sleep(wait * (i + 1))


def r2(x, n=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, n)


def stocks_and_sectors():
    d = get("stocks", {"q": "type:stock~floor:HOSE,HNX,UPCOM~status:listed", "size": 5000,
                       "fields": "code,floor,shortName,companyName,indexCode,listedDate"})["data"]
    sec = {}
    sectors = []
    for lvl, key in ((2, "sec"), (3, "ind")):
        for row in get("industry_classification", {"q": f"industryLevel:{lvl}", "size": 500})["data"]:
            if lvl == 2:
                sectors.append({"id": row["industryCode"], "n": row["vietnameseName"].strip(),
                                "en": row["englishName"].strip()})
            for c in (row.get("codeList") or "").split(","):
                sec.setdefault(c.strip(), {})[key] = row["vietnameseName"].strip()
    return d, sec, sectors


# Bản market.json đã xuất bản lần trước, dùng lại chỉ số cơ bản khi API chỉ số bị lỗi.
PREV_MARKET = os.environ.get("VNVIZ_PREV_MARKET", "https://todo991.github.io/vnviz/data/market.json")


def previous_ratios():
    """Chỉ số cơ bản của lần cập nhật trước, đã quy về đơn vị gốc của API."""
    try:
        req = urllib.request.Request(PREV_MARKET, headers={"User-Agent": "vnviz-fetch/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            stocks = json.load(r).get("stocks", [])
    except Exception as e:  # noqa: BLE001
        print(f"  không lấy được chỉ số lần trước ({e})", file=sys.stderr)
        return {}
    out = {}
    for s in stocks:
        rt = {k: s[k] for k in RKEY.values() if s.get(k) is not None}
        # main() đổi vốn hoá sang tỷ đồng và các tỷ lệ sang %, nên đổi ngược lại ở đây
        if "mc" in rt:
            rt["mc"] = rt["mc"] * 1e9
        for k in ("dy", "roe", "roa", "gm", "ff", "fo"):
            if k in rt:
                rt[k] = rt[k] / 100
        if rt:
            out[s["c"]] = rt
    return out


def ratios(codes):
    out = {}
    down = []  # API đã lỗi hẳn một lần thì không gọi tiếp, để lần chạy không kéo dài
    def job(batch):
        if down:
            return None
        try:
            return get("ratios/latest", {"order": "reportDate", "filter": "ratioCode:" + ",".join(RATIOS),
                                         "where": "code:" + ",".join(batch), "size": 5000},
                       tries=5, wait=10)["data"]
        except Exception as e:  # noqa: BLE001
            down.append(e)
            print(f"  API chỉ số lỗi, bỏ qua phần còn lại ({e})", file=sys.stderr)
            return None
    batches = [codes[i:i + 30] for i in range(0, len(codes), 30)]
    missing = []
    with ThreadPoolExecutor(4) as ex:
        for batch, rows in zip(batches, ex.map(job, batches)):
            if rows is None:
                missing += batch
                continue
            for r in rows:
                out.setdefault(r["code"], {})[RKEY[r["ratioCode"]]] = r["value"]
    if missing:
        prev = previous_ratios()
        got = [c for c in missing if c in prev]
        for c in got:
            out[c] = prev[c]
        print(f"  dùng chỉ số lần trước cho {len(got)}/{len(missing)} mã", file=sys.stderr)
    return out


def keep_recent(lst, hist, as_of):
    """Thêm lại mã vừa giao dịch mà danh sách niêm yết của nguồn tạm thiếu (đợt chuyển HNX sang HOSE)."""
    miss = signals.recently_traded_missing([s["code"] for s in lst], {c: v[-1]["date"] for c, v in hist.items() if v}, as_of)
    if not miss:
        return lst
    extra = []
    try:
        for i in range(0, len(miss), 60):
            extra += get("stocks", {"q": "code:" + ",".join(miss[i:i + 60]), "size": 100,
                                    "fields": "code,floor,shortName,companyName"})["data"]
    except Exception as e:  # noqa: BLE001
        print(f"   không lấy được thông tin {len(miss)} mã thiếu ({e})", file=sys.stderr)
    found = {s["code"] for s in extra}
    extra += [{"code": c, "floor": None, "shortName": "", "companyName": ""} for c in miss if c not in found]
    print(f"   giữ lại {len(miss)} mã có giao dịch gần đây nhưng nguồn không xếp vào niêm yết: {', '.join(miss[:20])}")
    return lst + extra


def month_ranges(days):
    end = dt.date.today()
    a = end - dt.timedelta(days=days)
    months = []
    while a <= end:
        b = min(end, (a.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1))
        months.append((a, b))
        a = b + dt.timedelta(days=1)
    return months


def foreign_history(days):
    def job(m):
        return get("foreigns", {"q": f"tradingDate:gte:{m[0]}~tradingDate:lte:{m[1]}~type:STOCK", "size": 100000,
                                "fields": "code,tradingDate,netVal,buyVal,sellVal,currentRoom,totalRoom"})["data"]
    by = {}
    with ThreadPoolExecutor(4) as ex:
        for part in ex.map(job, month_ranges(days)):
            for r in part:
                by.setdefault(r["code"], []).append(r)
    return by


def history(days):
    months = month_ranges(days)
    def job(m):
        return get("stock_prices", {"q": f"date:gte:{m[0]}~date:lte:{m[1]}~type:STOCK", "size": 100000,
                                    "fields": "code,date,adOpen,adHigh,adLow,adClose,nmVolume,basicPrice,"
                                              "ceilingPrice,floorPrice,close,change,pctChange,nmValue,open,high,low"})["data"]
    rows = []
    with ThreadPoolExecutor(4) as ex:
        for i, part in enumerate(ex.map(job, months)):
            rows += part
            print(f"  lịch sử: tháng {i + 1}/{len(months)} ({len(part)} dòng)")
    empty = signals.untraded_dates(rows)
    if empty:
        print(f"   bỏ phiên chưa có giao dịch: {', '.join(sorted(empty))}")
    by = {}
    for r in rows:
        if r["date"] not in empty:
            by.setdefault(r["code"], []).append(r)
    for v in by.values():
        v.sort(key=lambda r: r["date"])
        lib_history.to_last_close(v)
    return by


def adjust_steps(hist):
    """{mã: [[ngày cuối của đoạn, giá gốc/giá điều chỉnh], …]}: để quy giá mục tiêu cũ về giá điều chỉnh."""
    out = {}
    for c, rows in hist.items():
        seg = []
        for r in rows:
            if not r.get("close") or not r.get("adClose"):
                continue
            f = r["close"] / r["adClose"]
            if seg and abs(seg[-1][1] / f - 1) < .004:
                seg[-1][0] = r["date"]
            else:
                seg.append([r["date"], round(f, 4)])
        if len(seg) > 1:
            out[c] = seg
    return out


def index_history(days):
    start = dt.date.today() - dt.timedelta(days=days)
    rows = get("vnmarket_prices", {"q": f"code:{','.join(INDICES)}~date:gte:{start}", "sort": "date",
                                   "size": 10000})["data"]
    empty = signals.untraded_dates(rows, vol="accumulatedVol")
    out = {}
    for r in sorted(rows, key=lambda r: r["date"]):
        # Chỉ số không có phiên (khối lượng 0) trong ngày các chỉ số khác vẫn giao dịch: bỏ, để thẻ chỉ số
        # biết số đã cũ. VNDirect trả HNX, HNX30 phẳng với khối lượng 0 từ 24/12/2026 (cổ phiếu chuyển sang HOSE).
        if r["date"] not in empty and r.get("accumulatedVol") != 0:
            out.setdefault(r["code"], []).append(r)
    return out


def sma(xs, n):
    return sum(xs[-n:]) / n if len(xs) >= n else None


def rsi(xs, n=14):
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


def perf(cl, dates, back_days=None, since=None):
    if not cl:
        return None
    last = dates[-1]
    target = since or (dt.date.fromisoformat(last) - dt.timedelta(days=back_days)).isoformat()
    base = None
    for d, c in zip(dates, cl):
        if d <= target:
            base = c
        else:
            break
    if base is None:
        if since:  # cổ phiếu niêm yết sau mốc: lấy phiên đầu tiên
            base = cl[0]
        else:
            return None
    return (cl[-1] / base - 1) * 100 if base else None


def technicals(h):
    cl = [r["adClose"] for r in h if r.get("adClose")]
    dates = [r["date"] for r in h if r.get("adClose")]
    vol = [r.get("nmVolume") or 0 for r in h]
    if not cl:
        return {}
    p = cl[-1]
    hi = max(r["adHigh"] or r["adClose"] for r in h[-250:])
    lo = min(r["adLow"] or r["adClose"] for r in h[-250:])
    rets = [cl[i] / cl[i - 1] - 1 for i in range(max(1, len(cl) - 20), len(cl)) if cl[i - 1]]
    vola = (sum(x * x for x in rets) / len(rets)) ** 0.5 * 100 if rets else None
    av20 = sma(vol[:-1], 20) if len(vol) > 20 else None
    t = {"perfW": perf(cl, dates, 7), "perfM": perf(cl, dates, 30), "perfQ": perf(cl, dates, 91),
         "perfH": perf(cl, dates, 182), "perfY": perf(cl, dates, 365),
         "hi52": hi, "lo52": lo, "fromHi": (p / hi - 1) * 100 if hi else None,
         "fromLo": (p / lo - 1) * 100 if lo else None, "rsi": rsi(cl[-120:]), "vola": vola,
         "avgVol": av20, "relVol": (vol[-1] / av20) if av20 else None}
    # YTD: so với phiên cuối của năm trước
    y0 = f"{dates[-1][:4]}-01-01"
    prev = [c for d, c in zip(dates, cl) if d < y0]
    t["perfYTD"] = (p / prev[-1] - 1) * 100 if prev else None
    for n in (20, 50, 200):
        s = sma(cl, n)
        t[f"sma{n}"] = (p / s - 1) * 100 if s else None
    return t


def fetch_events():
    a, b = dt.date.today() - dt.timedelta(days=14), dt.date.today() + dt.timedelta(days=90)
    rows = get("events", {"q": f"effectiveDate:gte:{a}~effectiveDate:lte:{b}~locale:VN", "size": 10000, "sort": "effectiveDate"})["data"]
    ev = [e for e in (signals.normalize_event(r) for r in rows) if e]
    ev.sort(key=lambda e: (e["d"], e["c"]))
    with open(os.path.join(OUT, "events.json"), "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, separators=(",", ":"))
    print(f"   {len(ev)} sự kiện")


def fetch_holders():
    codes = [r["code"] for r in get("stocks", {"q": "type:stock~floor:HOSE,HNX,UPCOM~status:listed", "size": 5000, "fields": "code"})["data"]]
    def job(batch):
        return get("shareholders", {"q": "code:" + ",".join(batch), "size": 20000})["data"]
    by = {}
    with ThreadPoolExecutor(4) as ex:
        for rows in ex.map(job, [codes[i:i + 60] for i in range(0, len(codes), 60)]):
            for r in rows:
                by.setdefault(r["code"], []).append(r)
    files = {}
    for c, rows in by.items():
        files.setdefault(c[0], {})[c] = signals.top_holders(rows)
    os.makedirs(os.path.join(OUT, "holders"), exist_ok=True)
    for k, v in files.items():
        with open(os.path.join(OUT, "holders", f"{k}.json"), "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    print(f"   cổ đông của {len(by)} mã")


def extras(events=True):
    if events:
        print("Sự kiện quyền…")
        fetch_events()
    print("Cổ đông lớn…")
    fetch_holders()


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 400
    os.makedirs(os.path.join(OUT, "hist"), exist_ok=True)
    print("1/4 Danh sách mã và ngành…")
    lst, secmap, sectors = stocks_and_sectors()
    codes = [s["code"] for s in lst]
    print(f"   {len(codes)} mã")
    print("2/4 Chỉ số cơ bản…")
    rat = ratios(codes)
    print("3/4 Lịch sử giá…")
    hist = history(days)
    ih = index_history(days)
    print("   khối ngoại…")
    fh = foreign_history(days)
    os.makedirs(os.path.join(OUT, "raw"), exist_ok=True)
    with open(os.path.join(OUT, "raw", "adjust.json"), "w", encoding="utf-8") as f:
        json.dump(adjust_steps(hist), f)
    print("4/4 Tính toán và ghi file…")
    as_of = max((v[-1]["date"] for v in hist.values() if v), default=None)
    lst = keep_recent(lst, hist, as_of)
    # khối ngoại cũng có sẵn dòng 0 của phiên chưa diễn ra
    fh = {c: [r for r in v if r["tradingDate"] <= as_of] for c, v in fh.items()}
    fh = {c: v for c, v in fh.items() if v}
    evs = {}
    try:
        fetch_events()
        with open(os.path.join(OUT, "events.json"), encoding="utf-8") as f:
            for e in json.load(f):
                evs.setdefault(e["c"], []).append(e)
    except Exception as e:  # noqa: BLE001
        print(f"   chưa có sự kiện quyền ({e}); vốn hoá của mã chia cổ phiếu hôm nay có thể lệch tới phiên sau", file=sys.stderr)
    stocks, hfiles = [], {}
    for s in lst:
        c = s["code"]
        h = hist.get(c, [])
        last = h[-1] if h else {}
        fresh = last.get("date") == as_of
        rt = signals.reprice(rat.get(c, {}), h, evs.get(c, [])) if fresh else rat.get(c, {})
        row = {"c": c, "ex": s["floor"], "n": (s.get("shortName") or "").strip(),
               "nm": (s.get("companyName") or "").strip(),
               "idx": s.get("indexCode") or None, "ld": s.get("listedDate") or None,
               "sec": secmap.get(c, {}).get("sec", "Khác"), "ind": secmap.get(c, {}).get("ind", "Khác"),
               "p": last.get("close"), "ref": last.get("basicPrice"), "ce": last.get("ceilingPrice"),
               "fl": last.get("floorPrice"), "o": last.get("open"), "h": last.get("high"), "l": last.get("low"),
               "chg": last.get("change") if fresh else 0, "pct": last.get("pctChange") if fresh else 0,
               "vol": last.get("nmVolume") if fresh else 0, "val": last.get("nmValue") if fresh else 0,
               "last": last.get("date")}
        for k, v in rt.items():
            row[k] = v
        fs = signals.foreign_summary(fh.get(c, []))
        if fs and max(r["tradingDate"] for r in fh[c]) != as_of:
            fs.update(fnet=0, fbuy=0, fsell=0)  # không giao dịch phiên mới nhất
        row.update(fs)
        # đơn vị hiển thị: tỷ đồng cho vốn hoá; % cho các tỷ lệ
        if row.get("mc") is not None:
            row["mc"] = row["mc"] / 1e9
        for k in ("dy", "roe", "roa", "gm", "ff", "fo"):
            if row.get(k) is not None:
                row[k] = row[k] * 100
        row.update(technicals(h))
        for k, v in list(row.items()):
            if isinstance(v, float):
                row[k] = r2(v, 2 if abs(v) < 1e6 else 0)
        stocks.append(row)
        if h:
            fnet = {r["tradingDate"]: r.get("netVal") or 0 for r in fh.get(c, [])}
            hrows = [[r["date"], r2(r["adOpen"]), r2(r["adHigh"]), r2(r["adLow"]),
                      r2(r["adClose"]), int(r.get("nmVolume") or 0), int(fnet.get(r["date"], 0))] for r in h]
            hfiles.setdefault(c[0], {})[c] = hrows
            row["sig"] = signals.detect(hrows) if fresh else []
    idx = {}
    for code, rows in ih.items():
        l = rows[-1]
        idx[code] = {"date": l["date"], "close": l["close"], "chg": r2(l.get("change")), "pct": r2(l.get("pctChange")),
                     "adv": l.get("advances"), "dec": l.get("declines"), "unch": l.get("noChange"),
                     "val": l.get("accumulatedVal"), "vol": l.get("accumulatedVol"),
                     "hist": [[r["date"], r["close"]] for r in rows]}
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=7)))
    # chạy trong giờ giao dịch: số liệu của phiên chưa chốt, trang cần nói rõ
    live = as_of == now.date().isoformat() and now.hour < 15
    market = {"asOf": as_of, "generated": now.strftime("%Y-%m-%dT%H:%M"), "live": live,
              "source": "VNDirect finfo API", "signals": signals.SIGNALS, "sectors": sectors, "indices": idx, "stocks": stocks}
    with open(os.path.join(OUT, "market.json"), "w", encoding="utf-8") as f:
        json.dump(market, f, ensure_ascii=False, separators=(",", ":"))
    for k, v in hfiles.items():
        with open(os.path.join(OUT, "hist", f"{k}.json"), "w", encoding="utf-8") as f:
            json.dump(v, f, separators=(",", ":"))
    print(f"Xong: {len(stocks)} mã, phiên {as_of}, {len(hfiles)} file lịch sử")


if __name__ == "__main__":
    if sys.argv[1:] == ["extras"]:
        extras()
    else:
        main()
        extras(events=not os.path.exists(os.path.join(OUT, "events.json")))
