from amber import data
from amber.chart import add_smas, render_candles


def test_render_fits_box_and_marks_demo():
    df, src = data.history("NVDA", 2)
    t = render_candles(df, 100, 30, "NVDA", src)
    lines = t.plain.split("\n")
    assert len(lines) == 30
    assert all(len(line) <= 100 for line in lines)
    assert "src:DEMO" in lines[0]
    assert "SMA50" in lines[-1] and "SMA200" in lines[-1]
    assert "█" in t.plain


def test_smas_use_history_before_window():
    df, _ = data.history("NVDA", 2)
    s = add_smas(df)
    # the last visible bar's 200-day SMA equals the plain mean of the last 200 closes
    assert abs(s["sma200"].iloc[-1] - df["close"].iloc[-200:].mean()) < 1e-9


def test_tiny_box_does_not_crash():
    df, _ = data.history("X", 1)
    render_candles(df, 5, 3, "X")
    render_candles(df.iloc[:0], 80, 20, "X")
