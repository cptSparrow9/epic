"""Settings, read from environment variables (and a local .env file if present)."""
from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Toronto")
ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Load KEY=VALUE lines from .env without overriding real env vars."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key, value)


_load_dotenv()


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


BRAND_NAME = env("BRAND_NAME", "AI Stocks")  # the image adds "· DAILY CLOSE" etc.
BRAND_HANDLE = env("BRAND_HANDLE", "")
# A few fixed hashtags; each post also gets one per stock shown (see COMPANY_TAGS).
HASHTAGS = env("HASHTAGS", "#AIstocks #stockmarket #techstocks")

# Hashtags people actually search for each company.
COMPANY_TAGS = {
    "NVDA": "#nvidia", "MSFT": "#microsoft", "GOOGL": "#google", "GOOG": "#google",
    "META": "#meta", "AMZN": "#amazon", "AMD": "#amd", "AVGO": "#broadcom",
    "TSM": "#tsmc", "ORCL": "#oracle", "PLTR": "#palantir", "ARM": "#armholdings",
    "ANT": "#anthropic",
}


def company_tag(symbol: str, name: str) -> str:
    return COMPANY_TAGS.get(symbol) or "#" + "".join(ch for ch in name.lower() if ch.isalnum())

# AI-related stocks to follow (Yahoo Finance symbols) and their display names.
DEFAULT_WATCHLIST = {
    "NVDA": "NVIDIA",
    "MSFT": "Microsoft",
    "GOOGL": "Alphabet",
    "META": "Meta Platforms",
    "AMZN": "Amazon",
    "AMD": "AMD",
    "AVGO": "Broadcom",
    "TSM": "TSMC",
    "ORCL": "Oracle",
    "PLTR": "Palantir",
    "ARM": "Arm Holdings",
    "ANT": "Anthropic",
}

# Show at most this many stocks (the biggest moves of the day).
MAX_STOCKS = max(1, min(5, int(env("MAX_STOCKS", "5"))))


def watchlist() -> dict[str, str]:
    """WATCHLIST can override the list: 'NVDA,AMD,MSFT' or 'NVDA:NVIDIA,AMD:AMD'."""
    raw = env("WATCHLIST")
    if not raw:
        return dict(DEFAULT_WATCHLIST)
    out = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        symbol, _, name = part.partition(":")
        symbol = symbol.strip().upper()
        out[symbol] = name.strip() or DEFAULT_WATCHLIST.get(symbol, symbol)
    return out or dict(DEFAULT_WATCHLIST)


# Free RSS feeds for tech and AI headlines: (source name, url).
DEFAULT_FEEDS = [
    ("CNBC", "https://www.cnbc.com/id/19854910/device/rss/rss.html"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSWSJD"),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
]


def feeds() -> list[tuple[str, str]]:
    """NEWS_FEEDS can override the list: 'Name|url;Name|url'."""
    raw = env("NEWS_FEEDS")
    if not raw:
        return DEFAULT_FEEDS
    out = []
    for part in raw.split(";"):
        if "|" in part:
            name, url = part.split("|", 1)
            out.append((name.strip(), url.strip()))
    return out or DEFAULT_FEEDS
