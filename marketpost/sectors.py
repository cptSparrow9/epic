"""Sector views of the AI stocks.

- Weekly carousel (Saturdays, 1080x1350, 10 slides): a heatmap cover ranking the 9
  sector groups by their average move, then one slide per sector with every stock.
- Daily heatmap Story (1080x1920): every sector's average move today.

Sector move = simple average of the stocks in it (said so on the post).
"AI" and "AI software" share a slide so the carousel fits Instagram's 10-slide limit.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

from . import config, story
from .image import DOWN, TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .market import Period, Quote, fmt_price
from .reel import F, _arrow, _background, _fit, _spaced, a

# Display groups, in a fixed order (merging AI platforms with AI software).
GROUPS = [
    ("AI platforms & software", ("AI", "AI software")),
    ("Data centers", ("Data center",)),
    ("Semiconductors", ("Semis",)),
    ("AI networking", ("Networking",)),
    ("Memory & storage", ("Memory",)),
    ("Robotics", ("Robotics",)),
    ("Cybersecurity", ("Cyber",)),
    ("Space & defense", ("Space & defense",)),
    ("Nuclear energy", ("Nuclear",)),
]
SHORT = {"AI platforms & software": "AI & software", "Data centers": "Data centers", "Semiconductors": "Semis",
         "AI networking": "Networking", "Memory & storage": "Memory", "Robotics": "Robotics",
         "Cybersecurity": "Cyber", "Space & defense": "Space & defense", "Nuclear energy": "Nuclear"}
TAGS = {"AI platforms & software": "#artificialintelligence", "Data centers": "#datacenter",
        "Semiconductors": "#semiconductors", "AI networking": "#networking", "Memory & storage": "#memory",
        "Robotics": "#robotics", "Cybersecurity": "#cybersecurity", "Space & defense": "#defense",
        "Nuclear energy": "#nuclearenergy"}
SW, SH = 1080, 1350      # carousel slide size (4:5, the tallest feed format)
PAD = 72


@dataclass
class Group:
    name: str
    quotes: list = field(default_factory=list)

    @property
    def avg(self) -> float:
        return sum(q.pct for q in self.quotes) / len(self.quotes) if self.quotes else 0.0

    @property
    def best(self) -> Quote:
        return max(self.quotes, key=lambda q: q.pct)

    @property
    def worst(self) -> Quote:
        return min(self.quotes, key=lambda q: q.pct)


def group(quotes: list[Quote]) -> list[Group]:
    """Groups with at least one stock, best average first."""
    out = []
    for name, sectors in GROUPS:
        g = Group(name, sorted([q for q in quotes if q.sector in sectors], key=lambda q: q.pct, reverse=True))
        if g.quotes:
            out.append(g)
    return sorted(out, key=lambda g: g.avg, reverse=True)


def hook(groups: list[Group]) -> str:
    best, worst = groups[0], groups[-1]
    if best.avg > 0 and worst.avg < 0:
        return f"{SHORT[best.name]} led, {SHORT[worst.name]} lagged"
    if worst.avg >= 0:
        return f"Every sector up, {SHORT[best.name]} led"
    return f"Every sector down, {SHORT[worst.name]} worst"


def _tint(pct: float, scale: float) -> tuple:
    """Heatmap colour: deeper green/red for bigger moves."""
    k = min(1.0, abs(pct) / scale) if scale else 0
    base = UP if pct >= 0 else DOWN
    dark = (28, 24, 52)
    return tuple(int(dark[i] + (base[i] - dark[i]) * (0.25 + 0.75 * k)) for i in range(3))


def _heatmap(d, groups: list[Group], x0: int, y0: int, w: int, tile_h: int, gap: int = 14) -> int:
    cols = 3
    tw = (w - gap * (cols - 1)) / cols
    scale = max(abs(g.avg) for g in groups) or 1
    for i, g in enumerate(groups):
        cx = x0 + (i % cols) * (tw + gap)
        cy = y0 + (i // cols) * (tile_h + gap)
        d.rounded_rectangle((cx, cy, cx + tw, cy + tile_h), radius=24, fill=(*_tint(g.avg, scale), 255))
        name = SHORT[g.name]
        nf, _ = _fit(d, name, "Bold", 30, tw - 36, 20)
        d.text((cx + 20, cy + 20), name, font=nf, fill=(255, 255, 255, 235))
        val = f"{'+' if g.avg >= 0 else '−'}{abs(g.avg):.1f}%"
        d.text((cx + 20, cy + 20 + 40), f"{len(g.quotes)} stocks", font=F("Medium", 18),
               fill=(255, 255, 255, 170))
        d.text((cx + 20, cy + tile_h - 78), val, font=F("Black", 54), fill=(255, 255, 255, 255))
    rows = (len(groups) + cols - 1) // cols
    return int(y0 + rows * (tile_h + gap))


def _header(d, label: str, right: str, y0: int = 64) -> None:
    f = F("Bold", 22)
    lw = sum(d.textlength(ch, font=f) + 3 for ch in label) - 3
    d.rounded_rectangle((PAD, y0, PAD + lw + 70, y0 + 52), radius=26, fill=a(VIOLET, 0.16),
                        outline=a(VIOLET, 0.55), width=2)
    d.ellipse((PAD + 22, y0 + 19, PAD + 36, y0 + 33), fill=a(VIOLET, 1))
    _spaced(d, (PAD + 50, y0 + 13), label, f, a(TEXT, 1), 3)
    rf = F("SemiBold", 24)
    d.text((SW - PAD - d.textlength(right, font=rf), y0 + 13), right, font=rf, fill=a(TEXT_2, 1))


# ---------- weekly carousel ----------

def cover(groups: list[Group], when: str, period: Period) -> Image.Image:
    color = UP if groups[0].avg >= abs(groups[-1].avg) else DOWN
    img = _background(color, SW, SH)
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, f"AI STOCKS · {period.tag}", when.upper())
    title = hook(groups)
    tf, size = _fit(d, title, "Black", 76, SW - 2 * PAD, 44)
    d.text((PAD, 160), title, font=tf, fill=a(TEXT, 1))
    d.text((PAD, 160 + size * 1.2), "Average move by sector, AI stocks", font=F("SemiBold", 32), fill=a(TEXT_2, 1))
    _heatmap(d, groups, PAD, 330, SW - 2 * PAD, 268)
    foot = "Swipe for every sector  →"
    ff = F("Bold", 30)
    d.text(((SW - d.textlength(foot, font=ff)) / 2, SH - 100), foot, font=ff, fill=a(TEXT, 1))
    return Image.alpha_composite(img, layer).convert("RGB")


def sector_slide(g: Group, n: int, total: int, when: str, period: Period) -> Image.Image:
    color = UP if g.avg >= 0 else DOWN
    img = _background(color, SW, SH)
    layer = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, f"SECTOR {n}/{total}", when.upper())
    nf, size = _fit(d, g.name, "Black", 72, SW - 2 * PAD, 40)
    d.text((PAD, 150), g.name, font=nf, fill=a(TEXT, 1))
    y = 150 + size * 1.2
    aw = _arrow(d, PAD + 4, y + 52, 50, g.avg >= 0, a(color, 1))
    d.text((PAD + aw + 22, y), f"{abs(g.avg):.1f}%", font=F("Black", 104), fill=a(color, 1))
    d.text((PAD + aw + 22 + d.textlength(f"{abs(g.avg):.1f}%", font=F("Black", 104)) + 24, y + 44),
           f"average {period.phrase}", font=F("SemiBold", 30), fill=a(TEXT_2, 1))
    y += 150

    # One row per stock, best to worst, bars from a zero line.
    rows = g.quotes
    row_h = min(88, int((SH - 130 - y) / max(len(rows), 1)) - 8)
    pos = max(max(q.pct for q in rows), 0)
    neg = max(-min(q.pct for q in rows), 0)
    from . import brand
    logos = brand.enabled()
    tx = 22 + (98 if logos else 0)             # ticker/name start
    price_r = 400 + (76 if logos else 0)       # price column (right edge)
    bx0, bx1 = PAD + price_r + 30, SW - PAD - 20
    room = 120
    rl, rr = (room if neg else 0), (room if pos else 0)
    px = ((bx1 - bx0) - rl - rr) / ((pos + neg) or 1)
    mid = bx0 + rl + neg * px
    for q in rows:
        marked = q is g.best or q is g.worst
        col = UP if q.pct >= 0 else DOWN
        d.rounded_rectangle((PAD, y, SW - PAD, y + row_h), radius=18,
                            fill=(255, 255, 255, 24 if marked else 12),
                            outline=(*col, 190) if marked else (255, 255, 255, 30), width=2 if marked else 1)
        cy = y + row_h / 2
        if logos:
            bh = min(48, row_h - 16)
            badge = brand.row_badge(q.ticker, int(bh * 1.65), bh, 12)
            layer.alpha_composite(badge, (PAD + 16, int(cy - bh / 2)))
        d.text((PAD + tx, cy - 30), q.ticker, font=F("ExtraBold", 28), fill=a(TEXT, 1))
        price = fmt_price(q.close, q.currency or "$")
        pf = F("Bold", 24)
        name_f, _ = _fit(d, q.name, "Medium", 18, price_r - tx - d.textlength(price, font=pf) - 14, 12)
        d.text((PAD + tx, cy + 4), q.name, font=name_f, fill=a(TEXT_3, 1))
        d.text((PAD + price_r - d.textlength(price, font=pf), cy - 15), price, font=pf, fill=a(TEXT, 1))
        d.line((mid, y + 12, mid, y + row_h - 12), fill=(255, 255, 255, 60), width=2)
        length = max(5, abs(q.pct) * px)
        label = f"{abs(q.pct):.1f}%"
        lf = F("Bold", 22)
        lw = 24 + d.textlength(label, font=lf)
        if q.pct >= 0:
            d.rounded_rectangle((mid, cy - 11, mid + length, cy + 11), radius=11, fill=a(col, 1))
            lx = mid + length + 10
        else:
            d.rounded_rectangle((mid - length, cy - 11, mid, cy + 11), radius=11, fill=a(col, 1))
            lx = mid - length - 10 - lw
        _arrow(d, lx, cy, 15, q.pct >= 0, a(col, 1))
        d.text((lx + 22, cy - 13), label, font=lf, fill=a(TEXT, 1))
        y += row_h + 8
    d.text((PAD, SH - 92), "Sector move = simple average of these stocks · Yahoo Finance · Not financial advice",
           font=F("Medium", 18), fill=a(TEXT_3, 1))
    if config.BRAND_HANDLE:
        hf = F("Bold", 22)
        d.text((SW - PAD - d.textlength(config.BRAND_HANDLE, font=hf), SH - 60), config.BRAND_HANDLE, font=hf,
               fill=a(TEXT_2, 1))
    return Image.alpha_composite(img, layer).convert("RGB")


def build_carousel(quotes: list[Quote], period: Period, out: Path) -> tuple[list[Path], list[Group]]:
    groups = group(quotes)
    when = story.date_range(quotes, period)
    slides_dir = out / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    first = slides_dir / "01.jpg"
    cover(groups, when, period).save(first, "JPEG", quality=92)
    paths.append(first)
    for i, g in enumerate(groups[:9], 1):
        p = slides_dir / f"{i + 1:02d}.jpg"
        sector_slide(g, i, min(len(groups), 9), when, period).save(p, "JPEG", quality=92)
        paths.append(p)
    return paths, groups


def carousel_caption(groups: list[Group], quotes: list[Quote], period: Period) -> str:
    when = story.date_range(quotes, period)
    best, worst = groups[0], groups[-1]
    sign = lambda v: "+" if v >= 0 else "−"  # noqa: E731
    lines = [f"📊 {hook(groups)}: AI stocks by sector, {period.phrase} ({when})", "",
             "Swipe for every sector 👉", ""]
    for g in groups:
        dot = "🟢" if g.avg > 0 else "🔴" if g.avg < 0 else "⚪"
        lines.append(f"{dot} {g.name}: {sign(g.avg)}{abs(g.avg):.1f}% avg · best {g.best.ticker} "
                     f"{sign(g.best.pct)}{abs(g.best.pct):.1f}% · worst {g.worst.ticker} "
                     f"{sign(g.worst.pct)}{abs(g.worst.pct):.1f}%")
    lines += ["", f"💬 {SHORT[best.name]} on top, {SHORT[worst.name]} at the bottom. Which sector are you watching next?",
              "🔔 Follow for the morning brief and the daily closing wraps.", "",
              "Closing prices from Yahoo Finance; sector moves are simple averages of the stocks shown. "
              "For information only, not investment advice.", "",
              f"#AIstocks #stockmarket {TAGS[best.name]} {TAGS[worst.name]}"]
    return "\n".join(lines)[:2200]


# ---------- daily heatmap Story ----------

def heatmap_story(quotes: list[Quote], day: date, out: Path, label: str = "AI STOCKS · SECTORS TODAY",
                  right: str = "", banner: str = "") -> Path:
    from .reel import H as RH, W as RW

    groups = group(quotes)
    color = UP if groups[0].avg >= abs(groups[-1].avg) else DOWN
    img = _background(color, RW, RH)
    layer = Image.new("RGBA", (RW, RH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    _header(d, label, right or day.strftime("%b %-d").upper(), y0=190)
    title = hook(groups)
    tf, size = _fit(d, title, "Black", 84, RW - 2 * PAD, 44)
    d.text((PAD, 300), title, font=tf, fill=a(TEXT, 1))
    d.text((PAD, 300 + size * 1.2), "Average move by sector", font=F("SemiBold", 36), fill=a(TEXT_2, 1))
    y = _heatmap(d, groups, PAD, 470, RW - 2 * PAD, 300)
    d.text((PAD, y + 10), "Sector move = simple average of its stocks · Not financial advice",
           font=F("Medium", 22), fill=a(TEXT_3, 1))
    text = banner or (f"Today's Reel is on {config.BRAND_HANDLE}" if config.BRAND_HANDLE
                      else "Today's Reel is on our profile")
    f = F("Bold", 34)
    w = d.textlength(text, font=f) + 96
    x0 = (RW - w) / 2
    d.rounded_rectangle((x0, 1660, x0 + w, 1744), radius=42, fill=(*color, 235))
    d.text((x0 + 48, 1681), text, font=f, fill=(8, 10, 24, 255))
    Image.alpha_composite(img, layer).convert("RGB").save(out, "JPEG", quality=92)
    return out
