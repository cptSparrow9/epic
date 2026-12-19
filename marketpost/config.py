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


BRAND_NAME = env("BRAND_NAME", "Market Close")
BRAND_HANDLE = env("BRAND_HANDLE", "")
HASHTAGS = env(
    "HASHTAGS",
    "#stockmarket #SP500 #TSX #investing #markets #wallstreet #baystreet #finance",
)

# Index symbols on Yahoo Finance.
INDICES = [
    {"key": "spx", "name": "S&P 500", "symbol": "^GSPC", "color": "#338ced"},
    {"key": "tsx", "name": "TSX", "symbol": "^GSPTSE", "color": "#e76624"},
]

# Free RSS feeds for headlines: (source name, url).
DEFAULT_FEEDS = [
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
    ("The Globe and Mail", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/"),
    ("CBC News", "https://www.cbc.ca/webfeed/rss/rss-business"),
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
