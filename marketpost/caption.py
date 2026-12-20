"""Write a catchy but factual caption. No predictions, no buy or sell advice."""
from __future__ import annotations

from datetime import date

from . import story, themes
from .market import DAY, Period, Quote, fmt_price
from .news import Headline
from .themes import AI, Asset, Theme


def _emoji(q: Quote, period: Period, theme: Theme) -> str:
    if story.big_move(q.pct, period, theme):
        return "🚀" if q.pct > 0 else "🔻"
    return "🟢" if q.pct > 0 else "🔴" if q.pct < 0 else "⚪"


def _line(q: Quote, period: Period, theme: Theme) -> str:
    price = fmt_price(q.close, theme.currency)
    if abs(q.pct) < 0.005:
        return f"⚪ {q.name} ${q.ticker}: flat at {price}"
    sign = "+" if q.pct > 0 else "−"
    return f"{_emoji(q, period, theme)} {q.name} ${q.ticker}: {sign}{abs(q.pct):.2f}% to {price}"


def hashtags(quotes: list[Quote], theme: Theme = AI, assets: list[Asset] | None = None) -> str:
    """The theme's fixed tags plus one per asset shown, without duplicates (Instagram allows 30)."""
    by_symbol = {a.symbol: a for a in (assets or theme.assets)}
    tags = themes.hashtags(theme).split()
    for q in quotes:
        a = by_symbol.get(q.symbol) or Asset(q.symbol, q.name)
        tags.append(a.hashtag)
    seen, out = set(), []
    for tag in tags:
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return " ".join(out[:30])


def build(quotes: list[Quote], tracked: int, headline: Headline | None, day: date,
          period: Period = DAY, theme: Theme = AI, assets: list[Asset] | None = None) -> str:
    subject, figure, mood_line = story.hook(quotes, period, theme)
    lead = story.leader(quotes)
    icon = "🚀" if story.big_move(lead.pct, period, theme, 4) and lead.pct > 0 else "📈" if lead.pct >= 0 else "📉"
    sign = "+" if lead.pct >= 0 else "−"

    # The first line is what people see in the feed, so it carries the hook.
    parts = [f"{icon} {subject} {sign}{figure} {mood_line}", ""]
    when = story.date_range(quotes, period)
    if period.key != "day":
        parts += [f"📅 {period.tag.capitalize()}: markets are closed today, so here's the bigger picture.", ""]
    if theme.crypto:
        label = "The"
        when = f"last 24 hours, to {day.strftime('%b %-d')}"
    else:
        label = {"day": "Today's", "week": "This week's", "month": "The past month's"}[period.key]
    if len(quotes) < tracked:
        parts += [f"{label} {len(quotes)} biggest {theme.adj} moves ({when}):"]
    else:
        parts += [f"{theme.plural[:1].upper() + theme.plural[1:]}, {period.phrase} ({when}):"]
    parts += [_line(q, period, theme) for q in quotes]
    if headline:
        parts += ["", f"📰 In the news: {headline.title} ({headline.source})"]
    source = "Prices from Yahoo Finance" if theme.crypto else "Closing prices from Yahoo Finance"
    parts += [
        "",
        "💬 Which move surprised you most? Tell us in the comments.",
        "🔔 Follow for daily AI-stock, bank and crypto wraps.",
        "",
        f"{source}. For information only, not investment advice.",
        "",
        hashtags(quotes, theme, assets),
    ]
    return "\n".join(parts)[:2200]  # Instagram's caption limit
