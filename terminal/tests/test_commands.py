import pytest

from amber.commands import Command, CommandError, parse


@pytest.mark.parametrize("line,expected", [
    ("NVDA GP", Command("GP", "NVDA")),
    ("nvda gp", Command("GP", "NVDA")),
    ("NVDA", Command("GP", "NVDA")),
    ("NVDA US Equity GP <GO>", Command("GP", "NVDA")),
    ("GP NVDA", Command("GP", "NVDA")),
    ("BTC/USDT GP", Command("GP", "BTC/USDT")),
    ("AAPL CN", Command("N", "AAPL")),
    ("AAPL CF", Command("CF", "AAPL")),
    ("SPY BT", Command("BT", "SPY", [])),
    ("SPY BT 50 200", Command("BT", "SPY", ["50", "200"])),
    ("wei", Command("WEI")),
    ("Q", Command("QUIT")),
])
def test_parse(line, expected):
    assert parse(line) == expected


@pytest.mark.parametrize("line", ["", "NVDA XYZ", "SPY BT 200 50", "SPY BT 50", "WEI NVDA", "NVDA GP 5"])
def test_parse_errors(line):
    with pytest.raises(CommandError):
        parse(line)
