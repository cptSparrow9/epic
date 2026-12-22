"""Pick the day's top headline for a theme from free RSS feeds."""
from __future__ import annotations

import calendar
import html
import re
import time
from dataclasses import dataclass

import feedparser
import requests

from .themes import AI, Theme

# Words that suggest a market-moving story, for every theme; each theme adds its own.
MARKET_WORDS = {
    "stock": 2, "stocks": 2, "shares": 2, "market cap": 3, "earnings": 2, "revenue": 1,
    "profit": 1, "ipo": 2, "valuation": 1, "price": 1, "prices": 1,
    "soars": 2, "jumps": 2, "surges": 2, "rallies": 2, "falls": 2, "slides": 2, "tumbles": 2,
    "sinks": 2, "plunges": 2, "record": 1,
}

# Skip headlines that read like advice or clickbait, so the post never
# looks like a buy or sell recommendation.
BLOCK_PATTERNS = [
    r"\bbuy\b", r"\bsell\b", r"should you", r"best stocks?", r"top \d+ stocks",
    r"\bpicks?\b", r"\?$", r"millionaire", r"retire", r"sponsored", r"podcast", r"live updates?",
    r"\bdeals?\b", r"\bsale\b", r"\bcoupon",
]

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; marketpost/1.0)"}


@dataclass
class Headline:
    title: str
    source: str
    link: str
    published: float  # unix time
    score: float = 0.0


def _clean(text: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    # Drop live-blog labels like "Stock Market News, Dec. 18, 2026: ..."
    text = re.sub(r"^(stock market (news|today)|markets? (today|live|wrap))[^:]{0,30}:\s*", "", text, flags=re.I)
    return text[:1].upper() + text[1:]


def _has(word: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text) is not None


def _score(title: str, companies: list[str], theme: Theme = AI) -> float:
    t = title.lower()
    if any(re.search(p, t) for p in BLOCK_PATTERNS):
        return -1
    words = {**MARKET_WORDS, **theme.topic_words}
    score = sum(w for word, w in words.items() if _has(word, t))
    # Strong bonus for naming a stock that is in today's post.
    score += sum(6 for c in companies if _has(c.lower(), t))
    return score


def fetch_headlines(feeds, max_age_hours: float = 24) -> list[Headline]:
    now = time.time()
    found: list[Headline] = []
    seen = set()
    for source, url in feeds:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
        except Exception as exc:  # one bad feed should not stop the post
            print(f"  ! could not read {source} feed: {exc}")
            continue
        for entry in feed.entries:
            title = _clean(entry.get("title", ""))
            parsed = entry.get("published_parsed") or entry.get("updated_parsed")
            if not title or not parsed or title in seen:
                continue
            published = calendar.timegm(parsed)
            if now - published > max_age_hours * 3600:
                continue
            seen.add(title)
            found.append(Headline(title, source, entry.get("link", ""), published))
    return found


def top_headline(companies: list[str], theme: Theme = AI) -> Headline | None:
    """companies: names of the assets shown, to favour stories about them."""
    items = []
    found = fetch_headlines(theme.feeds)
    if len(found) < 10:  # quiet news day (weekends): look back two days
        found = fetch_headlines(theme.feeds, max_age_hours=48)
    for h in found:
        h.score = _score(h.title, companies, theme)
        if h.score > 0 and 20 <= len(h.title) <= 140:
            items.append(h)
    if not items:
        return None
    items.sort(key=lambda h: (h.score, h.published), reverse=True)
    return items[0]


def top_headlines(companies: list[str], theme: Theme = AI, n: int = 3,
                  max_age_hours: float = 16) -> list[Headline]:
    """The n best distinct headlines (for the morning brief: overnight and early news)."""
    found = fetch_headlines(theme.feeds, max_age_hours=max_age_hours)
    items = []
    for h in found:
        h.score = _score(h.title, companies, theme)
        if h.score > 0 and 20 <= len(h.title) <= 140:
            items.append(h)
    items.sort(key=lambda h: (h.score, h.published), reverse=True)
    picked, seen_words = [], []
    for h in items:
        words = set(re.findall(r"[a-z]{4,}", h.title.lower()))
        if any(len(words & w) >= 3 for w in seen_words):
            continue  # same story from another outlet
        picked.append(h)
        seen_words.append(words)
        if len(picked) == n:
            break
    return picked
