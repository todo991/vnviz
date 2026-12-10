"""AMBER terminal: black screen, amber text, command line on top.

    python -m amber                       # in the terminal
    textual serve "python -m amber"       # in the browser
    AMBER_DEMO=1 python -m amber          # generated data, no network
"""

from __future__ import annotations

import datetime as dt
import logging
import os
from pathlib import Path

import pandas as pd
from rich.table import Table
from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal
from textual.widget import Widget
from textual.widgets import DataTable, Input, Static

from amber import backtest, data
from amber.chart import AMBER, DIM, DOWN, UP, render_candles
from amber.commands import HELP, CommandError, is_crypto, parse

LOG_FILE = Path(os.environ.get("AMBER_LOG", Path.home() / ".amber.log"))


def _src_style(src: str) -> str:
    return f"[bold {DOWN}]src:DEMO[/]" if src == data.DEMO else f"[{DIM}]src:{src}[/]"


def _num(v, nd=2) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    if v != v:
        return "-"
    return f"{v:,.{nd}f}"


class ChartView(Widget):
    """Re-renders the candles whenever the panel is resized."""

    frame: tuple | None = None

    def show(self, df, symbol: str, src: str) -> None:
        self.frame = (df, symbol, src)
        self.refresh()

    def render(self):
        if self.frame is None:
            return Text(" type a ticker, e.g. NVDA GP <Enter>", style=DIM)
        df, symbol, src = self.frame
        return render_candles(df, self.size.width, self.size.height, symbol, src)


class Clock(Static):
    def on_mount(self) -> None:
        self.set_interval(1, self.tick)
        self.tick()

    def tick(self) -> None:
        now = dt.datetime.now()
        utc = dt.datetime.now(dt.timezone.utc)
        self.update(f"{now:%a %d %b %Y %H:%M:%S}  UTC {utc:%H:%M}")


