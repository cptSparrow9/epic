"""Write a short, factual caption. No predictions, no buy or sell advice."""
from __future__ import annotations

from datetime import date

from . import config
from .market import IndexClose
from .news import Headline


def _line(ix: IndexClose, day: date) -> str:
    if ix.as_of != day:
        return f"{ix.name}: closed today (last close {ix.close:,.2f})"
    if abs(ix.pct) < 0.005:
        return f"{ix.name}: closed flat at {ix.close:,.2f}"
    word = "up" if ix.change > 0 else "down"
    return f"{ix.name}: closed {word} {abs(ix.pct):.2f}% at {ix.close:,.2f} ({ix.change:+,.2f} points)"


def build(indices: list[IndexClose], headline: Headline | None, day: date) -> str:
    parts = [f"Markets at the close, {day.strftime('%A, %B %-d, %Y')}", ""]
    parts += [_line(ix, day) for ix in indices]
    if headline:
        parts += ["", f"In the news: {headline.title} ({headline.source})"]
    parts += [
        "",
        "Closing levels from Yahoo Finance. This post is for information only and is not investment advice.",
        "",
        config.HASHTAGS,
    ]
    caption = "\n".join(parts)
    return caption[:2200]  # Instagram's caption limit
