# AMBER: a market terminal in your shell

Black screen, amber text, a command line on top and four panels: world markets,
chart, news and backtests. It's built on [OpenBB](https://github.com/OpenBB-finance/OpenBB)
for data and [Textual](https://github.com/Textualize/textual) for the UI. The same
app runs in a terminal and in a browser.

![screenshot](docs/screenshot.png)

*The screenshot uses generated demo data (marked `src:DEMO` in red).*

## Install and run

```bash
cd terminal
pip install -r requirements.txt
python -m amber                        # in the terminal
textual serve "python -m amber"        # in the browser, at http://localhost:8000
AMBER_DEMO=1 python -m amber           # generated data, no network needed
```

The first live command takes about 30 seconds while OpenBB builds its command
tree. Commands after that are fast. Errors are logged to `~/.amber.log`.

## Commands

Type a command and press Enter. ↑/↓ go through your history, Esc or `/` puts the
cursor back on the command line, and F1–F5 are shortcuts.

| Command | Panel | What it does |
|---|---|---|
| `NVDA GP` (or just `NVDA`) | Chart | Daily candles with the 50- and 200-day SMAs |
| `BTC/USDT GP` | Chart | Crypto daily candles from Binance |
| `NVDA N` | News | Company news. Enter opens the article |
| `NVDA CF` | News | SEC EDGAR filings. Enter opens the filing |
| `NVDA BT` | Backtest | SMA crossover vs buy & hold over 10 years, windows fitted in-sample |
| `NVDA BT 50 200` | Backtest | The same test with your own fast/slow windows |
| `WEI` (F2) | Markets | World indices, VIX, US 10Y, FX, gold, crude. Enter charts the selected row |
| `CRYPTO` (F3) | Markets | Binance majors |
| `ECO` (F4) | Markets | FRED macro: Fed funds, CPI, unemployment, 2Y/10Y, GDP, M2 |
| `CB` (F5) | Markets | Fed EFFR/SOFR, ECB €STR, IMF CPI y/y |
| `DEMO` / `LIVE` | – | Switch to generated data, or back to live data |
| `HELP` (F1), `Q` | – | Show help, or quit |

Bloomberg-style input also works: `NVDA US Equity GP <GO>` is read as `NVDA GP`.

## Backtests

`amber/backtest.py` uses vectorbt. It's set up so the numbers aren't flattering
by accident:

- **Next-bar fills.** The signal is computed on the close of day *t* and filled at the open of day *t+1*.
- **Costs on every fill.** Each fill pays 0.1% in fees and 0.1% in slippage. Buy & hold pays them too.
- **Out-of-sample check.** The last 30% of the data is held out. With no windows given, the fast/slow
  pair is chosen by in-sample Sharpe from a small grid (10/20/50/100 × 100/150/200/250).
  The **OUT-OF-SAMPLE** row and the verdict line under it are the numbers to trust.

The tests check each of these: no lookahead, the optimizer sees only in-sample data,
costs reduce returns, and flat prices lose exactly one entry cost.

## Data (all free)

| Data | Source | Key |
|---|---|---|
| Stocks, indices, FX, futures, news | Yahoo Finance via OpenBB (`yfinance`) | none |
| Macro | FRED via OpenBB | free: set `FRED_API_KEY` ([get one](https://fred.stlouisfed.org/docs/api/api_key.html)) |
| Filings | SEC EDGAR via OpenBB | none |
| Crypto | Binance via ccxt | none (Binance blocks some regions, including the US) |
| Central banks | Federal Reserve, ECB, IMF via OpenBB | none |

If a live source fails, the panel falls back to generated data and shows
`src:DEMO` in red, so it can't be mistaken for real prices.

## Tests

```bash
cd terminal && python -m pytest -q
```

The tests run offline (`AMBER_DEMO=1` is set in `tests/conftest.py`).
