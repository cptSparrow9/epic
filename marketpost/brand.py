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
