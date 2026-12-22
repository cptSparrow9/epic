"""Catchy but strictly factual wording, shared by the image, the Reel and the caption.

- Verbs scale with the size of the move, the period, and how much the theme
  usually moves (crypto swings more than banks), so a 1% gain never "soars".
- On quiet days (no big mover) the hook leads with the pattern instead:
  "5 of 6 bank stocks slip", with the average move as the big number.
- Dead-quiet days are skipped altogether (see too_quiet).
- Questions are about the post's story, never advice.
"""
from __future__ import annotations

from dataclasses import dataclass

from .market import DAY, Period, Quote
from .themes import AI, Theme

QUIET = 1.0        # biggest move below this (x period and theme scale) = quiet-day hook
SKIP = 0.35        # biggest move below this = not worth a post


def _unit(period: Period, theme: Theme) -> float:
    return period.scale * theme.scale


def verb(pct: float, period: Period = DAY, theme: Theme = AI) -> str:
    a = abs(pct) / _unit(period, theme)
    if pct >= 0:
        return "soars" if a >= 8 else "jumps" if a >= 4 else "climbs" if a >= 1.5 else "edges up" if a >= 0.05 else "holds flat"
    return "plunges" if a >= 8 else "drops" if a >= 4 else "slips" if a >= 1.5 else "edges down"


def big_move(pct: float, period: Period, theme: Theme, level: float = 8) -> bool:
    return abs(pct) >= level * _unit(period, theme)


def leader(quotes: list[Quote]) -> Quote:
    """The biggest move of the period, up or down."""
    return max(quotes, key=lambda q: abs(q.pct))


def tally(quotes: list[Quote]) -> tuple[int, int]:
    return sum(q.pct > 0 for q in quotes), sum(q.pct < 0 for q in quotes)


def too_quiet(quotes: list[Quote], period: Period, theme: Theme) -> bool:
    """True if even the biggest move is tiny: skip the post rather than say nothing."""
    return abs(leader(quotes).pct) < SKIP * _unit(period, theme)


def mood(quotes: list[Quote], period: Period = DAY, theme: Theme = AI) -> str:
    ups, downs = tally(quotes)
    n = len(quotes)
    p = theme.plural
    if ups == n:
        line = f"as {p} rally"
    elif downs == n:
        line = f"as {p} slide"
    elif ups > downs:
        line = f"as most {p} climb"
    elif downs > ups:
        line = f"as most {p} fall"
    else:
        line = f"in a mixed day for {p}" if period.key == "day" else f"in a mixed stretch for {p}"
    return line if period is DAY else f"{period.phrase} {line}"


@dataclass
class Hook:
    subject: str      # line 1, e.g. "Anthropic soars" or "5 of 6 bank stocks slip"
    figure: str       # the big number, e.g. "12.8%"
    pct: float        # signed value behind the figure (arrow and colour)
    mood: str         # line 3, e.g. "as AI stocks rally" or "average move · biggest: BMO −0.5%"
    quiet: bool
    biggest: str = ""  # quiet days: e.g. "BMO −0.5%"

    def caption_line(self) -> str:
        sign = "+" if self.pct >= 0 else "−"
        if self.quiet:
            return f"{self.subject}, average {sign}{self.figure} (biggest: {self.biggest})"
        return f"{self.subject} {sign}{self.figure} {self.mood}"


def hook(quotes: list[Quote], period: Period = DAY, theme: Theme = AI,
         universe: list[Quote] | None = None) -> Hook:
    """quotes: the ones shown; universe: everything tracked (for "4 of 6" counts)."""
    q = leader(quotes)
    if abs(q.pct) >= QUIET * _unit(period, theme):
        return Hook(f"{q.name} {verb(q.pct, period, theme)}", f"{abs(q.pct):.1f}%", q.pct,
                    mood(quotes, period, theme), False)

    # Quiet day: lead with the pattern across everything tracked.
    pool = universe or quotes
    n = len(pool)
    ups, downs = tally(pool)
    p = theme.plural
    rise, fall = ("rise", "fall") if period.key == "day" else ("rose", "fell")
    if ups == n:
        subject = f"All {n} {p} {rise}"
    elif downs == n:
        subject = f"All {n} {p} {fall}"
    elif ups > downs:
        subject = f"{ups} of {n} {p} {rise}"
    elif downs > ups:
        subject = f"{downs} of {n} {p} {fall}"
    else:
        subject = f"{p[:1].upper() + p[1:]} split"
    if period is not DAY:
        subject += f" {period.phrase}"
    avg = sum(x.pct for x in pool) / n
    sign = "+" if q.pct >= 0 else "−"
    biggest = f"{q.name} {sign}{abs(q.pct):.1f}%"
    return Hook(subject, f"{abs(avg):.2f}%", avg, f"average move · biggest: {biggest}", True, biggest)


def question(quotes: list[Quote], period: Period, theme: Theme, h: Hook) -> str:
    """A comment prompt about this post's story (never advice)."""
    q = leader(quotes)
    when = {"day": "today", "week": "this week", "month": "this month"}[period.key]
    if theme.crypto:
        when = "in 24 hours"
    if h.quiet:
        return f"A quiet stretch for {theme.plural}. What would make you pay attention?"
    ups, downs = tally(quotes)
    if ups and downs:
        best = max(quotes, key=lambda x: x.pct)
        worst = min(quotes, key=lambda x: x.pct)
        return f"{best.name} up, {worst.name} down {when}. Which move surprised you more?"
    if q.pct >= 0:
        return f"Did you see {q.name}'s {abs(q.pct):.1f}% move {when} coming?"
    return f"What do you think is behind {q.name}'s {abs(q.pct):.1f}% drop {when}?"


def date_range(quotes: list[Quote], period: Period) -> str:
    """'Dec 18' for a day, 'Dec 11 – 18' for a week or month."""
    end = max(q.as_of for q in quotes)
    if period.key == "day":
        return end.strftime("%b %-d")
    start = min(q.since for q in quotes)
    if start.month == end.month:
        return f"{start.strftime('%b %-d')} – {end.day}"
    return f"{start.strftime('%b %-d')} – {end.strftime('%b %-d')}"
