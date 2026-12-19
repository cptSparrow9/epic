"""Closing figures for the indices, from Yahoo Finance (free, no key)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import yfinance as yf

from . import config


@dataclass
class IndexClose:
    key: str
    name: str
    symbol: str
    color: str
    close: float
    prev_close: float
    as_of: date  # date of the latest daily bar
    history: list = field(default_factory=list)  # [(date, close)], about 1 month

    @property
    def change(self) -> float:
        return self.close - self.prev_close

    @property
    def pct(self) -> float:
        return self.change / self.prev_close * 100


def fetch_index(spec: dict) -> IndexClose:
    df = yf.Ticker(spec["symbol"]).history(period="2mo", interval="1d", auto_adjust=False)
    df = df.dropna(subset=["Close"])
    if len(df) < 2:
        raise RuntimeError(f"Not enough price data for {spec['name']} ({spec['symbol']})")
    closes = [(ts.date(), float(c)) for ts, c in df["Close"].items()]
    return IndexClose(
        key=spec["key"],
        name=spec["name"],
        symbol=spec["symbol"],
        color=spec["color"],
        close=closes[-1][1],
        prev_close=closes[-2][1],
        as_of=closes[-1][0],
        history=closes[-22:],  # about one month of trading days
    )


def fetch_all() -> list[IndexClose]:
    return [fetch_index(spec) for spec in config.INDICES]
