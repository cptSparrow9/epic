"""Breaking posts: a big intraday move in a stock or coin we follow, plus the news
around it, confirmed by at least two outlets.

Rules (all must hold):
  - the move today is big for that kind of asset (MOVE x theme scale: 5% AI stocks,
    3.75% banks, 7.5% crypto over 24 h), measured from the previous close;
  - at least 2 different outlets published about the company in the last 18 hours,
    and the headline we show comes from a trusted outlet;
  - at most MAX_PER_DAY breaking posts a day, and one per company per day;
  - 10:00 am-4:30 pm only (not the noisy first 30 minutes; after that the evening wraps
    cover the day), at least 2 hours between breaking posts, 3+ outlets for stock stories,
    and no opinion, tips, automated reports or press releases as the lead.

It states facts side by side (the move, the headlines, the sources) and never
claims the news caused the move.
"""
from __future__ import annotations

import calendar
import json
import re
import time as _time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import feedparser
import requests
from PIL import Image, ImageDraw, ImageFilter

from . import brand, config, image, market, news
from .image import DOWN, TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .market import Period, Quote, fmt_price
from .reel import CW, H, PAD, W, F, _arrow, _background, _fit, _sound, _spaced, a, encode, prog
from .themes import AI, BANKS, BREAKING, CRYPTO, Asset, Theme

ET = ZoneInfo("America/New_York")
MOVE = 5.0          # % move (x theme scale) that counts as big
MAX_PER_DAY = 3     # stock and macro stories together
MIN_OUTLETS = 2          # macro and "watch" posts
MIN_OUTLETS_STOCK = 3    # stock moves: stricter, the feeds carry a lot of filler
GAP_HOURS = 2            # at least this long between breaking posts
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
        if news.is_filler(title, _domain(e.get("link", ""))):
            continue  # opinion, tips, automated reports, press releases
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
            q = Quote(x.symbol, x.name, last, prev, ts.date(), ts.date(), x.ticker, x.currency, x.sector)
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
        if len(outlets) >= MIN_OUTLETS_STOCK and lead_ok:
            return Story(x, th, q, ts if not th.crypto else now, items, outlets)
    return None


# ---------- the Reel ----------

