"""Data access for the terminal.

Every public function returns ``(data, source)``. ``source`` names where the
data came from (``"yfinance"``, ``"sec"``, ``"binance"`` ...). When a live
source fails, or when ``AMBER_DEMO=1`` is set, the function returns generated
demo data instead and ``source`` is ``"DEMO"``, which the UI shows in red so
nobody mistakes it for a real market.

Free sources used:
    stocks / indices / news   Yahoo Finance via OpenBB (no key)
    macro                     FRED via OpenBB (one free key: FRED_API_KEY)
    filings                   SEC EDGAR via OpenBB (no key)
    crypto                    Binance via ccxt (no key)
    central banks             Federal Reserve, ECB, IMF via OpenBB (no key)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import logging
import os
import threading
from typing import Any

import numpy as np
import pandas as pd

log = logging.getLogger("amber.data")

DEMO = "DEMO"

WORLD = [
    # (symbol, label, region)
    ("^GSPC", "S&P 500", "AMER"),
    ("^NDX", "NASDAQ 100", "AMER"),
    ("^DJI", "DOW JONES", "AMER"),
    ("^RUT", "RUSSELL 2000", "AMER"),
    ("^GSPTSE", "S&P/TSX", "AMER"),
    ("^BVSP", "IBOVESPA", "AMER"),
    ("^STOXX50E", "EURO STOXX 50", "EMEA"),
    ("^FTSE", "FTSE 100", "EMEA"),
    ("^GDAXI", "DAX", "EMEA"),
    ("^FCHI", "CAC 40", "EMEA"),
    ("^N225", "NIKKEI 225", "APAC"),
    ("^HSI", "HANG SENG", "APAC"),
    ("000001.SS", "SHANGHAI", "APAC"),
    ("^KS11", "KOSPI", "APAC"),
    ("^BSESN", "SENSEX", "APAC"),
    ("^VIX", "VIX", "VOL"),
    ("^TNX", "US 10Y YLD", "RATES"),
    ("EURUSD=X", "EUR/USD", "FX"),
    ("JPY=X", "USD/JPY", "FX"),
    ("GC=F", "GOLD", "CMDTY"),
    ("CL=F", "WTI CRUDE", "CMDTY"),
]

CRYPTO = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT", "DOGE/USDT", "ADA/USDT", "AVAX/USDT"]

FRED_SERIES = [
    ("FEDFUNDS", "Fed funds rate", "%"),
    ("CPIAUCSL", "CPI, all items", "idx"),
    ("UNRATE", "Unemployment rate", "%"),
    ("DGS10", "10Y Treasury", "%"),
    ("DGS2", "2Y Treasury", "%"),
    ("T10Y2Y", "10Y-2Y spread", "%"),
    ("GDPC1", "Real GDP", "bn$"),
    ("M2SL", "M2 money stock", "bn$"),
]


def demo_forced() -> bool:
    return os.environ.get("AMBER_DEMO", "").strip() not in ("", "0", "false", "no")


# --------------------------------------------------------------------------- #
# OpenBB is slow to import (it builds its command tree on first use), so it is
# loaded once, lazily, from a worker thread.
_obb = None
_obb_lock = threading.Lock()


def obb():
    global _obb
    with _obb_lock:
        if _obb is None:
            from openbb import obb as _o  # noqa: PLC0415

            key = os.environ.get("FRED_API_KEY")
            if key:
                try:
                    _o.user.credentials.fred_api_key = key
                except Exception:  # pragma: no cover - depends on OpenBB version
                    log.warning("could not set FRED key on OpenBB")
            _obb = _o
    return _obb


def _to_df(result: Any) -> pd.DataFrame:
    df = result.to_df() if hasattr(result, "to_df") else pd.DataFrame(result)
    return df


def _pick(row: pd.Series | dict, *names: str, default=np.nan):
    for n in names:
        v = row.get(n) if hasattr(row, "get") else None
        if v is not None and not (isinstance(v, float) and np.isnan(v)):
            return v
    return default


# --------------------------------------------------------------------------- #
# Demo data: deterministic per symbol so the same ticker always looks the same.
def _seed(symbol: str) -> int:
    return int(hashlib.sha256(symbol.upper().encode()).hexdigest()[:8], 16)


def demo_ohlcv(symbol: str, days: int = 2600, end: dt.date | None = None) -> pd.DataFrame:
    """Geometric Brownian motion with regimes, as daily OHLCV on business days."""
    rng = np.random.default_rng(_seed(symbol))
    end = end or dt.date.today()
    idx = pd.bdate_range(end=end, periods=days)
    start = 20 + (_seed(symbol) % 400)
    drift = rng.normal(0.0004, 0.0002)
    vol = 0.012 + (_seed(symbol) % 20) / 1000
    regime = np.repeat(rng.normal(0, 0.0012, days // 120 + 1), 120)[:days]
    rets = rng.normal(drift + regime, vol)
    close = start * np.exp(np.cumsum(rets))
    open_ = np.r_[close[0], close[:-1]] * np.exp(rng.normal(0, vol / 3, days))
    hi = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, vol / 2, days)))
    lo = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, vol / 2, days)))
    volume = rng.lognormal(16, 0.4, days).astype(np.int64)
    return pd.DataFrame(
        {"open": open_, "high": hi, "low": lo, "close": close, "volume": volume}, index=idx
    ).rename_axis("date")


def _demo_quote(symbol: str, label: str, region: str) -> dict:
    df = demo_ohlcv(symbol, days=260)
    last, prev = df["close"].iloc[-1], df["close"].iloc[-2]
    return {"symbol": symbol, "name": label, "region": region, "last": last,
            "change": last - prev, "pct": (last / prev - 1) * 100}


# --------------------------------------------------------------------------- #
def history(symbol: str, years: float = 2.0) -> tuple[pd.DataFrame, str]:
    """Daily OHLCV, oldest first, index = date, columns open/high/low/close/volume."""
    symbol = symbol.upper()
    days = int(years * 365.25)
    if not demo_forced():
        try:
            start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
            df = _to_df(obb().equity.price.historical(symbol, start_date=start, provider="yfinance"))
            df.columns = [c.lower() for c in df.columns]
            df.index = pd.to_datetime(df.index)
            df = df[["open", "high", "low", "close", "volume"]].dropna(subset=["close"]).sort_index()
            if len(df):
                return df, "yfinance"
        except Exception as e:
            log.warning("history %s failed: %s", symbol, e)
    return demo_ohlcv(symbol, days=int(years * 252)), DEMO


def world_markets() -> tuple[pd.DataFrame, str]:
    if not demo_forced():
        try:
            syms = ",".join(s for s, _, _ in WORLD)
            q = _to_df(obb().equity.price.quote(syms, provider="yfinance"))
            q = q.reset_index() if "symbol" not in q.columns else q
            by = {r["symbol"]: r for _, r in q.iterrows()}
            rows = []
            for s, label, region in WORLD:
                r = by.get(s)
                if r is None:
                    continue
                last = _pick(r, "last_price", "price", "regular_market_price")
                prev = _pick(r, "prev_close", "previous_close")
                chg = _pick(r, "change", default=last - prev if prev == prev else np.nan)
                pct = _pick(r, "change_percent", "change_percentage", default=np.nan)
                if pct == pct and abs(pct) < 1 and prev == prev and abs(chg / prev) > 0.0001:
                    pct = pct * 100  # some providers return a fraction
                if pct != pct and prev == prev and prev:
                    pct = (last / prev - 1) * 100
                rows.append({"symbol": s, "name": label, "region": region,
                             "last": last, "change": chg, "pct": pct})
            if rows:
                return pd.DataFrame(rows), "yfinance"
        except Exception as e:
            log.warning("world markets failed: %s", e)
    return pd.DataFrame([_demo_quote(*w) for w in WORLD]), DEMO


def crypto() -> tuple[pd.DataFrame, str]:
    if not demo_forced():
        try:
            import ccxt  # noqa: PLC0415

            ex = ccxt.binance({"enableRateLimit": True, "timeout": 10000})
            t = ex.fetch_tickers(CRYPTO)
            rows = [{"symbol": s, "name": s.split("/")[0], "region": "BINANCE",
                     "last": t[s]["last"], "change": t[s].get("change"),
                     "pct": t[s].get("percentage")} for s in CRYPTO if s in t]
            if rows:
                return pd.DataFrame(rows), "binance"
        except Exception as e:
            log.warning("crypto failed: %s", e)
    return pd.DataFrame([_demo_quote(s, s.split("/")[0], "BINANCE") for s in CRYPTO]), DEMO


def crypto_history(pair: str, years: float = 2.0) -> tuple[pd.DataFrame, str]:
    pair = pair.upper()
    if "/" not in pair:
        pair = f"{pair}/USDT"
    if not demo_forced():
        try:
            import ccxt  # noqa: PLC0415

            ex = ccxt.binance({"enableRateLimit": True, "timeout": 10000})
            since = ex.milliseconds() - int(years * 365.25 * 86400000)
            rows: list = []
            while True:
                batch = ex.fetch_ohlcv(pair, "1d", since=since, limit=1000)
                if not batch:
                    break
                rows += batch
                if len(batch) < 1000:
                    break
                since = batch[-1][0] + 86400000
            if rows:
                df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
                df.index = pd.to_datetime(df.pop("ts"), unit="ms").rename("date")
                return df, "binance"
        except Exception as e:
            log.warning("crypto history %s failed: %s", pair, e)
    return demo_ohlcv(pair, days=int(years * 365)), DEMO


def news(symbol: str, limit: int = 30) -> tuple[pd.DataFrame, str]:
    """Columns: date, title, source, url."""
    symbol = symbol.upper()
    if not demo_forced():
        try:
            df = _to_df(obb().news.company(symbol, provider="yfinance", limit=limit)).reset_index()
            out = pd.DataFrame({
                "date": pd.to_datetime(df.get("date"), errors="coerce", utc=True),
                "title": df.get("title"),
                "source": df.get("source", df.get("publisher", "")),
                "url": df.get("url", ""),
            }).sort_values("date", ascending=False)
            if len(out):
                return out.head(limit), "yfinance"
        except Exception as e:
            log.warning("news %s failed: %s", symbol, e)
    rng = np.random.default_rng(_seed(symbol))
    verbs = ["beats estimates", "guides higher", "faces probe", "launches product", "cut by analyst",
             "added to index", "announces buyback", "misses on margin", "signs supply deal"]
    now = pd.Timestamp.now(tz="UTC")
    rows = [{"date": now - pd.Timedelta(hours=int(h)),
             "title": f"[DEMO] {symbol} {verbs[i % len(verbs)]}",
             "source": "demo", "url": ""}
            for i, h in enumerate(sorted(rng.integers(1, 240, 12)))]
    return pd.DataFrame(rows), DEMO


def filings(symbol: str, limit: int = 30) -> tuple[pd.DataFrame, str]:
    """SEC EDGAR filings. Columns: date, form, title, url."""
    symbol = symbol.upper()
    if not demo_forced():
        try:
            df = _to_df(obb().equity.fundamental.filings(symbol, provider="sec", limit=limit)).reset_index()
            date = df.get("filing_date", df.get("report_date", df.get("date")))
            out = pd.DataFrame({
                "date": pd.to_datetime(date, errors="coerce"),
                "form": df.get("report_type", df.get("form_type", df.get("type", ""))),
                "title": df.get("primary_doc_description", df.get("description", df.get("report_type", ""))),
                "url": df.get("report_url", df.get("filing_detail_url", df.get("url", ""))),
            }).sort_values("date", ascending=False)
            if len(out):
                return out.head(limit), "sec"
        except Exception as e:
            log.warning("filings %s failed: %s", symbol, e)
    today = pd.Timestamp.today().normalize()
    forms = ["10-Q", "8-K", "4", "10-K", "8-K", "4", "10-Q", "DEF 14A"]
    rows = [{"date": today - pd.Timedelta(days=17 * i + 3), "form": f,
             "title": f"[DEMO] {symbol} {f} filing", "url": ""} for i, f in enumerate(forms)]
    return pd.DataFrame(rows), DEMO


def macro() -> tuple[pd.DataFrame, str]:
    """Latest FRED values. Needs FRED_API_KEY (free at fred.stlouisfed.org)."""
    if not demo_forced() and os.environ.get("FRED_API_KEY"):
        try:
            start = (dt.date.today() - dt.timedelta(days=800)).isoformat()
            syms = ",".join(s for s, _, _ in FRED_SERIES)
            df = _to_df(obb().economy.fred_series(syms, start_date=start, provider="fred"))
            rows = []
            for s, label, unit in FRED_SERIES:
                if s not in df.columns:
                    continue
                col = df[s].dropna()
                if len(col) < 2:
                    continue
                rows.append({"symbol": s, "name": label, "region": unit,
                             "last": float(col.iloc[-1]), "change": float(col.iloc[-1] - col.iloc[-2]),
                             "pct": float((col.iloc[-1] / col.iloc[-2] - 1) * 100) if col.iloc[-2] else np.nan,
                             "asof": col.index[-1]})
            if rows:
                return pd.DataFrame(rows), "fred"
        except Exception as e:
            log.warning("fred failed: %s", e)
    rows = []
    for s, label, unit in FRED_SERIES:
        q = _demo_quote(s, label, unit)
        rows.append(q)
    return pd.DataFrame(rows), DEMO


def central_banks() -> tuple[pd.DataFrame, str]:
    """Policy/overnight rates from the Fed and ECB, CPI from the IMF. No keys."""
    rows: list[dict] = []
    sources: list[str] = []
    if not demo_forced():
        start = (dt.date.today() - dt.timedelta(days=120)).isoformat()

        def last_two(df: pd.DataFrame, col_candidates=("rate", "value")) -> tuple[float, float, Any]:
            col = next((c for c in col_candidates if c in df.columns), df.select_dtypes("number").columns[0])
            s = df[col].dropna()
            v, p = float(s.iloc[-1]), float(s.iloc[-2]) if len(s) > 1 else float(s.iloc[-1])
            if abs(v) < 1 and abs(v) > 0:  # fraction -> percent
                v, p = v * 100, p * 100
            return v, p, s.index[-1]

        jobs = [
            ("EFFR", "Fed effective funds", "FED",
             lambda: obb().fixedincome.rate.effr(start_date=start, provider="federal_reserve")),
            ("SOFR", "Secured overnight", "FED",
             lambda: obb().fixedincome.rate.sofr(start_date=start, provider="federal_reserve")),
            ("ESTR", "Euro short-term rate", "ECB",
             lambda: obb().fixedincome.rate.estr(start_date=start, provider="ecb")),
        ]
        for sym, label, bank, fn in jobs:
            try:
                v, p, asof = last_two(_to_df(fn()))
                rows.append({"symbol": sym, "name": label, "region": bank, "last": v,
                             "change": v - p, "pct": np.nan, "asof": asof})
                sources.append(bank.lower())
            except Exception as e:
                log.warning("%s failed: %s", sym, e)
        for iso, name in (("USA", "US CPI y/y"), ("DEU", "Germany CPI y/y"), ("JPN", "Japan CPI y/y")):
            try:
                df = _to_df(obb().economy.cpi(country=iso, provider="imf", transform="yoy"))
                v, p, asof = last_two(df, ("value",))
                rows.append({"symbol": f"CPI.{iso}", "name": name, "region": "IMF", "last": v,
                             "change": v - p, "pct": np.nan, "asof": asof})
                sources.append("imf")
            except Exception as e:
                log.warning("IMF CPI %s failed: %s", iso, e)
    if rows:
        return pd.DataFrame(rows), "+".join(dict.fromkeys(sources))
    demo = [("EFFR", "Fed effective funds", "FED"), ("SOFR", "Secured overnight", "FED"),
            ("ESTR", "Euro short-term rate", "ECB"), ("CPI.USA", "US CPI y/y", "IMF"),
            ("CPI.DEU", "Germany CPI y/y", "IMF"), ("CPI.JPN", "Japan CPI y/y", "IMF")]
    out = []
    for s, label, bank in demo:
        rng = np.random.default_rng(_seed(s))
        v = float(rng.uniform(0.5, 5.0))
        out.append({"symbol": s, "name": label, "region": bank, "last": v,
                    "change": float(rng.normal(0, 0.05)), "pct": np.nan})
    return pd.DataFrame(out), DEMO