class AmberApp(App):
    TITLE = "AMBER"
    CSS_PATH = "amber.tcss"
    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("f1", "help", "Help"),
        Binding("f2", "cmd('WEI')", "WEI"),
        Binding("f3", "cmd('CRYPTO')", "Crypto"),
        Binding("f4", "cmd('ECO')", "Eco"),
        Binding("f5", "cmd('CB')", "CB"),
        Binding("escape", "focus_cmd", "Cmd", show=False),
        Binding("slash", "focus_cmd", "Cmd", show=False),
    ]

    def __init__(self, start: list[str] | None = None) -> None:
        super().__init__()
        self.start = start if start is not None else ["WEI", "SPY GP", "SPY N"]
        self.history: list[str] = []
        self.hist_pos = 0
        self.ticker = "SPY"

    # ------------------------------------------------------------------ UI
    def compose(self) -> ComposeResult:
        with Horizontal(id="topbar"):
            yield Static(" AMBER ", id="brand")
            yield Input(placeholder="NVDA GP <Enter>   ·   N  CF  BT  WEI  CRYPTO  ECO  CB  HELP",
                        id="cmd")
            yield Clock(id="clock")
        with Grid(id="panels"):
            markets = DataTable(id="markets", cursor_type="row", zebra_stripes=False)
            markets.border_title = "1) WORLD MARKETS"
            yield markets
            chart = ChartView(id="chart")
            chart.border_title = "2) CHART  GP"
            yield chart
            news = DataTable(id="news", cursor_type="row")
            news.border_title = "3) NEWS"
            yield news
            bt = Static(id="backtest")
            bt.border_title = "4) BACKTEST  rule vs buy & hold"
            yield bt
        yield Static(id="status")

    def on_mount(self) -> None:
        self.status("ready. F1 help · F2 WEI · F3 CRYPTO · F4 ECO · F5 CB · ctrl+q quit"
                    + ("  ·  DEMO DATA" if data.demo_forced() else ""))
        self.query_one("#backtest", Static).update(Text(
            " type  NVDA BT  to test a 50/200-day style crossover against buy & hold\n"
            " over 10 years: 0.1% fees + 0.1% slippage per fill, fills at the next bar's\n"
            " open, windows chosen on the first 70%, judged on the last 30%.", style=DIM))
        self.query_one("#cmd", Input).focus()
        for line in self.start:
            self.run_line(line, record=False)

    def status(self, msg: str, error: bool = False) -> None:
        self.query_one("#status", Static).update(
            Text(f" {msg}", style=f"bold {DOWN}" if error else AMBER))

    # ------------------------------------------------------------ commands
    @on(Input.Submitted, "#cmd")
    def submitted(self, event: Input.Submitted) -> None:
        line = event.value.strip()
        event.input.value = ""
        if line:
            self.run_line(line)

    def on_key(self, event) -> None:
        cmd = self.query_one("#cmd", Input)
        if not cmd.has_focus or not self.history:
            return
        if event.key == "up":
            self.hist_pos = max(0, self.hist_pos - 1)
        elif event.key == "down":
            self.hist_pos = min(len(self.history), self.hist_pos + 1)
        else:
            return
        cmd.value = self.history[self.hist_pos] if self.hist_pos < len(self.history) else ""
        cmd.cursor_position = len(cmd.value)
        event.stop()

    def action_cmd(self, line: str) -> None:
        self.run_line(line)

    def action_help(self) -> None:
        self.run_line("HELP")

    def action_focus_cmd(self) -> None:
        self.query_one("#cmd", Input).focus()

    def run_line(self, line: str, record: bool = True) -> None:
        if record:
            self.history.append(line)
            self.hist_pos = len(self.history)
        try:
            c = parse(line)
        except CommandError as e:
            self.status(str(e), error=True)
            return
        self.status(f"> {line.upper()}")
        if c.func == "QUIT":
            self.exit()
        elif c.func == "HELP":
            self.show_help()
        elif c.func in ("DEMO", "LIVE"):
            os.environ["AMBER_DEMO"] = "1" if c.func == "DEMO" else "0"
            self.status(f"{'generated DEMO' if c.func == 'DEMO' else 'live'} data from now on")
        elif c.func in ("WEI", "CRYPTO", "ECO", "CB"):
            self.load_table(c.func)
        elif c.func == "GP":
            self.ticker = c.ticker
            self.load_chart(c.ticker)
        elif c.func == "N":
            self.load_news(c.ticker)
        elif c.func == "CF":
            self.load_filings(c.ticker)
        elif c.func == "BT":
            fast, slow = (int(a) for a in c.args) if c.args else (None, None)
            self.load_backtest(c.ticker, fast, slow)

    def show_help(self) -> None:
        t = self.query_one("#news", DataTable)
        t.clear(columns=True)
        t.add_columns("COMMAND", "WHAT IT DOES")
        for k, v in HELP:
            t.add_row(Text(k, style=f"bold {AMBER}"), v)
        t.border_title = "3) HELP"
        t.border_subtitle = ""
        self._links = {}

    # ------------------------------------------------------------- workers
    def _busy(self, panel: str, on_: bool) -> None:
        self.query_one(panel).loading = on_

    @work(thread=True, exclusive=True, group="table")
    def load_table(self, func: str) -> None:
        self.call_from_thread(self._busy, "#markets", True)
        try:
            fn = {"WEI": data.world_markets, "CRYPTO": data.crypto,
                  "ECO": data.macro, "CB": data.central_banks}[func]
            df, src = fn()
        except Exception as e:  # pragma: no cover - defensive
            logging.exception("table")
            self.call_from_thread(self.status, f"{func}: {e}", True)
            return
        finally:
            self.call_from_thread(self._busy, "#markets", False)
        self.call_from_thread(self._fill_markets, func, df, src)

    def _fill_markets(self, func: str, df: pd.DataFrame, src: str) -> None:
        titles = {"WEI": "1) WORLD MARKETS  WEI", "CRYPTO": "1) CRYPTO  Binance",
                  "ECO": "1) MACRO  FRED", "CB": "1) CENTRAL BANKS  Fed · ECB · IMF"}
        t = self.query_one("#markets", DataTable)
        t.clear(columns=True)
        t.add_column("GRP", key="grp")
        t.add_column("NAME", key="name")
        t.add_column("LAST", key="last")
        t.add_column("CHG", key="chg")
        t.add_column("%CHG" if func in ("WEI", "CRYPTO") else "AS OF", key="pct")
        for _, r in df.iterrows():
            chg = r.get("change")
            try:
                up = float(chg) >= 0
            except (TypeError, ValueError):
                up = True
            colr = UP if up else DOWN
            if func in ("WEI", "CRYPTO"):
                last_col = Text(f"{_num(r.get('pct'))}%", style=f"bold {colr}")
            else:
                asof = r.get("asof")
                last_col = Text(f"{pd.Timestamp(asof):%Y-%m-%d}" if asof is not None and asof == asof else "-",
                                style=DIM)
            t.add_row(Text(str(r.get("region", "")), style=DIM),
                      Text(str(r.get("name", "")), style=AMBER),
                      Text(_num(r.get("last"), 4 if abs(float(r.get("last") or 0)) < 10 else 2),
                           style=f"bold {AMBER}", justify="right"),
                      Text(f"{float(chg):+,.2f}" if chg is not None and chg == chg else "-",
                           style=colr, justify="right"),
                      last_col,
                      key=str(r.get("symbol")))
        t.border_title = titles[func]
        t.border_subtitle = _src_style(src)
        self._markets_func = func

    @on(DataTable.RowSelected, "#markets")
    def market_selected(self, event: DataTable.RowSelected) -> None:
        sym = event.row_key.value
        if getattr(self, "_markets_func", "") in ("WEI", "CRYPTO") and sym:
            self.run_line(f"{sym} GP")

    @work(thread=True, exclusive=True, group="chart")
    def load_chart(self, ticker: str) -> None:
        self.call_from_thread(self._busy, "#chart", True)
        try:
            df, src = data.crypto_history(ticker, 2) if is_crypto(ticker) else data.history(ticker, 2)
        finally:
            self.call_from_thread(self._busy, "#chart", False)
        self.call_from_thread(self._set_chart, df, ticker, src)

    def _set_chart(self, df, ticker, src) -> None:
        c = self.query_one("#chart", ChartView)
        c.show(df, ticker, src)
        c.border_title = f"2) {ticker}  GP  daily · SMA50 · SMA200"
        c.border_subtitle = _src_style(src)
        if src == data.DEMO:
            self.status(f"{ticker}: live data unavailable, showing generated DEMO prices", error=True)

    @work(thread=True, exclusive=True, group="news")
    def load_news(self, ticker: str) -> None:
        self.call_from_thread(self._busy, "#news", True)
        try:
            df, src = data.news(ticker)
        finally:
            self.call_from_thread(self._busy, "#news", False)
        rows = [(r["date"], str(r.get("source") or ""), str(r.get("title") or ""), str(r.get("url") or ""))
                for _, r in df.iterrows()]
        self.call_from_thread(self._fill_list, f"3) {ticker}  NEWS", ("TIME", "SOURCE", "HEADLINE"), rows, src)

    @work(thread=True, exclusive=True, group="news")
    def load_filings(self, ticker: str) -> None:
        self.call_from_thread(self._busy, "#news", True)
        try:
            df, src = data.filings(ticker)
        finally:
            self.call_from_thread(self._busy, "#news", False)
        rows = [(r["date"], str(r.get("form") or ""), str(r.get("title") or ""), str(r.get("url") or ""))
                for _, r in df.iterrows()]
        self.call_from_thread(self._fill_list, f"3) {ticker}  CF  SEC EDGAR", ("DATE", "FORM", "DESCRIPTION"),
                              rows, src)

    def _fill_list(self, title, cols, rows, src) -> None:
        t = self.query_one("#news", DataTable)
        t.clear(columns=True)
        t.add_columns(*cols)
        self._links = {}
        for i, (when, a, b, url) in enumerate(rows):
            ts = pd.Timestamp(when) if when is not None and when == when else None
            if ts is None:
                stamp = "-"
            elif ts.tzinfo is not None:
                stamp = f"{ts.tz_convert(None):%d%b %H:%M}"
            else:
                stamp = f"{ts:%Y-%m-%d}"
            t.add_row(Text(stamp, style=DIM), Text(a[:14], style=f"bold {AMBER}"), b, key=str(i))
            self._links[str(i)] = url
        t.border_title = title
        t.border_subtitle = _src_style(src) + f"[{DIM}]  ⏎ open[/]"

    @on(DataTable.RowSelected, "#news")
    def news_selected(self, event: DataTable.RowSelected) -> None:
        url = getattr(self, "_links", {}).get(event.row_key.value)
        if url:
            self.open_url(url)

    @work(thread=True, exclusive=True, group="bt")
    def load_backtest(self, ticker: str, fast: int | None, slow: int | None) -> None:
        self.call_from_thread(self._busy, "#backtest", True)
        try:
            df, src = data.crypto_history(ticker, 10.5) if is_crypto(ticker) else data.history(ticker, 10.5)
            res = backtest.run(df, ticker, fast, slow)
        except Exception as e:
            logging.exception("backtest")
            self.call_from_thread(self.status, f"{ticker} BT: {e}", True)
            return
        finally:
            self.call_from_thread(self._busy, "#backtest", False)
        self.call_from_thread(self._show_backtest, res, src)

    def _show_backtest(self, r: backtest.Result, src: str) -> None:
        panel = self.query_one("#backtest", Static)
        w = max(panel.size.width - 4, 20)
        tbl = Table(box=None, pad_edge=False, expand=True, header_style=f"bold {AMBER}",
                    style=AMBER, padding=(0, 1))
        for h in ("", "", "RETURN", "CAGR", "SHARPE", "MAX DD", "TRADES", "WIN", "IN MKT"):
            tbl.add_column(h, justify="right" if h else "left", no_wrap=True)
        for label, part in (("FULL", r.full), ("IN-SAMPLE", r.insample), ("OUT-OF-SAMPLE", r.oos)):
            hl = f"bold black on {AMBER}" if label == "OUT-OF-SAMPLE" else f"bold {AMBER}"
            tbl.add_row(Text(label, style=hl), Text("rule", style=AMBER), *part["strategy"].row)
            tbl.add_row("", Text("b&h", style=DIM), *part["buyhold"].row, style=DIM)
        eq = r.equity
        lo, hi = float(eq.min().min()), float(eq.max().max())
        oos_s, oos_b = r.oos["strategy"], r.oos["buyhold"]
        beat = oos_s.cagr - oos_b.cagr
        verdict = Text()
        verdict.append(" OOS verdict: ", style=f"bold {AMBER}")
        if beat > 0:
            verdict.append(f"rule beat buy & hold by {beat * 100:.1f} pts CAGR", style=f"bold {UP}")
        else:
            verdict.append(f"rule lagged buy & hold by {-beat * 100:.1f} pts CAGR", style=f"bold {DOWN}")
        verdict.append(f"  (sharpe {oos_s.sharpe:.2f} vs {oos_b.sharpe:.2f})", style=DIM)
        head = Text()
        head.append(f" {r.symbol} ", style=f"bold black on {AMBER}")
        how = "fit on first 70%" if r.optimized else "your windows"
        head.append(f"  SMA {r.fast}/{r.slow} crossover ({how})", style=f"bold {AMBER}")
        head.append(f"  {r.start:%Y-%m-%d} │ OOS from {r.split:%Y-%m-%d} │ {r.end:%Y-%m-%d}", style=DIM)
        spark_w = max(w - 6, 10)
        curves = Text()
        curves.append(" rule ", style=AMBER)
        curves.append(backtest.sparkline(eq["strategy"], spark_w, lo, hi) + "\n", style=AMBER)
        curves.append(" b&h  ", style=DIM)
        curves.append(backtest.sparkline(eq["buyhold"], spark_w, lo, hi), style="#00bfff")
        foot = Text(f" fees {backtest.FEES:.1%} + slippage {backtest.SLIPPAGE:.1%} per fill · "
                    "signal at close, fill at next open", style=DIM)
        from rich.console import Group  # noqa: PLC0415
        panel.update(Group(head, tbl, verdict, curves, foot))
        panel.border_title = f"4) {r.symbol}  BT  rule vs buy & hold"
        panel.border_subtitle = _src_style(src)


def main() -> None:
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    AmberApp().run()


if __name__ == "__main__":
    main()
