"""Breaking posts: a big intraday move in a stock or coin we follow, plus the news
around it, confirmed by at least two outlets.

Rules (all must hold):
  - the move today is big for that kind of asset (MOVE x theme scale: 5% AI stocks,
    3.75% banks, 7.5% crypto over 24 h), measured from the previous close;
  - at least 2 different outlets published about the company in the last 18 hours,
    and the headline we show comes from a trusted outlet;
  - at most MAX_PER_DAY breaking posts a day, and one per company per day;
  - market hours only (9:45 am-4:30 pm): after that the evening wraps cover the day.

It states facts side by side (the move, the headlines, the sources) and never
claims the news caused the move.
"""
from __future__ import annotations

import calendar
import json
import re
import textwrap
import time as _time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import feedparser
import requests
from PIL import Image, ImageDraw, ImageFilter

from . import config, image, market, news
from .image import DOWN, TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .market import Period, Quote, fmt_price
from .reel import CW, H, PAD, W, F, _arrow, _background, _fit, _sound, _spaced, a, encode, prog
from .themes import AI, BANKS, BREAKING, CRYPTO, Asset, Theme

ET = ZoneInfo("America/New_York")
MOVE = 5.0          # % move (x theme scale) that counts as big
MAX_PER_DAY = 2
MIN_OUTLETS = 2
NOW_PERIOD = Period("day", 0, "BREAKING", "today", 1.0)

# Outlets whose headline we're willing to show (domain endings).
TRUSTED = (
    "reuters.com", "bloomberg.com", "cnbc.com", "wsj.com", "ft.com", "apnews.com", "marketwatch.com",
    "barrons.com", "finance.yahoo.com", "yahoo.com", "investors.com", "theglobeandmail.com",
    "financialpost.com", "cbc.ca", "bnnbloomberg.ca", "techcrunch.com", "theverge.com",
    "coindesk.com", "cointelegraph.com", "decrypt.co", "theblock.co", "forbes.com", "fortune.com",
    "businessinsider.com", "axios.com", "nytimes.com", "washingtonpost.com", "economist.com",
)
NAMES = {
    "reuters.com": "Reuters", "bloomberg.com": "Bloomberg", "cnbc.com": "CNBC", "wsj.com": "WSJ",
    "ft.com": "Financial Times", "apnews.com": "AP", "marketwatch.com": "MarketWatch", "barrons.com": "Barron's",
    "yahoo.com": "Yahoo Finance", "investors.com": "Investor's Business Daily",
    "theglobeandmail.com": "The Globe and Mail", "financialpost.com": "Financial Post", "cbc.ca": "CBC News",
    "bnnbloomberg.ca": "BNN Bloomberg", "techcrunch.com": "TechCrunch", "theverge.com": "The Verge",
    "coindesk.com": "CoinDesk", "cointelegraph.com": "Cointelegraph", "decrypt.co": "Decrypt",
    "theblock.co": "The Block", "forbes.com": "Forbes", "fortune.com": "Fortune",
    "businessinsider.com": "Business Insider", "axios.com": "Axios", "247wallst.com": "24/7 Wall St.",
    "stocktwits.com": "Stocktwits", "tikr.com": "TIKR", "seekingalpha.com": "Seeking Alpha",
    "fool.com": "The Motley Fool", "benzinga.com": "Benzinga", "tradingview.com": "TradingView",
    "thestreet.com": "TheStreet", "beincrypto.com": "BeInCrypto", "investing.com": "Investing.com",
    "zacks.com": "Zacks", "insidermonkey.com": "Insider Monkey", "gurufocus.com": "GuruFocus",
}
# Words that make a headline "news" rather than commentary.
NEWS_WORDS = (
    "deal", "agreement", "contract", "acquire", "acquires", "acquisition", "merger", "buyout", "takeover",
    "earnings", "results", "guidance", "forecast", "revenue", "downgrade", "downgrades", "upgrade",
    "upgrades", "lawsuit", "probe", "investigation", "ban", "export", "tariff", "sanctions", "bankruptcy",
    "ceo", "resigns", "layoffs", "recall", "hack", "breach", "ipo", "offering", "dividend", "approval",
    "approves", "fda", "sec", "partnership", "signs", "wins", "launches", "halt", "outage", "fine",
)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; marketpost/1.0)"}


