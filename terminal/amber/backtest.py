"""Moving-average crossover vs buy & hold, with vectorbt.

Rules that keep the numbers honest:
  * the signal is computed on the close of bar t and filled at the OPEN of
    bar t+1 (no trading on information you could not have had);
  * 0.1% fees and 0.1% slippage on every fill, for the strategy and for buy &
    hold alike;
  * the last 30% of the data is held out. When no parameters are given, the
    fast/slow windows are picked on the first 70% only, then judged on the
    held-out 30%. The out-of-sample row is the one to believe.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

FEES = 0.001
SLIPPAGE = 0.001
OOS_FRACTION = 0.30
INIT_CASH = 100_000.0
GRID_FAST = (10, 20, 50, 100)
GRID_SLOW = (100, 150, 200, 250)


@dataclass
class Stats:
    total_return: float
    cagr: float
    sharpe: float
    max_dd: float
    trades: int
    win_rate: float
    exposure: float

    @property
    def row(self) -> list[str]:
        def p(v):
            return "-" if v != v else f"{v * 100:+.1f}%"
        return [p(self.total_return), p(self.cagr), "-" if self.sharpe != self.sharpe else f"{self.sharpe:.2f}",
                p(-abs(self.max_dd)), str(self.trades),
                "-" if self.win_rate != self.win_rate else f"{self.win_rate * 100:.0f}%",
                f"{self.exposure * 100:.0f}%"]


@dataclass
class Result:
    symbol: str
    fast: int
    slow: int
    optimized: bool
    start: pd.Timestamp
    split: pd.Timestamp
    end: pd.Timestamp
    full: dict[str, Stats]
    insample: dict[str, Stats]
    oos: dict[str, Stats]
    equity: pd.DataFrame = field(repr=False)  # columns: strategy, buyhold (full period)
    grid: pd.DataFrame | None = field(default=None, repr=False)


def crossover_position(close: pd.Series, fast: int, slow: int) -> pd.Series:
    """1 when the fast SMA is above the slow SMA at the close, else 0. NaN warm-up -> 0."""
    f, s = close.rolling(fast).mean(), close.rolling(slow).mean()
    return (f > s).astype(int).where(s.notna(), 0)


def _portfolio(df: pd.DataFrame, position: pd.Series):
    import vectorbt as vbt  # noqa: PLC0415  (slow import)

    # decided at close t -> executed at open t+1
    held = position.shift(1).fillna(0).astype(bool)
    entries = held & ~held.shift(1, fill_value=False)
    exits = ~held & held.shift(1, fill_value=False)
    return vbt.Portfolio.from_signals(
        close=df["close"], entries=entries, exits=exits, price=df["open"],
        fees=FEES, slippage=SLIPPAGE, init_cash=INIT_CASH, freq="1D",
    ), held


def _stats(pf, held: pd.Series) -> Stats:
    value = pf.value()
    years = max((value.index[-1] - value.index[0]).days / 365.25, 1e-9)
    tr = float(value.iloc[-1] / value.iloc[0] - 1)
    cagr = (1 + tr) ** (1 / years) - 1 if tr > -1 else -1.0
    rets = value.pct_change().dropna()
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else float("nan")
    dd = float((value / value.cummax() - 1).min())
    trades = pf.trades.records_readable if hasattr(pf.trades, "records_readable") else None
    n = int(pf.trades.count())
    if n:
        pnl = trades["PnL"] if trades is not None and "PnL" in trades else pd.Series(pf.trades.pnl.values)
        win = float((pnl > 0).mean())
    else:
        win = float("nan")
    return Stats(tr, cagr, sharpe, dd, n, win, float(held.mean()))


def _evaluate(df: pd.DataFrame, position: pd.Series) -> tuple[Stats, Stats, pd.Series]:
    """Stats for the rule and for buy & hold on this slice of data."""
    pf, held = _portfolio(df, position)
    # buy & hold: same mechanics, "decide" to buy at the first close, fill next open
    bh_pos = pd.Series(1, index=df.index)
    pf_bh, held_bh = _portfolio(df, bh_pos)
    return _stats(pf, held), _stats(pf_bh, held_bh), pd.concat(
        {"strategy": pf.value(), "buyhold": pf_bh.value()}, axis=1)


def run(df: pd.DataFrame, symbol: str, fast: int | None = None, slow: int | None = None) -> Result:
    df = df[["open", "high", "low", "close"]].dropna().copy()
    if len(df) < 300:
        raise ValueError(f"need at least 300 daily bars, got {len(df)}")
    cut = int(len(df) * (1 - OOS_FRACTION))
    split = df.index[cut]

    grid = None
    optimized = fast is None or slow is None
    if optimized:
        rows = []
        is_df = df.iloc[:cut]
        for f in GRID_FAST:
            for s in GRID_SLOW:
                if f >= s:
                    continue
                # windows are picked looking ONLY at in-sample data
                st, _, _ = _evaluate(is_df, crossover_position(is_df["close"], f, s))
                rows.append({"fast": f, "slow": s, "sharpe": st.sharpe, "cagr": st.cagr})
        grid = pd.DataFrame(rows).sort_values("sharpe", ascending=False, na_position="last")
        fast, slow = int(grid.iloc[0]["fast"]), int(grid.iloc[0]["slow"])
    if fast >= slow:
        raise ValueError("fast window must be shorter than slow window")

    # positions use only past closes, so computing them on the full series and
    # then slicing does not leak future data into the out-of-sample window
    pos = crossover_position(df["close"], fast, slow)
    full_s, full_b, equity = _evaluate(df, pos)
    is_s, is_b, _ = _evaluate(df.iloc[:cut], pos.iloc[:cut])
    oos_s, oos_b, _ = _evaluate(df.iloc[cut:], pos.iloc[cut:])
    return Result(symbol, fast, slow, optimized, df.index[0], split, df.index[-1],
                  {"strategy": full_s, "buyhold": full_b},
                  {"strategy": is_s, "buyhold": is_b},
                  {"strategy": oos_s, "buyhold": oos_b},
                  equity, grid)


SPARK = "▁▂▃▄▅▆▇█"


def sparkline(values: pd.Series, width: int, lo: float | None = None, hi: float | None = None) -> str:
    v = values.dropna().to_numpy()
    if len(v) == 0 or width <= 0:
        return ""
    idx = np.linspace(0, len(v) - 1, width).round().astype(int)
    v = v[idx]
    lo = v.min() if lo is None else lo
    hi = v.max() if hi is None else hi
    if hi == lo:
        return SPARK[0] * len(v)
    return "".join(SPARK[int((x - lo) / (hi - lo) * (len(SPARK) - 1))] for x in v)
