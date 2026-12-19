"""Pick the day's top market headline from free RSS feeds."""
from __future__ import annotations

import calendar
import html
import re
import time
from dataclasses import dataclass

import feedparser
import requests

from . import config

# Words that suggest a story is about the overall market.
MARKET_WORDS = {
    "s&p": 4, "s&p 500": 5, "tsx": 5, "stocks": 3, "stock market": 4, "wall street": 4,
    "bay street": 4, "dow": 3, "dow jones": 4, "stock": 2, "equities": 3, "nasdaq": 3, "markets": 2, "index": 1, "fed": 2,
    "rates": 1, "inflation": 2, "earnings": 1, "bank of canada": 3, "treasury": 1,
    "oil": 1, "close": 1, "rally": 2, "slide": 2, "selloff": 2, "sell-off": 2,
}

# Skip headlines that read like advice or clickbait, so the post never
# looks like a buy or sell recommendation.
BLOCK_PATTERNS = [
    r"\bbuy\b", r"\bsell\b", r"should you", r"best stocks?", r"top \d+ stocks",
    r"\bpicks?\b", r"\?$", r"millionaire", r"retire", r"sponsored", r"podcast", r"live updates?",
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


def _score(title: str) -> float:
    t = title.lower()
    if any(re.search(p, t) for p in BLOCK_PATTERNS):
        return -1
    return sum(w for word, w in MARKET_WORDS.items()
               if re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", t))


def fetch_headlines(max_age_hours: float = 24) -> list[Headline]:
    now = time.time()
    found: list[Headline] = []
    for source, url in config.feeds():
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
            if not title or not parsed:
                continue
            published = calendar.timegm(parsed)
            if now - published > max_age_hours * 3600:
                continue
            found.append(Headline(title, source, entry.get("link", ""), published, _score(title)))
    return found


def top_headline() -> Headline | None:
    items = [h for h in fetch_headlines() if h.score > 0 and 20 <= len(h.title) <= 140]
    if not items:
        return None
    # Highest market relevance first, then most recent.
    items.sort(key=lambda h: (h.score, h.published), reverse=True)
    return items[0]
