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
    price = fmt_price(q.close, q.currency or theme.currency)
    sector = f" ({q.sector})" if q.sector else ""
    if abs(q.pct) < 0.005:
        return f"⚪ {q.name} ${q.ticker}{sector}: flat at {price}"
    sign = "+" if q.pct > 0 else "−"
    return f"{_emoji(q, period, theme)} {q.name} ${q.ticker}{sector}: {sign}{abs(q.pct):.2f}% to {price}"


def hashtags(quotes: list[Quote], theme: Theme = AI, assets: list[Asset] | None = None) -> str:
    """3-5 hashtags: the theme's 2 fixed tags plus the 3 biggest movers' tags."""
    by_symbol = {a.symbol: a for a in (assets or theme.assets)}
    tags = themes.hashtags(theme).split()
    for q in sorted(quotes, key=lambda x: abs(x.pct), reverse=True)[:3]:
        a = by_symbol.get(q.symbol) or Asset(q.symbol, q.name)
        tags.append(a.hashtag)
    seen, out = set(), []
    for tag in tags:
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return " ".join(out[:5])


def build(quotes: list[Quote], universe: list[Quote], headline: Headline | None, day: date,
          period: Period = DAY, theme: Theme = AI, assets: list[Asset] | None = None) -> str:
    """quotes: the (up to 5) shown; universe: everything tracked."""
    h = story.hook(quotes, period, theme, universe)
    tracked = len(universe)
    if h.quiet:
        icon = "📊"
    else:
        icon = "🚀" if h.pct > 0 and story.big_move(h.pct, period, theme, 4) else "📈" if h.pct >= 0 else "📉"

    # The first line is what people see in the feed, so it carries the hook.
    parts = [f"{icon} {h.caption_line()}", ""]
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
        f"💬 {story.question(quotes, period, theme, h)}",
        "🔔 Follow for the morning brief and the closing wraps: AI stocks, banks and crypto.",
        "",
        f"{source}. For information only, not investment advice.",
        "",
        hashtags(quotes, theme, assets),
    ]
    return "\n".join(parts)[:2200]  # Instagram's caption limit
