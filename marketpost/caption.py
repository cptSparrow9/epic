"""Write a catchy but factual caption. No predictions, no buy or sell advice."""
from __future__ import annotations

from datetime import date

from . import config, story
from .market import DAY, Period, Quote
from .news import Headline


def _emoji(q: Quote, period: Period) -> str:
    big = 8 * period.scale
    lead_icon = "🚀" if q.pct >= big else "🔻" if q.pct <= -big else ""
    dot = "🟢" if q.pct > 0 else "🔴" if q.pct < 0 else "⚪"
    return lead_icon or dot


def _line(q: Quote, period: Period) -> str:
    if abs(q.pct) < 0.005:
        return f"⚪ {q.name} ${q.symbol}: flat at ${q.close:,.2f}"
    sign = "+" if q.pct > 0 else "−"
    return f"{_emoji(q, period)} {q.name} ${q.symbol}: {sign}{abs(q.pct):.2f}% to ${q.close:,.2f}"


def hashtags(quotes: list[Quote]) -> str:
    """The fixed tags plus one per stock shown, without duplicates (Instagram allows 30)."""
    tags = config.HASHTAGS.split() + [config.company_tag(q.symbol, q.name) for q in quotes]
    seen, out = set(), []
    for tag in tags:
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return " ".join(out[:30])


def build(quotes: list[Quote], tracked: int, headline: Headline | None, day: date,
          period: Period = DAY) -> str:
    subject, figure, mood_line = story.hook(quotes, period)
    lead = story.leader(quotes)
    icon = "🚀" if lead.pct >= 4 * period.scale else "📈" if lead.pct >= 0 else "📉"
    sign = "+" if lead.pct >= 0 else "−"

    # The first line is what people see in the feed, so it carries the hook.
    parts = [f"{icon} {subject} {sign}{figure} {mood_line}", ""]
    when = story.date_range(quotes, period)
    label = {"day": "Today's", "week": "This week's", "month": "The past month's"}[period.key]
    if period is not DAY:
        parts += [f"📅 {period.tag.capitalize()}: markets are closed today, so here's the bigger picture.", ""]
    if len(quotes) < tracked:
        parts += [f"{label} {len(quotes)} biggest AI-stock moves ({when}):"]
    else:
        parts += [f"AI stocks, {period.phrase} ({when}):"]
    parts += [_line(q, period) for q in quotes]
    if headline:
        parts += ["", f"📰 In the news: {headline.title} ({headline.source})"]
    parts += [
        "",
        "💬 Which move surprised you most? Tell us in the comments.",
        "🔔 Follow for the AI-stock wrap every day.",
        "",
        "Closing prices from Yahoo Finance. For information only, not investment advice.",
        "",
        hashtags(quotes),
    ]
    return "\n".join(parts)[:2200]  # Instagram's caption limit
