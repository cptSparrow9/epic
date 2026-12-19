"""Daily closes for the AI watchlist, from Yahoo Finance (free, no key)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import yfinance as yf

from . import config


@dataclass
class Quote:
    symbol: str
    name: str
    close: float
    prev_close: float
    as_of: date  # date of the latest daily bar

    @property
    def change(self) -> float:
        return self.close - self.prev_close

    @property
    def pct(self) -> float:
        return self.change / self.prev_close * 100


def fetch_quotes(watchlist: dict[str, str]) -> list[Quote]:
    symbols = list(watchlist)
    df = yf.download(symbols, period="1mo", interval="1d", group_by="ticker",
                     auto_adjust=False, progress=False, threads=True)
    quotes = []
    for sym in symbols:
        try:
            closes = df[sym]["Close"].dropna()
        except KeyError:
            print(f"  ! no data for {sym}")
            continue
        if len(closes) < 2:
            print(f"  ! not enough data for {sym}")
            continue
        quotes.append(Quote(sym, watchlist[sym], float(closes.iloc[-1]), float(closes.iloc[-2]),
                            closes.index[-1].date()))
    if not quotes:
        raise RuntimeError("No price data for any stock in the watchlist.")
    return quotes


def biggest_moves(quotes: list[Quote], n: int) -> list[Quote]:
    """The n largest moves (up or down), shown from best to worst."""
    top = sorted(quotes, key=lambda q: abs(q.pct), reverse=True)[:n]
    return sorted(top, key=lambda q: q.pct, reverse=True)