def _wrap(d, text: str, font, width: float, max_lines: int) -> list[str]:
    """Wrap by measured width (not characters), so text never runs off the edge."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if d.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" ,.;:") + "…"
    return lines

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

        # Hook: company and the move, with its logo card on the right.
        from . import brand
        chip = brand.logo_chip(st.asset.ticker, 230, 130, 22)
        f1, size1 = _fit(d, st.asset.name, "Black", 110, CW - (250 if chip is not None else 0))
        d.text((PAD, 320), st.asset.name, font=f1, fill=a(TEXT, 1))
        if chip is not None:
            layer.alpha_composite(chip, (W - PAD - 230, 300))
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
        for line in _wrap(d, lead.title, F("Bold", 50), CW, 4):
            d.text((PAD, y + 14 * (1 - p1)), line, font=F("Bold", 50), fill=a(TEXT, p1))
            y += 62
        d.text((PAD, y + 6), lead.source.upper(), font=F("SemiBold", 22), fill=a(TEXT_3, p1))
        y += 56
        second = next((it for it in st.items[1:] if it.source != lead.source), None)
        if second:
            p2 = prog(t, 1.6, 0.45)
            for line in _wrap(d, second.title, F("Bold", 34), CW, 3):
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
    """Post at most one breaking story per run: macro news first (Fed, Bank of Canada,
    tariffs), then a big stock move during market hours."""
    now = (now or datetime.now(ET)).astimezone(ET)
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    n_today = sum(line.startswith(f"posts/{today}-breaking-") and line.endswith(".done")
                  for line in existing.splitlines())
    if n_today >= MAX_PER_DAY:
        print(f"Already {n_today} breaking posts today.")
        return None
    local_now = now.astimezone(config.TZ)
    for line in existing.splitlines():
        if line.startswith(f"posts/{today}-breaking-") and line.endswith(".done"):
            hhmm = line[: -len(".done")].rsplit("-", 1)[1][:4]
            last = local_now.replace(hour=int(hhmm[:2]), minute=int(hhmm[2:]), second=0)
            if (local_now - last).total_seconds() < GAP_HOURS * 3600:
                print(f"Last breaking post was at {hhmm[:2]}:{hhmm[2:]}; waiting {GAP_HOURS} hours between them.")
                return None

    print("Checking macro news…")
    ms = find_macro(now, existing)
    if ms:
        print(f"Breaking ({ms.label}): {ms.lead.source}: {ms.lead.title}")
        from . import voice
        scene = MacroScene(ms, person=brand.named_person(ms.lead.title))
        return _write_outputs(out, scene, build_macro_caption(ms, scene.badge), ms.key, now,
                              {"topic": ms.key, "headlines": [{"title": i.title, "source": i.source, "link": i.link}
                                                              for i in ms.items[:5]]}, no_reel,
                              voice_script=voice.script_for_headline("Breaking news", ms.lead.title))

    print("Checking war and geopolitics news…")
    gs = find_geo(now, existing)
    if gs:
        from . import voice
        print(f"Breaking ({gs.label}): {gs.lead.source}: {gs.lead.title}")
        scene = MacroScene(gs, pill=f"BREAKING · {gs.label.upper()}", tiles_title="MARKETS NOW",
                           person=brand.named_person(gs.lead.title))
        return _write_outputs(out, scene, build_macro_caption(gs, scene.badge), gs.key, now,
                              {"topic": gs.key, "headlines": [{"title": i.title, "source": i.source, "link": i.link}
                                                              for i in gs.items[:5]]}, no_reel,
                              voice_script=voice.script_for_headline("Breaking news", gs.lead.title))

    local = now.astimezone(config.TZ)
    minute = local.hour * 60 + local.minute
    if not (10 * 60 <= minute < 16 * 60 + 30):
        print("Stock breaking news runs 10:00 am-4:30 pm (skipping the noisy first 30 minutes).")
        return None
    st = find(now, existing)
    if not st:
        print("No breaking story right now.")
        return None
    print(f"Breaking: {st.asset.ticker} {st.quote.pct:+.2f}% · {st.lead.source}: {st.lead.title}")
    meta = _write_outputs(out, BreakingScene(st), build_caption(st), st.asset.ticker, now,
                          {"ticker": st.asset.ticker, "pct": round(st.quote.pct, 3),
                           "headlines": [{"title": i.title, "source": i.source, "link": i.link} for i in st.items[:5]]},
                          no_reel, square=False,
                          voice_script=__import__("marketpost.voice", fromlist=["x"]).script_for_headline(
                              "Breaking", st.lead.title,
                              f"{st.asset.name} is {'up' if st.quote.pct >= 0 else 'down'} "
                              f"{abs(st.quote.pct):.1f} percent {'in 24 hours' if st.theme.crypto else 'today'}."))
    headline = news.Headline(st.lead.title, st.lead.source, st.lead.link, st.lead.published)
    image.render([st.quote], [st.quote], headline, now.date(), out / "post.jpg", NOW_PERIOD, BREAKING)
    return meta


# ======================================================================
# Macro breaking news: central-bank rate decisions and tariffs
# ======================================================================

MACRO_FEEDS = (
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("CNBC", "https://www.cnbc.com/id/10000664/device/rss/rss.html"),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
    ("The Globe and Mail", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/"),
    ("Financial Post", "https://financialpost.com/feed"),
    ("CBC News", "https://www.cbc.ca/webfeed/rss/rss-business"),
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SPY&region=US&lang=en-US"),
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5ETNX&region=US&lang=en-US"),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews"),
    ("CNBC", "https://www.cnbc.com/id/100727362/device/rss/rss.html"),        # CNBC world
    ("CNBC", "https://www.cnbc.com/id/10000113/device/rss/rss.html"),         # CNBC politics
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=CL%3DF&region=US&lang=en-US"),
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=LMT&region=US&lang=en-US"),
)
MACRO_TOPICS = {
    # key: (label on the post, patterns that name the topic, needs rate words, hashtags)
    "FED": ("Fed", (r"\bfed\b", r"federal reserve", r"\bfomc\b", r"\bpowell\b"), True, "#fed #interestrates"),
    "BOC": ("Bank of Canada", (r"bank of canada", r"\bmacklem\b"), True, "#bankofcanada #interestrates"),
    "TARIFFS": ("Tariffs", (r"\btariffs?\b",), False, "#tariffs #trade"),
}
RATE_WORDS = r"\b(rates?|interest|basis points?|bps|cut|cuts|hike|hikes|holds?|decision)\b"
ACTION_WORDS = (r"\b(cuts?|lowers|raises|hikes?|holds|keeps|leaves|pauses|announces|imposes|slaps|signs|lifts|"
                r"suspends|delays|unveils|approves|decision|votes|retaliat\w*|expands|ends|takes effect)\b")
NOT_NEWS = (r"\b(could|may|might|would|expected|expects|likely|preview|ahead of|what to watch|what to expect|"
            r"how|why|will the|odds|bets?|traders see|week ahead)\b")
# For rate decisions: someone *talking about* rates is not the central bank deciding.
OPINION = r"\b(says?|said|wants?|urges?|calls? for|demands?|pressures?|slams?|blasts?|criticizes?)\b"


def _macro_items(hours: float = 3) -> list[Item]:
    now = _time.time()
    out, seen = [], set()
    for _, url in MACRO_FEEDS:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
        except Exception as exc:
            print(f"  ! macro feed: {exc}")
            continue
        for e in feed.entries:
            title = news._clean(e.get("title", ""))
            parsed = e.get("published_parsed") or e.get("updated_parsed")
            if not title or not parsed or title in seen:
                continue
            ts = calendar.timegm(parsed)
            if now - ts > hours * 3600:
                continue
            seen.add(title)
            out.append(Item(title, _domain(e.get("link", "")), e.get("link", ""), ts))
    return out


DECISION = {
    # words that state the actual decision, best first
    "rates": (r"\b(cuts?|lowers|raises|hikes?)\b.{0,25}\brates?\b", r"\b(holds|keeps|leaves)\b.{0,25}\brates?\b",
              r"\b(quarter|half)[- ]point\b", r"\bbasis points?\b", r"\d(\.\d+)?%"),
    "tariffs": (r"\b(imposes|slaps|announces|raises|hikes|lifts|suspends|delays|ends)\b.{0,30}\btariffs?\b",
                r"\btariffs?\b.{0,20}\b(take effect|takes effect)\b", r"\d+%"),
}


def _decision_score(title: str, key: str) -> int:
    low = title.lower()
    pats = DECISION["tariffs" if key == "TARIFFS" else "rates"]
    return sum(bool(re.search(p, low)) for p in pats)


@dataclass
class MacroStory:
    key: str
    label: str
    hashtags: str
    items: list
    outlets: list
    as_of: datetime
    tiles: list            # [(label, value text, signed number for colour)]

    @property
    def lead(self) -> Item:
        return self.items[0]


def _market_tiles(now: datetime) -> list:
    from .morning import _session_prices

    tiles = []
    fut = _session_prices(["ES=F", "NQ=F"], now, intraday_close=True)
    for sym, label in (("ES=F", "S&P 500 futures"), ("NQ=F", "Nasdaq 100 futures")):
        if sym in fut:
            last, prev, _ = fut[sym]
            pct = (last / prev - 1) * 100
            tiles.append((label, f"{abs(pct):.2f}%", pct))
    if not tiles:   # futures closed (holiday): show the indexes' last close instead
        try:
            idx = [Asset("^GSPC", "S&P 500"), Asset("^IXIC", "Nasdaq")]
            for q in market.fetch_quotes(idx, 1):
                tiles.append((f"{q.name} · {q.as_of:%b %-d} close", f"{abs(q.pct):.2f}%", q.pct))
        except RuntimeError:
            pass
    tnx = _session_prices(["^TNX"], now)
    if "^TNX" in tnx:
        last, prev, _ = tnx["^TNX"]
        bps = (last - prev) * 100
        change = "flat" if abs(bps) < 0.5 else f"{'+' if bps >= 0 else '−'}{abs(bps):.0f} bps"
        tiles.append(("10-year yield", f"{last:.2f}% ({change})", bps))
    return tiles


def find_macro(now: datetime, existing: str) -> MacroStory | None:
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    posted = {line.split("-breaking-")[1].split("-")[0] for line in existing.splitlines()
              if line.startswith(f"posts/{today}-breaking-") and line.endswith(".done")}
    items = _macro_items()
    for key, (label, patterns, needs_rate, tags) in MACRO_TOPICS.items():
        if key in posted:
            continue
        hits = []
        for it in items:
            low = it.title.lower()
            if not any(re.search(p, low) for p in patterns):
                continue
            if needs_rate and not re.search(RATE_WORDS, low):
                continue
            if needs_rate and re.search(OPINION, low):
                continue   # "Trump says the Fed should cut" is an opinion, not a Fed decision
            if not re.search(ACTION_WORDS, low) or re.search(NOT_NEWS, low):
                continue
            if any(re.search(p, low) for p in news.BLOCK_PATTERNS):
                continue
            hits.append(it)
        hits.sort(key=lambda it: (it.trusted, _decision_score(it.title, key), it.published), reverse=True)
        outlets = sorted({it.source for it in hits})
        print(f"  {label}: {len(hits)} headlines from {len(outlets)} outlets")
        if len(outlets) >= MIN_OUTLETS and hits and hits[0].trusted:
            return MacroStory(key, label, tags, hits, outlets, now, _market_tiles(now))
    return None


class MacroScene:
    def __init__(self, st: MacroStory, pill: str = "", tiles_title: str = "MARKETS NOW", person: str = ""):
        from . import brand

        self.st = st
        self.badge = brand.person(person, 204) if person else None   # (image, credit) or None
        self.pill = pill or f"BREAKING · {st.label.upper()}"
        self.tiles_title = tiles_title
        lead_move = st.tiles[0][2] if st.tiles else 0
        self.color = UP if lead_move >= 0 else DOWN
        self.bg = _background(VIOLET if not st.tiles else self.color)

    def frame(self, t: float) -> Image.Image:
        st = self.st
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        f = F("Bold", 24)
        label = self.pill
        pill_col = DOWN if label.startswith("BREAKING") else VIOLET
        lw = sum(d.textlength(ch, font=f) + 3 for ch in label) - 3
        x0, y0 = PAD, 190
        d.rounded_rectangle((x0, y0, x0 + lw + 76, y0 + 56), radius=28, fill=(*pill_col, 60),
                            outline=(*pill_col, 200), width=2)
        blink = 1.0 if int(t * 2) % 2 == 0 else 0.35
        d.ellipse((x0 + 24, y0 + 20, x0 + 40, y0 + 36), fill=a(pill_col, blink))
        _spaced(d, (x0 + 54, y0 + 14), label, f, a(TEXT, 1), 3)
        when = st.as_of.strftime("%b %-d · %-I:%M %p ET").upper()
        df = F("SemiBold", 24)
        d.text((W - PAD - d.textlength(when, font=df), y0 + 15), when, font=df, fill=a(TEXT_2, 1))

        # The headline is the hook: on screen from the first frame.
        y = 310
        size = 74
        text_w = CW - 236 if self.badge else CW          # leave room for the photo badge
        # Step the size down until the whole headline fits (no "…" if avoidable).
        for size, max_lines in ((74, 3), (64, 4), (56, 5), (50, 6)):
            lines = _wrap(d, st.lead.title, F("Black", size), text_w, 99)
            if len(lines) <= max_lines:
                break
        lines = _wrap(d, st.lead.title, F("Black", size), text_w, 6)
        if self.badge:
            img, credit = self.badge
            bx = W - PAD - img.width
            layer.alpha_composite(img, (int(bx), 300))
            cf = F("Medium", 15)
            for i, part in enumerate(_wrap(d, credit.replace(" (public domain)", ""), cf, img.width + 30, 3)):
                d.text((bx + img.width / 2 - d.textlength(part, font=cf) / 2, 300 + img.height + 8 + 18 * i), part,
                       font=cf, fill=a(TEXT_3, 1))
        for line in lines:
            d.text((PAD, y), line, font=F("Black", size), fill=a(TEXT, 1))
            y += int(size * 1.15)
        d.text((PAD, y + 8), st.lead.source.upper(), font=F("SemiBold", 24), fill=a(TEXT_3, 1))
        y += 70

        # Market reaction tiles.
        from . import brand
        if st.tiles:
            p = prog(t, 0.6, 0.4)
            _spaced(d, (PAD, y), self.tiles_title, F("Bold", 22), a(VIOLET, p), 3)
            y += 40
            for i, (lab, val, num) in enumerate(st.tiles[:3]):
                pi = prog(t, 0.6 + 0.15 * i, 0.35)
                col = UP if num >= 0 else DOWN
                d.rounded_rectangle((PAD, y, PAD + CW, y + 84), radius=22, fill=(255, 255, 255, int(16 * pi)),
                                    outline=(255, 255, 255, int(40 * pi)), width=2)
                label_x = PAD + 24
                m = re.search(r"\(([A-Z.\-]+)\)", lab)
                chip = brand.logo_chip(m.group(1), 112, 58, 14) if m else None
                if chip is not None and pi > 0.5:
                    layer.alpha_composite(chip, (PAD + 14, int(y + 13)))
                    label_x = PAD + 14 + 112 + 18
                d.text((label_x, y + 26), lab.upper(), font=F("Bold", 22), fill=a(TEXT_3, pi))
                vf = F("ExtraBold", 34)
                vw = d.textlength(val, font=vf)
                _arrow(d, PAD + CW - 24 - vw - 34, y + 42, 22, num >= 0, a(col, pi))
                d.text((PAD + CW - 24 - vw, y + 22), val, font=vf, fill=a(TEXT, pi))
                y += 96
            y += 10

        second = next((it for it in st.items[1:] if it.source != st.lead.source), None)
        if second:
            p2 = prog(t, 1.6, 0.45)
            for line in _wrap(d, second.title, F("Bold", 32), CW, 3):
                d.text((PAD, y), line, font=F("Bold", 32), fill=a(TEXT_2, p2))
                y += 42
            d.text((PAD, y + 4), second.source.upper(), font=F("SemiBold", 20), fill=a(TEXT_3, p2))
            y += 48
        others = [o for o in st.outlets if o not in (st.lead.source, second.source if second else "")]
        if others:
            d.text((PAD, y + 10), "Also reported by: " + ", ".join(others[:4]), font=F("Medium", 22),
                   fill=a(TEXT_3, prog(t, 2.4, 0.45)))
            y += 50
        d.text((PAD, y + 16), "Prices: Yahoo Finance · Not financial advice", font=F("Medium", 20),
               fill=a(TEXT_3, prog(t, 2.4, 0.45)))
        img = Image.alpha_composite(self.bg, layer)
        if t >= 6.6:
            img = BreakingScene._outro(self, img, t)
        return img.convert("RGB")


def build_macro_caption(st: MacroStory, badge=None) -> str:
    parts = [f"🚨 Breaking: {st.lead.title} ({st.lead.source})", ""]
    if st.tiles:
        bits = []
        for lab, val, num in st.tiles:
            if "yield" in lab:
                bits.append(f"{lab}: {val}")
            else:
                bits.append(f"{lab}: {'+' if num >= 0 else '−'}{val}")
        parts += [f"📊 Markets as of {st.as_of:%-I:%M %p} ET: " + " · ".join(bits), ""]
    second = next((it for it in st.items[1:] if it.source != st.lead.source), None)
    if second:
        parts += [f"📰 Also: {second.title} ({second.source})", ""]
    parts += ["Reported by: " + ", ".join(st.outlets[:6]), ""]
    if badge and badge[1]:
        parts += [f"📷 {badge[1]}", ""]
    parts += [f"💬 What's your take on the {st.label.lower() if st.label == 'Tariffs' else st.label} news?",
              "🔔 Follow for breaking market news, the morning brief and the closing wraps.", "",
              "Headlines from the outlets named above; market data from Yahoo Finance. "
              "For information only, not investment advice.", "",
              f"#breakingnews {st.hashtags}"]
    return "\n".join(parts)[:2200]


def _square_from(img: Image.Image, out: Path, color) -> None:
    """Fallback 1080x1080 image (used only if the Reel fails): the story card, centred."""
    bg = _background(color).crop((0, 420, 1080, 1500)).convert("RGB")
    card = img.resize((int(1080 * 1080 / 1920), 1080))
    bg.paste(card, ((1080 - card.width) // 2, 0))
    bg.save(out, "JPEG", quality=92)


def _write_outputs(out: Path, scene, caption_text: str, stamp_key: str, now: datetime, extra: dict,
                   no_reel: bool, square: bool = True, theme_key: str = "breaking", voice_script: str = "") -> dict:
    from . import voice

    out.mkdir(parents=True, exist_ok=True)
    voiced = not no_reel and bool(voice_script) and voice.should_voice(theme_key, now.astimezone(config.TZ).date())
    if not no_reel:
        print("Rendering the Reel video" + (" with AI voiceover…" if voiced else "…"))
        cues = lambda wav, dur=9.0: _sound(wav, 2, True, row_start=0.6, row_gap=1.0, headline_t=2.4,  # noqa: E731
                                           outro_t=6.6, duration=dur, scale=dur / 9.0)
        if voiced:
            voiced = voice.render(scene.frame, out / "reel.mp4", cues, voice_script, 9.0, 6.6)
        else:
            encode(scene.frame, out / "reel.mp4", cues)
    if voiced:
        caption_text = voice.disclose(caption_text)
    img = scene.frame(5.0).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    text = f"More on {config.BRAND_HANDLE}" if config.BRAND_HANDLE else "More on our profile"
    f = F("Bold", 34)
    w = d.textlength(text, font=f) + 96
    x0 = (W - w) / 2
    d.rounded_rectangle((x0, 1700, x0 + w, 1784), radius=42, fill=(*scene.color, 235))
    d.text((x0 + 48, 1721), text, font=f, fill=(8, 10, 24, 255))
    story_img = Image.alpha_composite(img, layer).convert("RGB")
    story_img.save(out / "story.jpg", "JPEG", quality=92)
    if square:
        _square_from(story_img, out / "post.jpg", scene.color)
    (out / "caption.txt").write_text(caption_text)
    local = now.astimezone(config.TZ)
    meta = {"theme": "breaking", "date": local.date().isoformat(), "voiced": voiced,
            "stamp": f"{local.date().isoformat()}-breaking-{stamp_key}-{local:%H%M}", **extra}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out}\n\n{caption_text}")
    return meta


# ======================================================================
# War and geopolitics: military strikes, invasions, ceasefires, sanctions
# ======================================================================

COUNTRIES = ("cuba", "venezuela", "iran", "israel", "china", "taiwan", "russia", "ukraine", "north korea",
             "mexico", "canada", "panama", "greenland", "syria", "iraq", "yemen", "lebanon", "gaza", "india",
             "pakistan", "saudi arabia", "japan", "south korea", "colombia", "nicaragua", "haiti")
GEO_EVENT = (r"\b(strikes?|struck|airstrikes?|bomb(s|ed|ing)?|missiles?|invades?|invasion|attacks?|attacked|"
             r"troops|deploy(s|ed|ment)?|military (action|operation|strike)|war|ceasefire|truce|blockade|"
             r"retaliat\w*|naval|warships?|shoots? down|declares? war|sanctions)\b")
GEO_ACTION = (r"\b(launch(es|ed)?|strikes?|struck|bombs?|bombed|hits?|invades?|attacks?|attacked|deploys?|"
              r"deployed|orders?|ordered|announces?|imposes?|declares?|agree(s|d)?|signs?|retaliates?|"
              r"shoots? down|blockades?|seizes?|kills?|destroy(s|ed)?)\b")
GEO_HOURS = 6


def _geo_country(title: str) -> str:
    low = title.lower()
    hits = [(low.find(c), c) for c in COUNTRIES if re.search(rf"\b{re.escape(c)}\b", low)]
    return min(hits)[1] if hits else ""


def _geo_tiles(now: datetime) -> list:
    """S&P 500 futures, oil and gold: how markets are taking it."""
    from .morning import _session_prices

    tiles = _market_tiles(now)[:1]
    prices = _session_prices(["CL=F", "GC=F"], now, intraday_close=True)
    for sym, label in (("CL=F", "Oil (WTI)"), ("GC=F", "Gold")):
        if sym in prices:
            last, prev, _ = prices[sym]
            pct = (last / prev - 1) * 100
            tiles.append((label, f"{abs(pct):.2f}%", pct))
    return tiles


def find_geo(now: datetime, existing: str) -> MacroStory | None:
    """A confirmed military or geopolitical event (2+ outlets, trusted lead stating the action)."""
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    posted = {line.split("-breaking-")[1].split("-")[0] for line in existing.splitlines()
              if line.startswith(f"posts/{today}-breaking-") and line.endswith(".done")}
    hits = []
    for it in _macro_items(hours=GEO_HOURS):
        low = it.title.lower()
        if not (re.search(GEO_EVENT, low) and re.search(GEO_ACTION, low)):
            continue
        if re.search(NOT_NEWS, low) or any(re.search(p, low) for p in news.BLOCK_PATTERNS):
            continue
        if low.startswith("opinion") or not _geo_country(it.title):
            continue
        hits.append(it)
    if not hits:
        return None
    by_country = {}
    for it in hits:
        by_country.setdefault(_geo_country(it.title), []).append(it)
    for country, its in sorted(by_country.items(), key=lambda kv: -len({i.source for i in kv[1]})):
        key = "GEO" + country.upper().replace(" ", "")
        if key in posted:
            continue
        its.sort(key=lambda it: (it.trusted, bool(re.search(GEO_ACTION, it.title.lower())), it.published), reverse=True)
        outlets = sorted({it.source for it in its})
        print(f"  {country.title()}: {len(its)} headlines from {len(outlets)} outlets")
        if len(outlets) >= MIN_OUTLETS and its[0].trusted:
            return MacroStory(key, country.title(), "#geopolitics #oil", its, outlets, now, _geo_tiles(now))
    return None
