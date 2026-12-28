"""Hand-picked images: company logos and public-domain photos of public figures.

assets/logos/<TICKER>.png  official logos from Wikimedia Commons, public domain or CC0 only
                           (credits.json records each file); logos identify the company.
assets/people/<who>.jpg    public-domain U.S. government photos (credits.json has the credit
                           line, which is shown on the image and in the caption).
Nothing is fetched at run time: only these curated files are ever used.
IMAGES=off turns the images off.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps

from . import config

LOGOS = config.ROOT / "assets" / "logos"
PEOPLE = config.ROOT / "assets" / "people"


def enabled() -> bool:
    return (os.environ.get("IMAGES") or "on").strip().lower() not in ("off", "false", "never", "0")


@lru_cache(maxsize=None)
def _people_credits() -> dict:
    p = PEOPLE / "credits.json"
    return json.loads(p.read_text()) if p.exists() else {}


def logo(ticker: str) -> Image.Image | None:
    p = LOGOS / f"{ticker}.png"
    return Image.open(p).convert("RGBA") if enabled() and p.exists() else None


def logo_chip(ticker: str, w: int, h: int, radius: int = 18) -> Image.Image | None:
    """The logo centred on a white rounded card (logos are designed for light backgrounds)."""
    lg = logo(ticker)
    if lg is None:
        return None
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=(255, 255, 255, 255))
    lg.thumbnail((int(w * 0.8), int(h * 0.7)))
    card.alpha_composite(lg, ((w - lg.width) // 2, (h - lg.height) // 2))
    return card


def person(who: str, size: int, ring=(255, 255, 255)) -> tuple[Image.Image, str] | None:
    """(round photo with a thin ring, credit line) or None."""
    p = PEOPLE / f"{who}.jpg"
    if not enabled() or not p.exists():
        return None
    photo = ImageOps.fit(Image.open(p).convert("RGB"), (size, size), centering=(0.5, 0.3))
    out = Image.new("RGBA", (size + 8, size + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse((0, 0, size + 7, size + 7), fill=(*ring, 255))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out.paste(photo, (4, 4), mask)
    return out, _people_credits().get(who, {}).get("credit", "")


# Officials with an approved portrait, and how headlines name them.
OFFICIALS = (
    ("trump", r"\btrump\b"),
    ("vance", r"\bvance\b"),
    ("powell", r"\bpowell\b"),
    ("bessent", r"\bbessent\b"),
    ("lutnick", r"\blutnick\b"),
    ("rubio", r"\brubio\b"),
    ("hegseth", r"\bhegseth\b"),
)


def named_person(text: str) -> str:
    """The official a headline names first (with an approved portrait), or ""."""
    import re
    best = None
    for who, pat in OFFICIALS:
        m = re.search(pat, text, re.I)
        if m and (PEOPLE / f"{who}.jpg").exists() and (best is None or m.start() < best[0]):
            best = (m.start(), who)
    return best[1] if best else ""


def row_badge(ticker: str, w: int, h: int, radius: int = 12) -> Image.Image | None:
    """For scoreboard rows: the logo card, or (no approved logo) a card with the ticker,
    so every row lines up the same way. None if images are off."""
    if not enabled():
        return None
    lg = logo(ticker)
    if lg is not None:
        box = lg.getbbox() or (0, 0, *lg.size)
        aspect = (box[2] - box[0]) / max(box[3] - box[1], 1)
        if aspect <= 5.0:                       # extreme wordmarks (e.g. 8:1) are unreadable this small
            return logo_chip(ticker, w, h, radius)
    from .reel import F

    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=(235, 238, 250, 255))
    text = ticker[:5]
    size = int(h * 0.42)
    f = F("ExtraBold", size)
    while d.textlength(text, font=f) > w * 0.82 and size > 8:
        size -= 1
        f = F("ExtraBold", size)
    tw = d.textlength(text, font=f)
    d.text(((w - tw) / 2, (h - size) / 2 - size * 0.12), text, font=f, fill=(30, 26, 70, 255))
    return card
