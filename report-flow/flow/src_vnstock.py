"""BCTC theo mã từ thư viện vnstock (cài trên máy chạy workflow từ kho vnstocks.com).

Thư viện đổi giao diện giữa các bản, nên hàm fetch thử lần lượt vài cách gọi và nhớ cách đầu tiên chạy được.
Kết quả được đưa về dạng dài: (kỳ, mã chỉ tiêu, tên chỉ tiêu, cấp, giá trị) rồi lưu vào fact_fin_raw.
"""
import re
import time
import unicodedata

STATEMENTS = {"BS": "balance_sheet", "IS": "income_statement", "CF": "cash_flow", "RATIO": "ratio"}
_WORKING = {}   # statement -> cách gọi chạy được
_ERRORS = {}


def version():
    import vnstock
    return getattr(vnstock, "__version__", "?")


def _strategies(fn):
    names = [fn] + (["ratios"] if fn == "ratio" else [])

    def unified(src):
        def call(sym, period):
            from vnstock import Fundamental
            eq = Fundamental().equity(sym)
            for n in names:
                if hasattr(eq, n):
                    kw = {"period": period}
                    if src:
                        kw["source"] = src
                    return getattr(eq, n)(**kw)
            raise AttributeError(f"không có hàm {names}")
        return (f"Fundamental.equity.{fn}(source={src})", call)

    def legacy(src):
        def call(sym, period):
            from vnstock import Vnstock
            fin = Vnstock().stock(symbol=sym, source=src).finance
            for n in names:
                if hasattr(fin, n):
                    return getattr(fin, n)(period=period, lang="vi")
            raise AttributeError(f"không có hàm {names}")
        return (f"Vnstock.stock(source={src}).finance.{fn}", call)

    def v5(src):
        def call(sym, period):
            from vnstock import Fundamental
            eq = Fundamental().equity
            for n in names:
                if hasattr(eq, n):
                    kw = {"symbol": sym, "period": period}
                    if src:
                        kw["source"] = src
                    return getattr(eq, n)(**kw)
            raise AttributeError(f"không có hàm {names}")
        return (f"Fundamental().equity.{fn}(symbol, source={src})", call)

    # Bản 6 cần khoá FHSC; bản 5 đọc KBS không cần khoá. Thử cách của bản 5 trước.
    return [v5(None), v5("kbs"), v5("KBS"), unified("kbs"), unified("KBS"),
            legacy("KBS"), legacy("VCI"), unified("fhsc")]


def fetch_df(sym, stmt, period="quarter"):
    fn = STATEMENTS[stmt]
    tried = []
    strategies = _strategies(fn)
    if stmt in _WORKING:
        strategies = [s for s in strategies if s[0] == _WORKING[stmt]] + [s for s in strategies if s[0] != _WORKING[stmt]]
    for label, call in strategies:
        try:
            df = call(sym, period)
            if df is not None and len(df):
                _WORKING[stmt] = label
                return label, df
            tried.append(f"{label}: rỗng")
        except Exception as e:  # noqa: BLE001
            tried.append(f"{label}: {type(e).__name__}: {str(e)[:160]}")
    _ERRORS[(sym, stmt)] = tried
    raise RuntimeError(f"{sym} {stmt}: không cách gọi nào chạy được | " + " || ".join(tried))


PERIOD_RE = re.compile(r"^(\d{4})(?:[-_ ]?Q([1-4]))?$")


def norm_period(v):
    s = str(v).strip()
    m = PERIOD_RE.match(s)
    if m:
        return s[:4] + (f"-Q{m.group(2)}" if m.group(2) else "")
    m = re.match(r"^Q([1-4])[/\- ](\d{4})$", s)
    if m:
        return f"{m.group(2)}-Q{m.group(1)}"
    return None


