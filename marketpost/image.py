"""Draw the 1080x1080 post image."""
from __future__ import annotations

import textwrap
from datetime import date
from pathlib import Path

import matplotlib  # only used for its bundled DejaVu fonts
from PIL import Image, ImageDraw, ImageFont

from . import config
from .market import Quote
from .news import Headline

SIZE = 1080
PAD = 72

BG = "#12161c"
CARD = "#1c222b"
TEXT = "#efefef"
TEXT_2 = "#9c9c9c"
ZERO = "#4a525e"
UP = "#0aac23"
DOWN = "#eb6263"

_FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(_FONT_DIR / name), size)


def _pct_label(q: Quote) -> str:
    arrow = "▲" if q.pct >= 0 else "▼"
    return f"{arrow} {abs(q.pct):.2f}%"


def _rows(d: ImageDraw.ImageDraw, quotes: list[Quote], top: int, row_h: int, gap: int) -> int:
    """One row per stock: name, close, and a bar for today's % change from a zero line."""
    x0, x1 = PAD, SIZE - PAD
    bar_x0, bar_x1 = x0 + 440, x1 - 28          # bar zone inside each row
    label_room = 150
    # Put the zero line where the data needs it: left if every stock rose,
    # right if every stock fell, in proportion on a mixed day.
    pos_max = max(max(q.pct for q in quotes), 0)
    neg_max = max(-min(q.pct for q in quotes), 0)
    room_l = label_room if neg_max > 0 else 0
    room_r = label_room if pos_max > 0 else 0
    usable = (bar_x1 - bar_x0) - room_l - room_r
    px_per_pct = usable / ((pos_max + neg_max) or 1)
    mid = round(bar_x0 + room_l + neg_max * px_per_pct)

    lf, pf, tf, nf = font(26, bold=True), font(30, bold=True), font(34, bold=True), font(20)
    y = top
    for q in quotes:
        d.rounded_rectangle((x0, y, x1, y + row_h), radius=20, fill=CARD)
        cy = y + row_h // 2
        d.text((x0 + 28, cy - 34), q.symbol, font=tf, fill=TEXT)
        d.text((x0 + 28, cy + 8), q.name, font=nf, fill=TEXT_2)
        price = f"${q.close:,.2f}"
        d.text((x0 + 400 - d.textlength(price, font=pf), cy - 18), price, font=pf, fill=TEXT)

        # Zero line, then the bar (rounded end away from zero), then the value in text colour.
        d.line((mid, y + 18, mid, y + row_h - 18), fill=ZERO, width=2)
        length = max(4, round(abs(q.pct) * px_per_pct))
        label = _pct_label(q)
        lw = d.textlength(label, font=lf)
        if q.pct >= 0:
            d.rounded_rectangle((mid, cy - 14, mid + length, cy + 14), radius=4, fill=UP)
            d.text((mid + length + 12, cy - 16), label, font=lf, fill=TEXT)
        else:
            d.rounded_rectangle((mid - length, cy - 14, mid, cy + 14), radius=4, fill=DOWN)
            d.text((mid - length - 12 - lw, cy - 16), label, font=lf, fill=TEXT)
        y += row_h + gap
    return y


def render(quotes: list[Quote], tracked: int, headline: Headline | None, day: date, out: Path) -> Path:
    img = Image.new("RGB", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)

    # Header
    d.text((PAD, PAD), config.BRAND_NAME, font=font(40, bold=True), fill=TEXT)
    date_txt = day.strftime("%a, %b %-d, %Y")
    f = font(28)
    d.text((SIZE - PAD - d.textlength(date_txt, font=f), PAD + 8), date_txt, font=f, fill=TEXT_2)
    if len(quotes) < tracked:
        sub = f"Biggest moves at the close among {tracked} AI stocks"
    else:
        sub = "AI stocks at the close"
    d.text((PAD, PAD + 54), sub, font=font(26), fill=TEXT_2)

    # Stock rows
    y = _rows(d, quotes, top=186, row_h=104, gap=12)

    # Headline
    if headline:
        y += 28
        d.text((PAD, y), "IN THE NEWS", font=font(22, bold=True), fill=TEXT_2)
        y += 38
        hf = font(34, bold=True)
        wrapped = textwrap.wrap(headline.title, width=46)
        lines = wrapped[:3]
        if len(wrapped) > 3:
            lines[-1] = lines[-1].rstrip(" .,;:") + "…"
        for line in lines:
            d.text((PAD, y), line, font=hf, fill=TEXT)
            y += 44
        d.text((PAD, y + 6), f"Source: {headline.source}", font=font(22), fill=TEXT_2)

    # Footer
    src = "Prices: Yahoo Finance · For information only, not financial advice"
    d.text((PAD, SIZE - PAD + 12), src, font=font(19), fill=TEXT_2)
    if config.BRAND_HANDLE:
        hf = font(19, bold=True)
        d.text((SIZE - PAD - d.textlength(config.BRAND_HANDLE, font=hf), SIZE - PAD + 12),
               config.BRAND_HANDLE, font=hf, fill=TEXT_2)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=92)  # Instagram's API accepts JPEG only
    return out
