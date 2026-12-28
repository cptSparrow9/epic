"""Draw the 1080x1080 post image.

Everything is drawn at 2x and scaled down, for smooth edges.
"""
from __future__ import annotations

import textwrap
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config, story
from .market import DAY, Period, Quote, fmt_price
from .themes import AI, Theme
from .news import Headline

SIZE = 1080
SC = 2                      # supersampling factor
PAD = 72
W = SIZE - 2 * PAD          # content width

# Palette
BG_TOP = (9, 12, 28)        # deep navy
BG_BOTTOM = (30, 16, 72)    # indigo-violet
TEXT = (245, 247, 255)
TEXT_2 = (168, 176, 200)
TEXT_3 = (120, 128, 156)
VIOLET = (139, 124, 255)
UP = (46, 232, 138)         # neon green
DOWN = (255, 92, 108)       # coral red

FONT_DIR = config.ROOT / "assets" / "fonts"


def F(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Montserrat-{weight}.ttf"), size * SC)


def s(*vals):
    """Scale 1080-space coordinates to the 2x canvas."""
    return tuple(round(v * SC) for v in vals) if len(vals) > 1 else round(vals[0] * SC)


def rgba(c, a: int):
    return (*c, a)


# ---------- background ----------

def _background() -> Image.Image:
    n = SIZE * SC
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    t = np.clip(0.65 * yy + 0.35 * xx, 0, 1)[..., None]
    arr = (np.array(BG_TOP) * (1 - t) + np.array(BG_BOTTOM) * t).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")

    # Subtle dot grid for a "tech" texture.
    dots = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(dots)
    step = 36
    for y in range(step // 2, SIZE, step):
        for x in range(step // 2, SIZE, step):
            d.ellipse(s(x - 1.4, y - 1.4, x + 1.4, y + 1.4), fill=(255, 255, 255, 16))
    return Image.alpha_composite(img, dots)


def _glow(img: Image.Image, center, radius: int, color, alpha: int) -> Image.Image:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cx, cy = center
    ImageDraw.Draw(layer).ellipse(s(cx - radius, cy - radius, cx + radius, cy + radius), fill=rgba(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(s(radius * 0.45)))
    return Image.alpha_composite(img, layer)


# ---------- small drawing helpers ----------

def _arrow(d: ImageDraw.ImageDraw, x: float, cy: float, size: float, up: bool, fill) -> float:
    """Draw a solid triangle; return its width."""
    w, h = size, size * 0.86
    if up:
        pts = [(x, cy + h / 2), (x + w, cy + h / 2), (x + w / 2, cy - h / 2)]
    else:
        pts = [(x, cy - h / 2), (x + w, cy - h / 2), (x + w / 2, cy + h / 2)]
    d.polygon([s(px, py) for px, py in pts], fill=fill)
    return w


def _tw(d: ImageDraw.ImageDraw, text: str, f) -> float:
    return d.textlength(text, font=f) / SC


def _fit(d, text: str, weight: str, max_size: int, max_w: float, min_size: int = 30):
    size = max_size
    while size > min_size and _tw(d, text, F(weight, size)) > max_w:
        size -= 2
    return F(weight, size), size


def _spaced(d, xy, text: str, f, fill, spacing: float) -> float:
    """Letter-spaced text (for small caps labels). Returns width."""
    x, y = xy
    for ch in text:
        d.text(s(x, y), ch, font=f, fill=fill)
        x += _tw(d, ch, f) + spacing
    return x - xy[0] - spacing


# ---------- sections ----------

def _header(d, day: date, quotes: list[Quote], period: Period, theme: Theme) -> None:
    f = F("Bold", 17)
    label = f"{theme.label} · {period.tag}".upper()
    lw = sum(_tw(d, ch, f) + 2.2 for ch in label) - 2.2
    x0, y0 = PAD, 64
    d.rounded_rectangle(s(x0, y0, x0 + lw + 58, y0 + 40), radius=s(20), fill=rgba(VIOLET, 38),
                        outline=rgba(VIOLET, 140), width=s(1.5))
    d.ellipse(s(x0 + 18, y0 + 14, x0 + 30, y0 + 26), fill=rgba(VIOLET, 255))
    _spaced(d, (x0 + 40, y0 + 10), label, f, TEXT, 2.2)

    df = F("SemiBold", 21)
    if period.key == "day":
        txt = day.strftime("%a, %b %-d, %Y").upper()
    else:
        txt = f"{story.date_range(quotes, period)}, {max(q.as_of for q in quotes).year}".upper()
    d.text(s(SIZE - PAD - _tw(d, txt, df), y0 + 9), txt, font=df, fill=TEXT_2)


def _hook(d, h: story.Hook, universe: list[Quote]) -> int:
    subject, figure, mood_line = h.subject, h.figure, h.mood
    color = UP if h.pct >= 0 else DOWN

    y = 132
    f1, size1 = _fit(d, subject, "Black", 74, W)
    d.text(s(PAD, y), subject, font=f1, fill=TEXT)
    y += size1 * 1.12

    # Giant figure with arrow, in the move's colour.
    fbig = F("Black", 132)
    aw = _arrow(d, PAD + 4, y + 70, 62, h.pct >= 0, rgba(color, 255))
    d.text(s(PAD + aw + 26, y - 6), figure, font=fbig, fill=color)

    # Tally chip to the right of the figure (everything tracked, not just the 5 shown).
    ups, downs = story.tally(universe)
    cf = F("Bold", 22)
    chip_y = y + 34
    parts = [(f"{ups} up", UP, True), (f"{downs} down", DOWN, False)]
    chip_w = 34 + sum(_tw(d, t, cf) + 40 for t, _, _ in parts) + 10
    cx0 = SIZE - PAD - chip_w
    d.rounded_rectangle(s(cx0, chip_y, SIZE - PAD, chip_y + 56), radius=s(28),
                        fill=(255, 255, 255, 18), outline=(255, 255, 255, 46), width=s(1.5))
    x = cx0 + 24
    for t, c, up in parts:
        x += _arrow(d, x, chip_y + 28, 18, up, rgba(c, 255)) + 10
        d.text(s(x, chip_y + 14), t, font=cf, fill=TEXT)
        x += _tw(d, t, cf) + 28
    y += 150

    mf, _ = _fit(d, mood_line, "SemiBold", 34, W)
    d.text(s(PAD, y), mood_line, font=mf, fill=TEXT_2)
    return int(y + 66)


def _scoreboard(d, quotes: list[Quote], top: int, theme: Theme) -> int:
    lead = story.leader(quotes)
    row_h = {5: 80, 4: 96}.get(len(quotes), 112)  # taller rows when fewer stocks
    gap = 10 if len(quotes) == 5 else 14
    from . import brand
    x0, x1 = PAD, SIZE - PAD
    logos = brand.enabled()
    tx = 26 + (96 if logos else 0)              # ticker/name start (after the logo card)
    price_r = 372 + (64 if logos else 0)        # price column (right edge)
    bar_x0, bar_x1 = x0 + price_r + 38, x1 - 24
    label_room = 132
    pos_max = max(max(q.pct for q in quotes), 0)
    neg_max = max(-min(q.pct for q in quotes), 0)
    room_l = label_room if neg_max > 0 else 0
    room_r = label_room if pos_max > 0 else 0
    px_per_pct = ((bar_x1 - bar_x0) - room_l - room_r) / ((pos_max + neg_max) or 1)
    mid = bar_x0 + room_l + neg_max * px_per_pct

    tf, nf, pf, lf = F("ExtraBold", 28), F("Medium", 17), F("Bold", 25), F("Bold", 23)
    y = top
    for q in quotes:
        up = q.pct >= 0
        color = UP if up else DOWN
        is_lead = q is lead
        d.rounded_rectangle(s(x0, y, x1, y + row_h), radius=s(22),
                            fill=(255, 255, 255, 24 if is_lead else 14),
                            outline=rgba(color, 200) if is_lead else (255, 255, 255, 34), width=s(2 if is_lead else 1.2))
        cy = y + row_h / 2
        if logos:
            badge = brand.row_badge(q.ticker or q.symbol, s(80), s(48), s(12))
            d._image.alpha_composite(badge, (s(x0 + 22), s(cy - 24)))
        d.text(s(x0 + tx, cy - 31), q.ticker or q.symbol, font=tf, fill=TEXT)
        # Name (with sector for AI stocks), shrunk to fit before the price column.
        price = fmt_price(q.close, q.currency or theme.currency)
        name, size = q.label, 17
        room = price_r - tx - _tw(d, price, pf) - 14
        while size > 11 and _tw(d, name, F("Medium", size)) > room:
            size -= 1
        while _tw(d, name, F("Medium", size)) > room and len(name) > 4:
            name = name[:-2].rstrip() + "…"
        d.text(s(x0 + tx, cy + 5), name, font=F("Medium", size), fill=TEXT_3)
        d.text(s(x0 + price_r - _tw(d, price, pf), cy - 16), price, font=pf, fill=TEXT)

        d.line(s(mid, y + 16, mid, y + row_h - 16), fill=(255, 255, 255, 60), width=s(1.5))
        length = max(6, abs(q.pct) * px_per_pct)
        label = f"{abs(q.pct):.2f}%"
        lw = 16 + 8 + _tw(d, label, lf)
        if up:
            d.rounded_rectangle(s(mid, cy - 13, mid + length, cy + 13), radius=s(13), fill=rgba(color, 255))
            lx = mid + length + 14
        else:
            d.rounded_rectangle(s(mid - length, cy - 13, mid, cy + 13), radius=s(13), fill=rgba(color, 255))
            lx = mid - length - 14 - lw
        _arrow(d, lx, cy, 16, up, rgba(color, 255))
        d.text(s(lx + 24, cy - 15), label, font=lf, fill=TEXT)
        y += row_h + gap
    return y - gap


def _news(d, headline: Headline, top: int) -> None:
    y = top + 26
    lf = F("Bold", 16)
    w = _spaced(d, (PAD, y), "IN THE NEWS", lf, VIOLET, 2.4)
    d.text(s(PAD + w + 14, y), f"·  {headline.source.upper()}", font=lf, fill=TEXT_3)
    y += 32
    hf = F("Bold", 29)
    wrapped = textwrap.wrap(headline.title, width=52)
    lines = wrapped[:2]
    if len(wrapped) > 2:
        lines[-1] = lines[-1].rstrip(" .,;:") + "…"
    for line in lines:
        d.text(s(PAD, y), line, font=hf, fill=TEXT)
        y += 38


def _footer(d) -> None:
    f = F("Medium", 16)
    y = SIZE - 52
    d.text(s(PAD, y), "Prices: Yahoo Finance  ·  For information only, not financial advice", font=f, fill=TEXT_3)
    if config.BRAND_HANDLE:
        hf = F("Bold", 18)
        d.text(s(SIZE - PAD - _tw(d, config.BRAND_HANDLE, hf), y - 1), config.BRAND_HANDLE, font=hf, fill=TEXT)


def render(quotes: list[Quote], universe: list[Quote], headline: Headline | None, day: date, out: Path,
           period: Period = DAY, theme: Theme = AI) -> Path:
    """quotes: the (up to 5) shown; universe: everything tracked."""
    h = story.hook(quotes, period, theme, universe)
    img = _background()
    img = _glow(img, (860, 250), 330, UP if h.pct >= 0 else DOWN, 70)
    img = _glow(img, (120, 980), 300, VIOLET, 55)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, day, quotes, period, theme)
    y = _hook(d, h, universe)
    y = _scoreboard(d, quotes, y, theme)
    if headline:
        _news(d, headline, y)
    _footer(d)
    img = Image.alpha_composite(img, layer)

    out.parent.mkdir(parents=True, exist_ok=True)
    final = img.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
    final.save(out, "JPEG", quality=94)  # Instagram's API accepts JPEG only
    return out
