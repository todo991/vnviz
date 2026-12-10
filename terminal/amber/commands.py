"""Command-line grammar: ``<TICKER> <FUNCTION> [args]`` or a bare function."""

from __future__ import annotations

from dataclasses import dataclass, field

GLOBAL_FUNCS = {"WEI", "CRYPTO", "ECO", "CB", "HELP", "DEMO", "LIVE", "Q", "QUIT"}
TICKER_FUNCS = {"GP", "N", "CN", "CF", "BT"}
NOISE = {"US", "EQUITY", "EQ", "INDEX", "CURNCY", "COMDTY", "<GO>", "GO"}

HELP = [
    ("NVDA GP", "daily candles with 50/200-day SMAs (also just NVDA)"),
    ("BTC/USDT GP", "crypto chart from Binance"),
    ("NVDA N", "company news"),
    ("NVDA CF", "SEC EDGAR filings"),
    ("NVDA BT", "SMA crossover vs buy & hold, 10y, windows fit in-sample"),
    ("NVDA BT 50 200", "same, with your own fast/slow windows"),
    ("WEI", "world equity indices, FX, rates, commodities"),
    ("CRYPTO", "Binance majors"),
    ("ECO", "FRED macro (needs FRED_API_KEY)"),
    ("CB", "central banks: Fed, ECB, IMF"),
    ("DEMO / LIVE", "switch to generated data / back to live data"),
    ("Q", "quit"),
]


@dataclass
class Command:
    func: str
    ticker: str | None = None
    args: list[str] = field(default_factory=list)


class CommandError(ValueError):
    pass


def parse(line: str) -> Command:
    words = [w for w in line.strip().upper().split() if w not in NOISE]
    if not words:
        raise CommandError("empty command")
    if len(words) == 1 and words[0] in GLOBAL_FUNCS:
        return Command("QUIT" if words[0] == "Q" else words[0])
    if words[0] in GLOBAL_FUNCS:
        raise CommandError(f"{words[0]} takes no arguments")
    ticker = words[0]
    if words[0] in TICKER_FUNCS and len(words) > 1:  # "GP NVDA" also works
        ticker, words = words[1], [words[1], words[0], *words[2:]]
    func = words[1] if len(words) > 1 else "GP"
    if func == "CN":
        func = "N"
    if func not in TICKER_FUNCS:
        raise CommandError(f"unknown function {func!r}; type HELP")
    args = words[2:]
    if func == "BT":
        if args and (len(args) != 2 or not all(a.isdigit() for a in args)):
            raise CommandError("usage: <TICKER> BT [fast slow], e.g. NVDA BT 50 200")
        if args and int(args[0]) >= int(args[1]):
            raise CommandError("fast window must be shorter than slow window")
    elif args:
        raise CommandError(f"{func} takes no arguments")
    return Command(func, ticker, args)


def is_crypto(ticker: str) -> bool:
    return "/" in ticker
