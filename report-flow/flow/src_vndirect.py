"""Nhóm A và B: giá, chỉ số, độ rộng, khối ngoại, danh mục ngành, chỉ số định giá.

Nguồn: API công khai VNDirect finfo (cùng nguồn repo vnviz đang dùng, đã chạy được trên GitHub Actions).
Các endpoint và tên trường lấy từ fetch.py / fetch_full.py của vnviz.
"""
import datetime as dt

from net import get_json

BASE = "https://api-finfo.vndirect.com.vn/v4"
SOURCE = "vndirect-finfo"
INDICES = ["VNINDEX", "VN30", "HNX", "HNX30", "UPCOM"]
PRICE_FIELDS = ("code,floor,date,open,high,low,close,average,nmVolume,nmValue,ptVolume,ptValue,"
                "adOpen,adHigh,adLow,adClose,basicPrice,ceilingPrice,floorPrice,pctChange")
FOREIGN_FIELDS = "code,tradingDate,buyVol,sellVol,netVol,buyVal,sellVal,netVal,currentRoom,totalRoom"
INDEX_FIELDS = ("code,date,open,high,low,close,pctChange,accumulatedVol,accumulatedVal,"
                "advances,declines,noChange")
RATIO_CODES = {  # mã của nguồn -> mã nội bộ
    "MARKETCAP": "market_cap", "PRICE_TO_EARNINGS": "pe", "PRICE_TO_BOOK": "pb",
    "PRICE_TO_SALES": "ps", "DIVIDEND_YIELD": "div_yield", "BETA": "beta",
    "ROAE_TR_AVG5Q": "roe_ttm", "ROAA_TR_AVG5Q": "roa_ttm", "EPS_TR": "eps_ttm",
    "BVPS_CR": "bvps", "GROSS_MARGIN_TR": "gross_margin_ttm", "OUTSTANDING_SHARES": "shares_out",
    "FREEFLOAT": "free_float", "FOREIGN_OWNERSHIP": "foreign_own",
}


def _get(path, params):
    return get_json(f"{BASE}/{path}", params)


def _get_all(path, q, fields, size=50000):
    first = _get(path, {"q": q, "size": size, "page": 1, "fields": fields})
    rows, pages = first["data"], first.get("totalPages", 1)
    for p in range(2, pages + 1):
        rows += _get(path, {"q": q, "size": size, "page": p, "fields": fields})["data"]
    return rows


def securities():
    """Danh sách mã đang niêm yết kèm ngành ICB cấp 2/3."""
    stocks = _get("stocks", {"q": "type:stock~floor:HOSE,HNX,UPCOM~status:listed", "size": 5000,
                             "fields": "code,floor,shortName,companyName"})["data"]
    sec = {}
    for lvl, key in ((2, "sector_l2"), (3, "sector_l3")):
        for row in _get("industry_classification", {"q": f"industryLevel:{lvl}", "size": 500})["data"]:
            for c in (row.get("codeList") or "").split(","):
                if c.strip():
                    sec.setdefault(c.strip(), {})[key] = row["vietnameseName"].strip()
    out = []
    for s in stocks:
        info = sec.get(s["code"], {})
        out.append({
            "ticker": s["code"], "exchange": s.get("floor"),
            "name": s.get("companyName") or s.get("shortName"),
            "sector_l2": info.get("sector_l2"), "sector_l3": info.get("sector_l3"),
            "is_bank": int("ngân hàng" in (info.get("sector_l2") or "").lower()),
            "listed": 1, "updated_at": dt.date.today().isoformat(),
        })
    return out


def _pct(close, ref):
    return None if not close or not ref else round((close / ref - 1) * 100, 4)


def prices(start, end):
    rows = _get_all("stock_prices", f"type:STOCK~date:gte:{start}~date:lte:{end}", PRICE_FIELDS)
    return [map_price(r) for r in rows]


def map_price(r):
    return {
        "ticker": r["code"], "trade_date": r["date"],
        "open": r.get("open"), "high": r.get("high"), "low": r.get("low"), "close": r.get("close"),
        "adj_open": r.get("adOpen"), "adj_high": r.get("adHigh"), "adj_low": r.get("adLow"),
        "adj_close": r.get("adClose"),
        "ref_price": r.get("basicPrice"), "ceiling": r.get("ceilingPrice"), "floor": r.get("floorPrice"),
        "volume": r.get("nmVolume"), "value": r.get("nmValue"),
        "pt_volume": r.get("ptVolume"), "pt_value": r.get("ptValue"),
        "pct_change": r["pctChange"] if r.get("pctChange") is not None else _pct(r.get("close"), r.get("basicPrice")),
    }


def foreign(start, end):
    rows = _get_all("foreigns", f"type:STOCK~tradingDate:gte:{start}~tradingDate:lte:{end}", FOREIGN_FIELDS)
    return [map_foreign(r) for r in rows]


def map_foreign(r):
    return {
        "ticker": r["code"], "trade_date": r["tradingDate"],
        "buy_vol": r.get("buyVol"), "sell_vol": r.get("sellVol"), "net_vol": r.get("netVol"),
        "buy_val": r.get("buyVal"), "sell_val": r.get("sellVal"), "net_val": r.get("netVal"),
        "current_room": r.get("currentRoom"), "total_room": r.get("totalRoom"),
    }


def indices(start):
    rows = _get_all("vnmarket_prices", f"code:{','.join(INDICES)}~date:gte:{start}", INDEX_FIELDS)
    return [map_index(r) for r in rows]


def map_index(r):
    i = lambda k: None if r.get(k) is None else int(r[k])  # noqa: E731
    return {
        "index_code": r["code"], "trade_date": r["date"],
        "open": r.get("open"), "high": r.get("high"), "low": r.get("low"), "close": r.get("close"),
        "pct_change": r.get("pctChange"), "volume": r.get("accumulatedVol"), "value": r.get("accumulatedVal"),
        "advances": i("advances"), "declines": i("declines"), "unchanged": i("noChange"),
    }


def ratios_latest(codes):
    """Chỉ số định giá/hiệu quả mới nhất do nguồn tính sẵn."""
    out = []
    for i in range(0, len(codes), 60):
        batch = codes[i:i + 60]
        rows = _get("ratios/latest", {"order": "reportDate", "filter": "ratioCode:" + ",".join(RATIO_CODES),
                                      "where": "code:" + ",".join(batch), "size": 5000})["data"]
        for r in rows:
            out.append({"ticker": r["code"], "as_of": (r.get("reportDate") or dt.date.today().isoformat())[:10],
                        "period_type": "LATEST", "ratio": RATIO_CODES[r["ratioCode"]], "value": r.get("value"),
                        "method": "source"})
    return out