@dataclass
class Item:
    title: str
    domain: str
    link: str
    published: float

    @property
    def source(self) -> str:
        for k, v in NAMES.items():
            if self.domain == k or self.domain.endswith("." + k):
                return v
        return self.domain.removeprefix("www.")

    @property
    def trusted(self) -> bool:
        return any(self.domain == t or self.domain.endswith("." + t) for t in TRUSTED)


@dataclass
class Story:
    asset: Asset
    theme: Theme
    quote: Quote
    as_of: datetime
    items: list            # headlines about the company, best first
    outlets: list          # distinct outlet names

    @property
    def lead(self) -> Item:
        return self.items[0]


# ---------- detection ----------

def _domain(link: str) -> str:
    return urlparse(link).netloc.lower().removeprefix("www.")


def _ticker_news(symbol: str, names: tuple, hours: float = 18) -> list[Item]:
    url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={symbol}&region=US&lang=en-US"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except Exception as exc:
        print(f"  ! news for {symbol}: {exc}")
        return []
    now = _time.time()
    out = []
    for e in feed.entries:
        title = news._clean(e.get("title", ""))
        parsed = e.get("published_parsed") or e.get("updated_parsed")
        if not title or not parsed:
            continue
        ts = calendar.timegm(parsed)
        if now - ts > hours * 3600:
            continue
        low = title.lower()
        if any(re.search(p, low) for p in news.BLOCK_PATTERNS):
            continue  # advice, clickbait, questions
        if not any(news._has(n.lower(), low) for n in names):
            continue  # must be about this company
        out.append(Item(title, _domain(e.get("link", "")), e.get("link", ""), ts))
    return out


def _rank(items: list[Item], names: tuple = ()) -> list[Item]:
    """Trusted outlets first, then headlines that are *about* the company (name near the
    start, not a passing mention), then real news words, then the most recent."""
    def about(it: Item) -> bool:
        low = it.title.lower()
        positions = [low.find(n.lower()) for n in names if n.lower() in low]
        return bool(positions) and min(positions) <= 20

    def score(it: Item):
        low = it.title.lower()
        return (it.trusted and about(it), about(it), it.trusted,
                sum(news._has(w, low) for w in NEWS_WORDS), it.published)
    return sorted(items, key=score, reverse=True)


def _moves(now: datetime) -> list[tuple]:
    """(asset, theme, quote, as_of) for every followed asset with a fresh price today."""
    from .morning import _session_prices  # intraday price vs previous close

    out = []
    stock_assets = [(x, AI) for x in AI.assets] + [(x, BANKS) for x in BANKS.assets]
    prices = _session_prices([x.symbol for x, _ in stock_assets], now)
    for x, th in stock_assets:
        if x.symbol in prices:
            last, prev, ts = prices[x.symbol]
            q = Quote(x.symbol, x.name, last, prev, ts.date(), ts.date(), x.ticker, x.currency)
            out.append((x, th, q, ts))
    try:
        for q in market.fetch_24h(list(CRYPTO.assets)):
            x = next(c for c in CRYPTO.assets if c.symbol == q.symbol)
            out.append((x, CRYPTO, q, now))
    except RuntimeError:
        pass
    return out


def find(now: datetime | None = None, existing: str = "") -> Story | None:
    """The biggest qualifying story right now, or None."""
    now = (now or datetime.now(ET)).astimezone(ET)
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    done_today = [line for line in existing.splitlines()
                  if line.startswith(f"posts/{today}-breaking-") and line.endswith(".done")]
    if len(done_today) >= MAX_PER_DAY:
        print(f"Already {len(done_today)} breaking posts today.")
        return None
    posted = {line.split("-breaking-")[1].split("-")[0] for line in done_today}

    candidates = []
    for x, th, q, ts in _moves(now):
        if not th.crypto and ts.date() != now.date():
            continue  # no trading today
        if abs(q.pct) >= MOVE * th.scale and x.ticker not in posted:
            candidates.append((abs(q.pct) / th.scale, x, th, q, ts))
    candidates.sort(key=lambda c: c[0], reverse=True)
    print("Big movers: " + (", ".join(f"{c[1].ticker} {c[3].pct:+.1f}%" for c in candidates) or "none"))

    for _, x, th, q, ts in candidates:
        items = _rank(_ticker_news(x.symbol, x.news_names), x.news_names)
        outlets = sorted({it.source for it in items})
        lead = items[0] if items else None
        lead_ok = bool(lead) and lead.trusted and any(
            0 <= lead.title.lower().find(n.lower()) <= 20 for n in x.news_names)
        print(f"  {x.ticker}: {len(items)} headlines from {len(outlets)} outlets; trusted lead: {lead_ok}")
        if len(outlets) >= MIN_OUTLETS and lead_ok:
            return Story(x, th, q, ts if not th.crypto else now, items, outlets)
    return None


