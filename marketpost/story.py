"""Catchy but strictly factual wording, shared by the image and the caption.

Verbs scale with the size of the move, so a 1% gain never "soars".
"""
from __future__ import annotations

from .market import Quote


def verb(pct: float) -> str:
    a = abs(pct)
    if pct >= 0:
        return "soars" if a >= 8 else "jumps" if a >= 4 else "climbs" if a >= 1.5 else "edges up" if a >= 0.05 else "holds flat"
    return "plunges" if a >= 8 else "drops" if a >= 4 else "slips" if a >= 1.5 else "edges down"


def mood(quotes: list[Quote]) -> str:
    ups = sum(q.pct > 0 for q in quotes)
    downs = sum(q.pct < 0 for q in quotes)
    n = len(quotes)
    if ups == n:
        return "as AI stocks rally"
    if downs == n:
        return "as AI stocks slide"
    if ups > downs:
        return "as most AI stocks climb"
    if downs > ups:
        return "as most AI stocks fall"
    return "in a mixed day for AI stocks"


def leader(quotes: list[Quote]) -> Quote:
    """The biggest move of the day, up or down."""
    return max(quotes, key=lambda q: abs(q.pct))


def hook(quotes: list[Quote]) -> tuple[str, str, str]:
    """(subject and verb, the % figure, the mood line), e.g.
    ("Anthropic soars", "12.8%", "as AI stocks rally")."""
    q = leader(quotes)
    return f"{q.name} {verb(q.pct)}", f"{abs(q.pct):.1f}%", mood(quotes)


def tally(quotes: list[Quote]) -> tuple[int, int]:
    return sum(q.pct > 0 for q in quotes), sum(q.pct < 0 for q in quotes)
