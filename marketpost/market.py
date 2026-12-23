"""Prices for a theme's assets, from Yahoo Finance (free, no key)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import yfinance as yf

from .themes import Asset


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
H24 = Period("day", 24, "24H MOVES", "in 24 hours", 1.0)  # crypto: rolling 24 hours


@dataclass
class Quote:
    symbol: str
    name: str
    close: float
    prev_close: float  # price at the start of the period
    as_of: date        # date of the latest bar
    since: date        # date of the starting bar
    ticker: str = ""
    currency: str = ""   # "" = use the theme's currency
    sector: str = ""     # e.g. "Memory" (AI stocks)

    @property
    def label(self) -> str:
        """Name with sector, for display: "Micron · Memory"."""
        return f"{self.name} · {self.sector}" if self.sector else self.name

    @property
    def change(self) -> float:
        return self.close - self.prev_close

    @property
    def pct(self) -> float:
        return self.change / self.prev_close * 100


def fmt_price(value: float, currency: str = "$") -> str:
    """$452.15, $46,225.28, $0.7780, $0.04912."""
    if value >= 1:
        return f"{currency}{value:,.2f}"
    if value >= 0.01:
        return f"{currency}{value:.4f}"
    return f"{currency}{value:.6f}"


def _closes(df, symbol: str):
    try:
        return df[symbol]["Close"].dropna()
    except KeyError:
        return None


def fetch_quotes(assets: list[Asset], bars: int = 1) -> list[Quote]:
    """Daily closes: change over the last `bars` trading days."""
    df = yf.download([a.symbol for a in assets], period="3mo", interval="1d", group_by="ticker",
                     auto_adjust=False, progress=False, threads=True)
    quotes = []
    for a in assets:
        closes = _closes(df, a.symbol)
        if closes is None or len(closes) < 2:
            print(f"  ! no data for {a.symbol}")
            continue
        start = max(0, len(closes) - 1 - bars)  # newer listings use what they have
        quotes.append(Quote(a.symbol, a.name, float(closes.iloc[-1]), float(closes.iloc[start]),
                            closes.index[-1].date(), closes.index[start].date(), a.ticker, a.currency, a.sector))
    if not quotes:
        raise RuntimeError("No price data for any asset in the list.")
    return quotes


def fetch_24h(assets: list[Asset]) -> list[Quote]:
    """Crypto: latest hourly price versus the price 24 hours earlier."""
    df = yf.download([a.symbol for a in assets], period="5d", interval="1h", group_by="ticker",
                     auto_adjust=False, progress=False, threads=True)
    quotes = []
    for a in assets:
        closes = _closes(df, a.symbol)
        if closes is None or len(closes) < 25:
            print(f"  ! not enough hourly data for {a.symbol}")
            continue
        last_ts = closes.index[-1]
        earlier = closes[closes.index <= last_ts - timedelta(hours=24)]
        if earlier.empty:
            continue
        quotes.append(Quote(a.symbol, a.name, float(closes.iloc[-1]), float(earlier.iloc[-1]),
                            last_ts.date(), earlier.index[-1].date(), a.ticker, a.currency, a.sector))
    if not quotes:
        raise RuntimeError("No price data for any asset in the list.")
    return quotes


def biggest_moves(quotes: list[Quote], n: int) -> list[Quote]:
    """The n largest moves (up or down), shown from best to worst."""
    top = sorted(quotes, key=lambda q: abs(q.pct), reverse=True)[:n]
    return sorted(top, key=lambda q: q.pct, reverse=True)


def fetch_session(assets: list[Asset], now) -> list[Quote]:
    """Today's close from 5-minute bars (last bar before 4 pm ET) vs the previous close.
    Yahoo's daily bars can lag for hours after the close; the intraday bars don't.
    Returns [] if nothing traded today (a market holiday)."""
    from datetime import time as dtime
    from zoneinfo import ZoneInfo

    from .morning import _session_prices

    et = now.astimezone(ZoneInfo("America/New_York"))
    cutoff = min(et, et.replace(hour=15, minute=59, second=59))
    prices = _session_prices([a.symbol for a in assets], cutoff)
    quotes = []
    for a in assets:
        if a.symbol not in prices:
            continue
        last, prev, ts = prices[a.symbol]
        if ts.time() < dtime(9, 30):
            continue  # only pre-market trades so far: not a session close
        quotes.append(Quote(a.symbol, a.name, last, prev, ts.date(), ts.date(), a.ticker, a.currency, a.sector))
    return quotes
