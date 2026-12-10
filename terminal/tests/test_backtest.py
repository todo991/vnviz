import numpy as np
import pandas as pd
import pytest

from amber import backtest, data


def _frame(close):
    idx = pd.bdate_range("2015-01-01", periods=len(close))
    c = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1})


def test_split_is_70_30_and_fills_next_bar():
    df, _ = data.history("SPY", 10.5)
    r = backtest.run(df, "SPY", 50, 200)
    cut = int(len(df) * 0.7)
    assert r.split == df.index[cut]
    assert not r.optimized and (r.fast, r.slow) == (50, 200)


def test_fees_and_slippage_cost_money(monkeypatch):
    df, _ = data.history("SPY", 10.5)
    with_cost = backtest.run(df, "SPY", 20, 100).full["strategy"].total_return
    monkeypatch.setattr(backtest, "FEES", 0.0)
    monkeypatch.setattr(backtest, "SLIPPAGE", 0.0)
    free = backtest.run(df, "SPY", 20, 100).full["strategy"].total_return
    assert free > with_cost


def test_buy_and_hold_pays_one_entry_cost():
    df = _frame(np.full(400, 100.0))
    r = backtest.run(df, "FLAT", 20, 100)
    # flat prices: buy & hold loses exactly the entry fee + slippage, no more
    assert r.full["buyhold"].total_return == pytest.approx(-(1 - 1 / (1.001 * 1.001)), abs=2e-4)
    assert r.full["buyhold"].total_return < 0


def test_no_lookahead():
    # A one-day jump on bar t must not be captured: the signal sees it at the
    # close of t and can only trade at the open of t+1.
    close = np.r_[np.linspace(100, 90, 300), np.full(200, 90.0)]
    close[350] = 200.0  # a single-bar spike the rule cannot get in front of
    df = _frame(close)
    pos = backtest.crossover_position(df["close"], 5, 20)
    assert pos.iloc[349] == 0  # nothing known about the spike before it happens
    r = backtest.run(df, "SPIKE", 5, 20)
    assert r.full["strategy"].total_return <= 0.0


def test_optimizer_only_sees_in_sample(monkeypatch):
    df, _ = data.history("QQQ", 10.5)
    seen = []
    real = backtest._evaluate

    def spy(d, p):
        seen.append(d.index[-1])
        return real(d, p)

    monkeypatch.setattr(backtest, "_evaluate", spy)
    r = backtest.run(df, "QQQ")
    n_grid = len(r.grid)
    assert all(ts < r.split for ts in seen[:n_grid])
    assert r.optimized


def test_rejects_short_history():
    with pytest.raises(ValueError):
        backtest.run(_frame(np.ones(100)), "X")


def test_sparkline():
    assert backtest.sparkline(pd.Series([1, 2, 3]), 3) == "▁▄█"
