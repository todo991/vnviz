import asyncio

from amber import data
from amber.app import AmberApp, ChartView


def test_demo_sources_have_expected_shape():
    for fn in (data.world_markets, data.crypto, data.macro, data.central_banks):
        df, src = fn()
        assert src == data.DEMO
        assert {"symbol", "name", "last", "change"} <= set(df.columns)
    df, src = data.news("NVDA")
    assert src == data.DEMO and df["title"].str.contains("DEMO").all()
    df, src = data.filings("NVDA")
    assert src == data.DEMO and {"date", "form", "title"} <= set(df.columns)
    df, src = data.history("NVDA", 1)
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert (df["high"] >= df[["open", "close"]].max(axis=1)).all()
    assert (df["low"] <= df[["open", "close"]].min(axis=1)).all()


def test_app_runs_commands():
    async def go():
        app = AmberApp(start=[])
        async with app.run_test(size=(160, 48)) as pilot:
            for ch in "NVDA GP":
                await pilot.press("space" if ch == " " else ch)
            await pilot.press("enter")
            for _ in range(40):
                await pilot.pause(0.1)
                if app.query_one("#chart", ChartView).frame:
                    break
            frame = app.query_one("#chart", ChartView).frame
            assert frame and frame[1] == "NVDA"
            app.run_line("NVDA CF")
            app.run_line("WEI")
            await pilot.pause(0.5)
            assert app.query_one("#markets").row_count == len(data.WORLD)
            app.run_line("BOGUS COMMAND")
            await pilot.pause(0.1)
            assert "unknown function" in str(app.query_one("#status").render())
    asyncio.run(go())
