"""Write a short, factual caption. No predictions, no buy or sell advice."""
from __future__ import annotations

from datetime import date

from . import config
from .market import Quote
from .news import Headline


def _line(q: Quote) -> str:
    if abs(q.pct) < 0.005:
        return f"{q.name} ({q.symbol}): flat at ${q.close:,.2f}"
    word = "up" if q.change > 0 else "down"
    return f"{q.name} ({q.symbol}): {word} {abs(q.pct):.2f}% to ${q.close:,.2f}"


def build(quotes: list[Quote], tracked: int, headline: Headline | None, day: date) -> str:
    parts = [f"AI stocks at the close, {day.strftime('%A, %B %-d, %Y')}", ""]
    if len(quotes) < tracked:
        parts += [f"The {len(quotes)} biggest moves today among the {tracked} AI stocks we follow:", ""]
    parts += [_line(q) for q in quotes]
    if headline:
        parts += ["", f"In the news: {headline.title} ({headline.source})"]
    parts += [
        "",
        "Closing prices from Yahoo Finance. This post is for information only and is not investment advice.",
        "",
        config.HASHTAGS,
    ]
    return "\n".join(parts)[:2200]  # Instagram's caption limit
