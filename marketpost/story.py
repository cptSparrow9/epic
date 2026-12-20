"""Catchy but strictly factual wording, shared by the image and the caption.

Verbs scale with the size of the move (and the length of the period), so a
1% daily gain never "soars".
"""
from __future__ import annotations

from .market import DAY, Period, Quote


def verb(pct: float, period: Period = DAY) -> str:
    a = abs(pct) / period.scale
    if pct >= 0:
        return "soars" if a >= 8 else "jumps" if a >= 4 else "climbs" if a >= 1.5 else "edges up" if a >= 0.05 else "holds flat"
    return "plunges" if a >= 8 else "drops" if a >= 4 else "slips" if a >= 1.5 else "edges down"


def mood(quotes: list[Quote], period: Period = DAY) -> str:
    ups = sum(q.pct > 0 for q in quotes)
    downs = sum(q.pct < 0 for q in quotes)
    n = len(quotes)
    if ups == n:
        line = "as AI stocks rally"
    elif downs == n:
        line = "as AI stocks slide"
    elif ups > downs:
        line = "as most AI stocks climb"
    elif downs > ups:
        line = "as most AI stocks fall"
    else:
        line = "in a mixed stretch for AI stocks" if period is not DAY else "in a mixed day for AI stocks"
    return line if period is DAY else f"{period.phrase} {line}"


def leader(quotes: list[Quote]) -> Quote:
    """The biggest move of the period, up or down."""
    return max(quotes, key=lambda q: abs(q.pct))


def hook(quotes: list[Quote], period: Period = DAY) -> tuple[str, str, str]:
    """(subject and verb, the % figure, the mood line), e.g.
    ("Anthropic soars", "12.8%", "as AI stocks rally")."""
    q = leader(quotes)
    return f"{q.name} {verb(q.pct, period)}", f"{abs(q.pct):.1f}%", mood(quotes, period)


def tally(quotes: list[Quote]) -> tuple[int, int]:
    return sum(q.pct > 0 for q in quotes), sum(q.pct < 0 for q in quotes)


def date_range(quotes: list[Quote], period: Period) -> str:
    """'Dec 18' for a day, 'Dec 11 – 18' for a week or month."""
    end = max(q.as_of for q in quotes)
    if period is DAY:
        return end.strftime("%b %-d")
    start = min(q.since for q in quotes)
    if start.month == end.month:
        return f"{start.strftime('%b %-d')} – {end.day}"
    return f"{start.strftime('%b %-d')} – {end.strftime('%b %-d')}"