# ---------- the Reel ----------

class BreakingScene:
    def __init__(self, st: Story):
        self.st = st
        self.color = UP if st.quote.pct >= 0 else DOWN
        self.bg = _background(self.color)

    def frame(self, t: float) -> Image.Image:
        st = self.st
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)

        # Header: on screen from the first frame.
        f = F("Bold", 24)
        label = f"BREAKING · {st.asset.ticker}"
        lw = sum(d.textlength(ch, font=f) + 3 for ch in label) - 3
        x0, y0 = PAD, 190
        d.rounded_rectangle((x0, y0, x0 + lw + 76, y0 + 56), radius=28, fill=(*DOWN, 60), outline=(*DOWN, 200), width=2)
        blink = 1.0 if int(t * 2) % 2 == 0 else 0.35   # pulsing "live" dot
        d.ellipse((x0 + 24, y0 + 20, x0 + 40, y0 + 36), fill=a(DOWN, blink))
        _spaced(d, (x0 + 54, y0 + 14), label, f, a(TEXT, 1), 3)
        when = st.as_of.strftime("%b %-d · %-I:%M %p ET").upper()
        df = F("SemiBold", 24)
        d.text((W - PAD - d.textlength(when, font=df), y0 + 15), when, font=df, fill=a(TEXT_2, 1))

        # Hook: company and the move.
        f1, size1 = _fit(d, st.asset.name, "Black", 110, CW)
        d.text((PAD, 320), st.asset.name, font=f1, fill=a(TEXT, 1))
        y = 320 + size1 * 1.12
        pop = 1 + 0.08 * (1 - prog(t, 0.0, 0.35))
        aw = _arrow(d, PAD + 6, y + 92, 78, st.quote.pct >= 0, a(self.color, 1))
        d.text((PAD + aw + 30, y - 6 - 80 * (pop - 1)), f"{abs(st.quote.pct):.1f}%", font=F("Black", int(176 * pop)),
               fill=a(self.color, 1))
        y += 214
        span = "in 24 hours" if st.theme.crypto else "today"
        price = fmt_price(st.quote.close, st.quote.currency or st.theme.currency)
        d.text((PAD, y), f"{span} · {price}", font=F("SemiBold", 42), fill=a(TEXT_2, 1))
        y += 100

        # Headlines.
        p1 = prog(t, 0.6, 0.45)
        _spaced(d, (PAD, y), "IN THE NEWS", F("Bold", 22), a(VIOLET, p1), 3)
        y += 42
        lead = st.lead
        for line in textwrap.wrap(lead.title, width=30)[:4]:
            d.text((PAD, y + 14 * (1 - p1)), line, font=F("Bold", 50), fill=a(TEXT, p1))
            y += 62
        d.text((PAD, y + 6), lead.source.upper(), font=F("SemiBold", 22), fill=a(TEXT_3, p1))
        y += 56
        second = next((it for it in st.items[1:] if it.source != lead.source), None)
        if second:
            p2 = prog(t, 1.6, 0.45)
            for line in textwrap.wrap(second.title, width=44)[:3]:
                d.text((PAD, y), line, font=F("Bold", 34), fill=a(TEXT_2, p2))
                y += 44
            d.text((PAD, y + 4), second.source.upper(), font=F("SemiBold", 20), fill=a(TEXT_3, p2))
            y += 48
        others = [o for o in st.outlets if o not in (lead.source, second.source if second else "")]
        if others:
            p3 = prog(t, 2.4, 0.45)
            d.text((PAD, y + 10), "Also reported by: " + ", ".join(others[:4]), font=F("Medium", 22),
                   fill=a(TEXT_3, p3))
            y += 50
        d.text((PAD, y + 16), "Prices: Yahoo Finance · Not financial advice", font=F("Medium", 20),
               fill=a(TEXT_3, prog(t, 2.4, 0.45)))

        img = Image.alpha_composite(self.bg, layer)
        if t >= 6.6:
            img = self._outro(img, t)
        return img.convert("RGB")

    def _outro(self, img, t):
        p = prog(t, 6.6, 0.45)
        img = img.filter(ImageFilter.GaussianBlur(22 * p))
        img = Image.alpha_composite(img, Image.new("RGBA", (W, H), (8, 10, 24, int(205 * p))))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pt = prog(t, 6.85, 0.5)
        cy = 720 + 30 * (1 - pt)

        def centered(text, f, y, fill):
            d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)

        centered("Follow", F("Black", 120), cy, a(TEXT, pt))
        if config.BRAND_HANDLE:
            hf, _ = _fit(d, config.BRAND_HANDLE, "ExtraBold", 72, CW)
            centered(config.BRAND_HANDLE, hf, cy + 150, a(self.color, pt))
            centered("for breaking market news", F("SemiBold", 40), cy + 250, a(TEXT_2, pt))
        else:
            centered("for breaking market news", F("SemiBold", 44), cy + 160, a(TEXT_2, pt))
        return Image.alpha_composite(img, layer)


