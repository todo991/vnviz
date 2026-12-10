"""Daily candlestick chart rendered with box-drawing characters as Rich Text."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from rich.text import Text

AMBER = "#ffb000"
DIM = "#8a6000"
UP = "#2ecc40"
DOWN = "#ff4136"
SMA_FAST_COLOR = "#ffffff"
SMA_SLOW_COLOR = "#00bfff"

AXIS_W = 10  # right-hand price axis


def add_smas(df: pd.DataFrame, fast: int = 50, slow: int = 200) -> pd.DataFrame:
    out = df.copy()
    out[f"sma{fast}"] = out["close"].rolling(fast).mean()
    out[f"sma{slow}"] = out["close"].rolling(slow).mean()
    return out


def _fmt(v: float) -> str:
    if v != v:
        return "-"
    if abs(v) >= 10000:
        return f"{v:,.0f}"
    if abs(v) >= 100:
        return f"{v:,.2f}"
    return f"{v:.4g}" if abs(v) < 1 else f"{v:.2f}"


def render_candles(df: pd.DataFrame, width: int, height: int, symbol: str = "",
                   source: str = "", fast: int = 50, slow: int = 200) -> Text:
    """Render the most recent candles that fit in ``width`` x ``height`` cells.

    SMAs are computed on the full history passed in, then the window is cut,
    so a 200-day average is correct from the first visible candle.
    """
    width = max(width, AXIS_W + 10)
    height = max(height, 8)
    plot_w = width - AXIS_W - 1
    plot_h = height - 3  # header + date axis + legend
    data = add_smas(df, fast, slow).iloc[-plot_w:]
    n = len(data)

    text = Text(no_wrap=True, overflow="crop")
    if n == 0:
        text.append(f" {symbol}: no data", style=DOWN)
        return text

    last = data["close"].iloc[-1]
    prev = data["close"].iloc[-2] if n > 1 else last
    chg = last - prev
    pct = (last / prev - 1) * 100 if prev else 0.0
    col = UP if chg >= 0 else DOWN
    text.append(f" {symbol} ", style=f"bold black on {AMBER}")
    text.append(f" {_fmt(last)} ", style=f"bold {AMBER}")
    text.append(f"{chg:+.2f} ({pct:+.2f}%)", style=f"bold {col}")
    text.append(f"  {data.index[0]:%Y-%m-%d} → {data.index[-1]:%Y-%m-%d}  D", style=DIM)
    if source:
        text.append(f"  src:{source}", style=f"bold {DOWN}" if source == "DEMO" else DIM)
    text.append("\n")

    hi_cols = data[["high", f"sma{fast}", f"sma{slow}"]].max(axis=1)
    lo_cols = data[["low", f"sma{fast}", f"sma{slow}"]].min(axis=1)
    top, bot = float(hi_cols.max()), float(lo_cols.min())
    if not math.isfinite(top) or not math.isfinite(bot) or top == bot:
        top, bot = float(data["high"].max()) + 1, float(data["low"].min()) - 1
    span = top - bot

    def row(price: float) -> int:
        # 0 = top row
        return int(round((top - price) / span * (plot_h - 1)))

    grid = [[(" ", "")] * plot_w for _ in range(plot_h)]
    o, h, l, c = (data[k].to_numpy() for k in ("open", "high", "low", "close"))
    sf, ss = data[f"sma{fast}"].to_numpy(), data[f"sma{slow}"].to_numpy()

    for x in range(n):
        color = UP if c[x] >= o[x] else DOWN
        r_hi, r_lo = row(h[x]), row(l[x])
        r_bt, r_bb = sorted((row(o[x]), row(c[x])))
        for y in range(r_hi, r_lo + 1):
            grid[y][x] = ("│", color)
        for y in range(r_bt, r_bb + 1):
            grid[y][x] = ("█", color)
        for val, sty in ((ss[x], SMA_SLOW_COLOR), (sf[x], SMA_FAST_COLOR)):
            if val == val:
                y = row(val)
                if grid[y][x][0] != "█":
                    grid[y][x] = ("•", sty)

    tick_rows = set(np.linspace(0, plot_h - 1, min(plot_h, 8)).round().astype(int).tolist())
    for y in range(plot_h):
        line = grid[y]
        run_char, run_style, buf = None, None, []
        for ch, sty in line:
            if sty != run_style and buf:
                text.append("".join(buf), style=run_style or None)
                buf = []
            run_style = sty
            buf.append(ch)
        if buf:
            text.append("".join(buf), style=run_style or None)
        price = top - y / max(plot_h - 1, 1) * span
        if y == row(last):
            text.append(" " + f"{_fmt(last):>{AXIS_W}}", style=f"bold black on {col}")
        elif y in tick_rows:
            text.append(" " + f"{_fmt(price):>{AXIS_W}}", style=DIM)
        text.append("\n")

    # date axis: a label roughly every 12 columns, at month boundaries when possible
    axis = [" "] * plot_w
    x = 0
    short = (data.index[-1] - data.index[0]).days < 400
    while x < n:
        label = f"{data.index[x]:%d%b}" if short else f"{data.index[x]:%b%y}"
        if x + len(label) <= plot_w:
            axis[x:x + len(label)] = list(label)
        x += max(12, len(label) + 2)
    text.append("".join(axis), style=DIM)
    text.append("\n")
    text.append(" ── ", style=SMA_FAST_COLOR)
    text.append(f"SMA{fast} {_fmt(sf[-1])}", style=SMA_FAST_COLOR)
    text.append("   ── ", style=SMA_SLOW_COLOR)
    text.append(f"SMA{slow} {_fmt(ss[-1])}", style=SMA_SLOW_COLOR)
    text.append(f"   vol {int(data['volume'].iloc[-1]):,}", style=DIM)
    return text
