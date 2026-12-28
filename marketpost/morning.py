"""Morning brief, posted before the 9:30 am open on weekdays.

  Futures:      S&P 500 and Nasdaq 100 futures vs the previous close
  Crypto:       Bitcoin and Ethereum over 24 hours
  Movers:       the 5 biggest pre-market moves among the AI stocks, US banks and
                the Canadian banks' New York listings
  Top stories:  the 3 best market headlines of the night and morning

Outputs (in the out folder): reel.mp4, story.jpg, post.jpg (square, used only if the
Reel fails), caption.txt, meta.json.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf
from PIL import Image, ImageDraw, ImageFilter

from . import caption as caption_mod
from . import config, image, market, news
from .image import DOWN, TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .market import Period, Quote, fmt_price
from .reel import CW, H, PAD, W, F, _arrow, _background, _fit, _sound, _spaced, a, encode, prog
from .themes import CRYPTO, MORNING

ET = ZoneInfo("America/New_York")
PRE = Period("day", 0, "PRE-MARKET", "before the open", 1.0)

# Timeline (seconds): the hook is on screen from frame 1; 9 s in all.
TILES_T, ROWS_T, ROW_GAP, NEWS_T, OUTRO_T = 0.3, 0.9, 0.25, 2.9, 6.6
THUMB_MS = 5000


@dataclass
class Tile:
    label: str
    pct: float


class NoPremarket(RuntimeError):
    """No pre-market trading today (a market holiday)."""


# ---------- data ----------

def _session_prices(symbols: list[str], cutoff: datetime, intraday_close: bool = False) -> dict:
    """For each symbol: (latest price at or before cutoff today, previous close, time of latest price).
    intraday_close: take the previous close from the 4 pm ET intraday bar (for futures, whose
    daily bars on Yahoo are unreliable) instead of the daily bar."""
    intraday = yf.download(symbols, period="5d", interval="5m", prepost=True, group_by="ticker",
                           auto_adjust=False, progress=False, threads=True)
    daily = yf.download(symbols, period="10d", interval="1d", group_by="ticker",
                        auto_adjust=False, progress=False, threads=True)
    today = cutoff.date()
    out = {}
    for sym in symbols:
        try:
            c = intraday[sym]["Close"].dropna()
            d = daily[sym]["Close"].dropna()
        except KeyError:
            continue
        if c.empty or d.empty:
            continue
        c.index = c.index.tz_convert(ET)
        todays = c[(c.index.date == today) & (c.index <= cutoff)]
        if intraday_close:
            prev = c[(c.index.date < today) & (c.index.time <= time(16, 0))]
        else:
            prev = d[d.index.date < today]
        if todays.empty or prev.empty:
            continue
        out[sym] = (float(todays.iloc[-1]), float(prev.iloc[-1]), todays.index[-1])
    return out


def fetch(now: datetime | None = None):
    """Returns (tiles, movers, all pre-market quotes, as_of)."""
    now = (now or datetime.now(ET)).astimezone(ET)
    cutoff = min(now, now.replace(hour=9, minute=29, second=59))

    assets = list(MORNING.assets)
    stocks = _session_prices([x.symbol for x in assets], cutoff)
    pre = {s: v for s, v in stocks.items() if v[2].time() < time(9, 30)}
    if len(pre) < 3:
        raise NoPremarket("Fewer than 3 stocks traded pre-market today; the market is probably closed.")

    by_symbol = {x.symbol: x for x in assets}
    quotes = [Quote(s, by_symbol[s].name, last, prev, ts.date(), ts.date(), by_symbol[s].ticker, "",
                    by_symbol[s].sector) for s, (last, prev, ts) in pre.items()]
    movers = market.biggest_moves(quotes, config.MAX_STOCKS)
    as_of = max(v[2] for v in pre.values())

    tiles = []
    fut = _session_prices(["ES=F", "NQ=F"], cutoff, intraday_close=True)
    for sym, label in (("ES=F", "S&P 500 futures"), ("NQ=F", "Nasdaq 100 futures")):
        if sym in fut:
            last, prev, _ = fut[sym]
            tiles.append(Tile(label, (last / prev - 1) * 100))
    try:
        for q in market.fetch_24h([x for x in CRYPTO.assets if x.symbol in ("BTC-USD", "ETH-USD")]):
            tiles.append(Tile(f"{q.name} (24h)", q.pct))
    except RuntimeError:
        pass
    return tiles, movers, quotes, as_of


def hook_text(tiles: list[Tile]) -> tuple[str, float]:
    """("Futures point higher", S&P futures %)."""
    spx = next((t.pct for t in tiles if t.label.startswith("S&P")), None)
    ndx = next((t.pct for t in tiles if t.label.startswith("Nasdaq")), None)
    lead = spx if spx is not None else (ndx or 0.0)
    both = [p for p in (spx, ndx) if p is not None]
    if both and all(p > 0.05 for p in both):
        subject = "Futures point higher"
    elif both and all(p < -0.05 for p in both):
        subject = "Futures point lower"
    elif both and all(abs(p) <= 0.05 for p in both):
        subject = "Futures are flat"
    else:
        subject = "Futures are mixed"
    return subject, lead


# ---------- the Reel ----------

class MorningScene:
    def __init__(self, tiles, movers, headlines, as_of: datetime):
        self.tiles, self.q, self.headlines, self.as_of = tiles, movers, headlines, as_of
        self.subject, self.lead_pct = hook_text(tiles)
        self.color = UP if self.lead_pct >= 0 else DOWN
        self.bg = _background(self.color)
        self.row_h, self.row_gap = 76, 10
        x0 = PAD
        from . import brand
        self.badges = {q.symbol: brand.row_badge(q.ticker, 84, 50, 12) for q in movers} if brand.enabled() else {}
        self.tx = 22 + (100 if self.badges else 0)
        self.price_r = 330 + (84 if self.badges else 0)
        self.bar_x0, self.bar_x1 = x0 + self.price_r + 30, x0 + CW - 20
        room = 128
        pos = max(max((q.pct for q in movers), default=0), 0)
        neg = max(-min((q.pct for q in movers), default=0), 0)
        rl, rr = (room if neg else 0), (room if pos else 0)
        self.px = ((self.bar_x1 - self.bar_x0) - rl - rr) / ((pos + neg) or 1)
        self.mid = self.bar_x0 + rl + neg * self.px

    def frame(self, t: float) -> Image.Image:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        self._header(d, t)
        y = self._hook(d, t)
        y = self._tiles(d, t, y)
        y = self._rows(d, t, y)
        y = self._news(d, t, y)
        d.text((PAD, y + 18), f"Pre-market prices as of {self.as_of:%-I:%M %p} ET · Yahoo Finance · Not financial advice",
               font=F("Medium", 20), fill=a(TEXT_3, prog(t, NEWS_T, 0.6)))
        img = Image.alpha_composite(self.bg, layer)
        return (self._outro(img, t) if t >= OUTRO_T else img).convert("RGB")

    def _header(self, d, t):
        al = 1.0
        f = F("Bold", 24)
        label = "MORNING BRIEF · PRE-MARKET"
        lw = sum(d.textlength(ch, font=f) + 3 for ch in label) - 3
        x0, y0 = PAD, 190
        d.rounded_rectangle((x0, y0, x0 + lw + 76, y0 + 56), radius=28, fill=a(VIOLET, 0.16 * al),
                            outline=a(VIOLET, 0.55 * al), width=2)
        d.ellipse((x0 + 24, y0 + 20, x0 + 40, y0 + 36), fill=a(VIOLET, al))
        _spaced(d, (x0 + 54, y0 + 14), label, f, a(TEXT, al), 3)
        txt = self.as_of.strftime("%a %b %-d").upper()
        df = F("SemiBold", 26)
        d.text((W - PAD - d.textlength(txt, font=df), y0 + 14), txt, font=df, fill=a(TEXT_2, al))

    def _hook(self, d, t) -> int:
        # On screen from the first frame; the big number "pops" and settles in 0.35 s.
        f1, size1 = _fit(d, self.subject, "Black", 92, CW)
        d.text((PAD, 320), self.subject, font=f1, fill=a(TEXT, 1))
        y = 320 + size1 * 1.15
        pop = 1 + 0.08 * (1 - prog(t, 0.0, 0.35))
        aw = _arrow(d, PAD + 6, y + 86, 72, self.lead_pct >= 0, a(self.color, 1))
        d.text((PAD + aw + 30, y - 6 - 80 * (pop - 1)), f"{abs(self.lead_pct):.2f}%",
               font=F("Black", int(160 * pop)), fill=a(self.color, 1))
        y += 196
        d.text((PAD, y), "S&P 500 futures, before the open", font=F("SemiBold", 40), fill=a(TEXT_2, 1))
        return int(y + 70)

    def _tiles(self, d, t, top) -> int:
        tw = (CW - 14) / 2
        th = 92
        for i, tile in enumerate(self.tiles[:4]):
            p = prog(t, TILES_T + 0.12 * i, 0.35)
            col = UP if tile.pct >= 0 else DOWN
            x = PAD + (i % 2) * (tw + 14)
            y = top + (i // 2) * (th + 12) + 16 * (1 - p)
            d.rounded_rectangle((x, y, x + tw, y + th), radius=22, fill=(255, 255, 255, int(16 * p)),
                                outline=(255, 255, 255, int(40 * p)), width=2)
            d.text((x + 22, y + 14), tile.label.upper(), font=F("Bold", 17), fill=a(TEXT_3, p))
            aw = _arrow(d, x + 22, y + 62, 20, tile.pct >= 0, a(col, p))
            d.text((x + 22 + aw + 10, y + 44), f"{abs(tile.pct):.2f}%", font=F("ExtraBold", 32), fill=a(TEXT, p))
        rows = (min(len(self.tiles), 4) + 1) // 2
        return int(top + rows * (th + 12) + 20)

    def _rows(self, d, t, top) -> int:
        al = prog(t, ROWS_T - 0.2, 0.4)
        _spaced(d, (PAD, top), "PRE-MARKET MOVERS", F("Bold", 22), a(VIOLET, al), 3)
        y = top + 40
        tf, pf, lf = F("ExtraBold", 32), F("Bold", 28), F("Bold", 26)
        for i, q in enumerate(self.q):
            start = ROWS_T + ROW_GAP * i
            ps = prog(t, start, 0.35)
            if ps <= 0:
                y += self.row_h + self.row_gap
                continue
            dx = -60 * (1 - ps)
            up = q.pct >= 0
            col = UP if up else DOWN
            x0, x1 = PAD + dx, PAD + CW + dx
            d.rounded_rectangle((x0, y, x1, y + self.row_h), radius=22, fill=(255, 255, 255, int(14 * ps)),
                                outline=(255, 255, 255, int(34 * ps)), width=2)
            cy = y + self.row_h / 2
            badge = self.badges.get(q.symbol)
            if badge is not None:
                b = badge.copy()
                b.putalpha(b.getchannel("A").point(lambda v, k=ps: int(v * k)))
                d._image.alpha_composite(b, (int(x0 + 16), int(cy - 25)))
            d.text((x0 + self.tx, cy - 33), q.ticker, font=tf, fill=a(TEXT, ps))
            price = fmt_price(q.close, "$")
            price_left = PAD + self.price_r - d.textlength(price, font=pf) + dx
            room = price_left - (x0 + self.tx) - 12
            name, size = q.label, 19
            while size > 13 and d.textlength(name, font=F("Medium", size)) > room:
                size -= 1
            while d.textlength(name, font=F("Medium", size)) > room and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            d.text((x0 + self.tx, cy + 6), name, font=F("Medium", size), fill=a(TEXT_3, ps))
            d.text((price_left, cy - 17), price, font=pf, fill=a(TEXT, ps))
            pb = prog(t, start + 0.1, 0.8)
            mid = self.mid + dx
            d.line((mid, y + 16, mid, y + self.row_h - 16), fill=(255, 255, 255, int(60 * ps)), width=2)
            length = max(6, abs(q.pct) * self.px * pb)
            label = f"{abs(q.pct) * pb:.2f}%"
            lw = 30 + d.textlength(label, font=lf)
            if up:
                d.rounded_rectangle((mid, cy - 14, mid + length, cy + 14), radius=14, fill=a(col, ps))
                lx = mid + length + 14
            else:
                d.rounded_rectangle((mid - length, cy - 14, mid, cy + 14), radius=14, fill=a(col, ps))
                lx = mid - length - 14 - lw
            _arrow(d, lx, cy, 18, up, a(col, ps))
            d.text((lx + 28, cy - 17), label, font=lf, fill=a(TEXT, ps))
            y += self.row_h + self.row_gap
        return int(y - self.row_gap)

    def _news(self, d, t, top) -> int:
        if not self.headlines:
            return top
        p = prog(t, NEWS_T, 0.5)
        y = top + 30
        _spaced(d, (PAD, y), "TOP STORIES", F("Bold", 22), a(VIOLET, p), 3)
        y += 38
        hf, sf = F("Bold", 28), F("SemiBold", 18)
        for i, h in enumerate(self.headlines[:3]):
            pi = prog(t, NEWS_T + 0.2 * i, 0.4)
            line = h.title
            while d.textlength(line, font=hf) > CW - 10 and len(line) > 10:
                line = line[:-2].rstrip(" ,.;:") + "…"
            d.text((PAD, y), line, font=hf, fill=a(TEXT, pi))
            d.text((PAD, y + 36), h.source.upper(), font=sf, fill=a(TEXT_3, pi))
            y += 70
        return int(y)

    def _outro(self, img, t):
        p = prog(t, OUTRO_T, 0.45)
        img = img.filter(ImageFilter.GaussianBlur(22 * p))
        img = Image.alpha_composite(img, Image.new("RGBA", (W, H), (8, 10, 24, int(205 * p))))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pt = prog(t, OUTRO_T + 0.25, 0.5)
        cy = 700 + 30 * (1 - pt)

        def centered(text, f, y, fill):
            d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)

        centered("Opening bell", F("Black", 96), cy, a(TEXT, pt))
        centered("9:30 am ET", F("ExtraBold", 64), cy + 120, a(self.color, pt))
        if config.BRAND_HANDLE:
            centered(f"Follow {config.BRAND_HANDLE}", F("SemiBold", 40), cy + 230, a(TEXT_2, pt))
            centered("for the closing wrap tonight", F("SemiBold", 34), cy + 286, a(TEXT_3, pt))
        else:
            centered("Follow for the closing wrap tonight", F("SemiBold", 38), cy + 230, a(TEXT_2, pt))
        return Image.alpha_composite(img, layer)


# ---------- caption ----------

def build_caption(tiles, movers, headlines, as_of: datetime) -> str:
    subject, lead = hook_text(tiles)
    icon = "☀️"
    parts = [f"{icon} Morning brief: {subject.lower()} before the open ({as_of:%a, %b %-d})", ""]
    fut = [t for t in tiles if "futures" in t.label]
    if fut:
        parts.append("📊 " + " · ".join(f"{t.label}: {'+' if t.pct >= 0 else '−'}{abs(t.pct):.2f}%" for t in fut))
    cr = [t for t in tiles if "24h" in t.label]
    if cr:
        parts.append("🪙 " + " · ".join(f"{t.label.replace(' (24h)', '')}: {'+' if t.pct >= 0 else '−'}{abs(t.pct):.2f}% (24h)"
                                       for t in cr))
    parts += ["", f"⏰ Pre-market movers ({as_of:%-I:%M %p} ET):"]
    for q in movers:
        dot = "🟢" if q.pct > 0 else "🔴" if q.pct < 0 else "⚪"
        sign = "+" if q.pct > 0 else "−"
        sector = f" ({q.sector})" if q.sector else ""
        parts.append(f"{dot} {q.name} ${q.ticker}{sector}: {sign}{abs(q.pct):.2f}% to {fmt_price(q.close)}")
    if headlines:
        parts += ["", "📰 Top stories:"] + [f"• {h.title} ({h.source})" for h in headlines]
    big = max(movers, key=lambda q: abs(q.pct)) if movers else None
    if big and abs(big.pct) >= 3:
        ask = f"{big.name} is {'up' if big.pct > 0 else 'down'} {abs(big.pct):.1f}% before the bell. What's behind it?"
    else:
        ask = "What are you watching at the open today?"
    parts += [
        "",
        f"💬 {ask}",
        "🔔 Follow for the closing wraps tonight: AI stocks, banks and crypto.",
        "",
        "Pre-market prices from Yahoo Finance; pre-market trading is thin and quotes can lag. "
        "For information only, not investment advice.",
        "",
        caption_mod.hashtags(movers, MORNING),
    ]
    return "\n".join(parts)[:2200]


# ---------- build everything ----------

def build(out: Path, now: datetime | None = None, no_reel: bool = False) -> dict:
    now = (now or datetime.now(ET)).astimezone(ET)
    tiles, movers, pool, as_of = fetch(now)
    names = []
    by_symbol = {x.symbol: x for x in MORNING.assets}
    for q in movers:
        names += list(by_symbol[q.symbol].news_names)
    headlines = news.top_headlines(names, MORNING, n=3)
    print("Tiles: " + ", ".join(f"{t.label} {t.pct:+.2f}%" for t in tiles))
    print("Movers: " + ", ".join(f"{q.ticker} {q.pct:+.2f}%" for q in movers))
    for h in headlines:
        print(f"  {h.source}: {h.title}")

    out.mkdir(parents=True, exist_ok=True)
    scene = MorningScene(tiles, movers, headlines, as_of)
    from . import voice
    voiced = not no_reel and voice.should_voice("morning", now.astimezone(config.TZ).date())
    if not no_reel:
        print("Rendering the Reel video" + (" with AI voiceover…" if voiced else "…"))
        cues = lambda wav, dur=9.0: _sound(wav, len(movers), bool(headlines), row_start=ROWS_T,  # noqa: E731
                                           row_gap=ROW_GAP, headline_t=NEWS_T, outro_t=OUTRO_T,
                                           duration=dur, scale=dur / 9.0)
        if voiced:
            voiced = voice.render(scene.frame, out / "reel.mp4", cues,
                                  voice.script_for_morning(scene.subject, scene.lead_pct, movers), 9.0, OUTRO_T)
        else:
            encode(scene.frame, out / "reel.mp4", cues)
    _story(scene, out / "story.jpg")
    # Square image: only posted if the Reel fails.
    image.render(movers, pool, headlines[0] if headlines else None, as_of.date(), out / "post.jpg", PRE, MORNING)
    text = build_caption(tiles, movers, headlines, as_of)
    if voiced:
        text = voice.disclose(text)
    (out / "caption.txt").write_text(text)
    local = now.astimezone(config.TZ)
    meta = {
        "theme": "morning",
        "date": local.date().isoformat(),
        "stamp": f"{local.date().isoformat()}-morning-{local:%H%M}",
        "as_of": as_of.isoformat(),
        "tiles": [t.__dict__ for t in tiles],
        "stocks": [{"symbol": q.symbol, "close": q.close, "pct": round(q.pct, 3)} for q in movers],
        "headlines": [{"title": h.title, "source": h.source, "link": h.link} for h in headlines],
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out}\n\n{text}")
    return meta


def _story(scene: MorningScene, out: Path) -> None:
    img = scene.frame(THUMB_MS / 1000).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    handle = config.BRAND_HANDLE
    text = f"Full brief in today's Reel on {handle}" if handle else "Full brief in today's Reel"
    f = F("Bold", 32)
    w = d.textlength(text, font=f) + 90
    x0, y0 = (W - w) / 2, 1700
    d.rounded_rectangle((x0, y0, x0 + w, y0 + 80), radius=40, fill=(*scene.color, 235))
    d.text((x0 + 45, y0 + 21), text, font=f, fill=(8, 10, 24, 255))
    Image.alpha_composite(img, layer).convert("RGB").save(out, "JPEG", quality=92)