# ---------- caption and build ----------

def build_caption(st: Story) -> str:
    q, lead = st.quote, st.lead
    sign = "+" if q.pct >= 0 else "−"
    span = "in the last 24 hours" if st.theme.crypto else f"today (as of {st.as_of:%-I:%M %p} ET)"
    price = fmt_price(q.close, q.currency or st.theme.currency)
    parts = [f"🚨 Breaking: {lead.title} ({lead.source})", "",
             f"{'📈' if q.pct >= 0 else '📉'} {st.asset.name} ${st.asset.ticker}: {sign}{abs(q.pct):.2f}% {span}, at {price}"]
    second = next((it for it in st.items[1:] if it.source != lead.source), None)
    if second:
        parts += ["", f"📰 Also: {second.title} ({second.source})"]
    parts += ["", "Reported by: " + ", ".join(st.outlets[:6]),
              "", f"💬 What's your take on the {st.asset.name} news?",
              "🔔 Follow for breaking market news, the morning brief and the closing wraps.",
              "", "Headlines from the outlets named above; prices from Yahoo Finance. "
                  "For information only, not investment advice.",
              "", f"#breakingnews #stockmarket {st.asset.hashtag}"]
    return "\n".join(parts)[:2200]


def build(out: Path, now: datetime | None = None, existing: str = "", no_reel: bool = False) -> dict | None:
    now = (now or datetime.now(ET)).astimezone(ET)
    st = find(now, existing)
    if not st:
        print("No breaking story right now.")
        return None
    print(f"Breaking: {st.asset.ticker} {st.quote.pct:+.2f}% · {st.lead.source}: {st.lead.title}")
    out.mkdir(parents=True, exist_ok=True)
    scene = BreakingScene(st)
    if not no_reel:
        print("Rendering the Reel video…")
        encode(scene.frame, out / "reel.mp4", lambda wav: _sound(wav, 2, True, row_start=0.6, row_gap=1.0,
                                                                    headline_t=2.4, outro_t=6.6))
    # Story: the full card plus a pointer to the Reel.
    img = scene.frame(5.0).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    text = f"More on {config.BRAND_HANDLE}" if config.BRAND_HANDLE else "More on our profile"
    f = F("Bold", 34)
    w = d.textlength(text, font=f) + 96
    x0 = (W - w) / 2
    d.rounded_rectangle((x0, 1700, x0 + w, 1784), radius=42, fill=(*scene.color, 235))
    d.text((x0 + 48, 1721), text, font=f, fill=(8, 10, 24, 255))
    Image.alpha_composite(img, layer).convert("RGB").save(out / "story.jpg", "JPEG", quality=92)
    # Square image, used only if the Reel fails.
    headline = news.Headline(st.lead.title, st.lead.source, st.lead.link, st.lead.published)
    image.render([st.quote], [st.quote], headline, now.date(), out / "post.jpg", NOW_PERIOD, BREAKING)
    text = build_caption(st)
    (out / "caption.txt").write_text(text)
    local = now.astimezone(config.TZ)
    meta = {"theme": "breaking", "date": local.date().isoformat(),
            "stamp": f"{local.date().isoformat()}-breaking-{st.asset.ticker}-{local:%H%M}",
            "ticker": st.asset.ticker, "pct": round(st.quote.pct, 3),
            "headlines": [{"title": i.title, "source": i.source, "link": i.link} for i in st.items[:5]]}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out}\n\n{text}")
    return meta