def _num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def to_long(df):
    """Trả về list dict(period, item_key, item_name, level, value) từ DataFrame dài, rộng hoặc theo kỳ."""
    cols = [str(c) for c in df.columns]
    lc = {c.lower(): c for c in cols}
    out = []

    def pick(*names):
        for n in names:
            if n in lc:
                return lc[n]
        return None

    c_period = pick("period", "report_period")
    c_value = pick("value", "item_value")
    if c_period and c_value:   # dạng dài
        c_id = pick("id", "item_id", "line_code")
        c_name = pick("name", "item_name", "item")
        c_lvl = pick("level", "item_level")
        for r in df.to_dict("records"):
            p = norm_period(r[c_period])
            if not p:
                continue
            key = str(r.get(c_id) or r.get(c_name))
            out.append({"period": p, "item_key": key, "item_name": r.get(c_name),
                        "level": _num(r.get(c_lvl)) if c_lvl else None, "value": _num(r[c_value])})
        return out

    period_cols = [c for c in cols if norm_period(c)]
    if len(period_cols) >= 1:   # dạng rộng: mỗi dòng một chỉ tiêu, mỗi cột một kỳ
        c_id = pick("id", "line_code", "item_id")
        c_name = pick("item", "name", "item_name", "chỉ tiêu", "chi tieu")
        c_lvl = pick("level")
        for r in df.to_dict("records"):
            key = str(r.get(c_id) or r.get(c_name))
            for pc in period_cols:
                out.append({"period": norm_period(pc), "item_key": key, "item_name": r.get(c_name),
                            "level": _num(r.get(c_lvl)) if c_lvl else None, "value": _num(r[pc])})
        return out

    # dạng theo kỳ: mỗi dòng một kỳ, mỗi cột một chỉ tiêu (vd. vnstock cũ: Năm, Kỳ, CP, ...)
    c_year = pick("năm", "nam", "yearreport", "year")
    c_q = pick("kỳ", "ky", "lengthreport", "quarter")
    first = cols[0]
    skip = {c for c in (c_year, c_q, pick("cp", "ticker", "symbol"), pick("meta")) if c}
    for r in df.to_dict("records"):
        if c_year:
            y = int(_num(r[c_year]) or 0)
            q = int(_num(r.get(c_q)) or 0) if c_q else 0
            p = f"{y}-Q{q}" if 1 <= q <= 4 else str(y)
        else:
            p = norm_period(r[first])
            skip.add(first)
        if not p:
            continue
        for c in cols:
            if c in skip:
                continue
            v = _num(r[c])
            if v is not None:
                out.append({"period": p, "item_key": c, "item_name": c, "level": None, "value": v})
    return out


def flat_columns(df):
    if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
        df = df.copy()
        df.columns = [" | ".join(str(x) for x in c if str(x) != "") for c in df.columns]
    return df


def fetch(symbols, statements=("BS", "IS", "CF", "RATIO"), period="quarter", pause=0.4, log=print):
    rows = []
    for i, sym in enumerate(symbols):
        for st in statements:
            try:
                label, df = fetch_df(sym, st, period)
                df = flat_columns(df)
                for r in to_long(df):
                    r.update(ticker=sym, statement=st)
                    rows.append(r)
            except Exception as e:  # noqa: BLE001
                log(f"  [bỏ qua] {e}"[:400])
            time.sleep(pause)
        if i % 10 == 0:
            log(f"  vnstock: {i + 1}/{len(symbols)} mã, {len(rows):,} dòng")
    return rows


def probe(symbols, out_path, n_rows=8):
    """Ghi mô tả DataFrame trả về (cột, vài dòng) để đối chiếu khi chuẩn hoá."""
    lines = [f"vnstock version: {version()}"]
    for sym in symbols:
        for st in STATEMENTS:
            try:
                label, df = fetch_df(sym, st, "quarter")
                df = flat_columns(df)
                lines.append(f"\n== {sym} {st} via {label}: shape={df.shape}")
                lines.append("columns: " + " ; ".join(str(c) for c in list(df.columns)[:60]))
                lines.append(df.head(n_rows).to_string(max_cols=12, max_colwidth=40))
            except Exception as e:  # noqa: BLE001
                lines.append(f"\n== {sym} {st}: LỖI {e}"[:2000])
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)


def strip_accents(s):
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
