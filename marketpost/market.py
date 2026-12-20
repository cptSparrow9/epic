"""Closes for the AI watchlist, from Yahoo Finance (free, no key)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import yfinance as yf


@dataclass(frozen=True)
class Period:
    key: str          # "day", "week" or "month"
    bars: int         # trading days to look back
    tag: str          # label on the image
    phrase: str       # used in text: "today", "this week", "over the past month"
    scale: float      # how much bigger a move must be for the same verb


DAY = Period("day", 1, "DAILY CLOSE", "today", 1.0)
WEEK = Period("week", 5, "WEEK IN REVIEW", "this week", 2.0)
MONTH = Period("month", 21, "MONTH IN REVIEW", "over the past month", 3.0)


@dataclass
class Quote:
    symbol: str
    name: str
    close: float
    prev_close: float  # close at the start of the period
    as_of: date        # date of the latest daily bar
    since: date        # date of the starting bar

    @property
    def change(self) -> float:
        return self.close - self.prev_close

    @property
    def pct(self) -> float:
        return self.change / self.prev_close * 100


def fetch_quotes(watchlist: dict[str, str], bars: int = 1) -> list[Quote]:
    symbols = list(watchlist)
    df = yf.download(symbols, period="3mo", interval="1d", group_by="ticker",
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
        start = max(0, len(closes) - 1 - bars)  # newer listings use what they have
        quotes.append(Quote(sym, watchlist[sym], float(closes.iloc[-1]), float(closes.iloc[start]),
                            closes.index[-1].date(), closes.index[start].date()))
    if not quotes:
        raise RuntimeError("No price data for any stock in the watchlist.")
    return quotes


def biggest_moves(quotes: list[Quote], n: int) -> list[Quote]:
    """The n largest moves (up or down), shown from best to worst."""
    top = sorted(quotes, key=lambda q: abs(q.pct), reverse=True)[:n]
    return sorted(top, key=lambda q: q.pct, reverse=True)
