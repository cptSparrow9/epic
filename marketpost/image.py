"""Draw the 1080x1080 post image."""
from __future__ import annotations

import io
import textwrap
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from . import config  # noqa: E402
from .market import IndexClose  # noqa: E402
from .news import Headline  # noqa: E402

SIZE = 1080
PAD = 72

BG = "#12161c"
CARD = "#1c222b"
TEXT = "#efefef"
TEXT_2 = "#9c9c9c"
GRID = "#2c333d"
UP = "#0aac23"
DOWN = "#eb6263"

_FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(_FONT_DIR / name), size)


def _move_text(ix: IndexClose) -> tuple[str, str]:
    arrow = "▲" if ix.change >= 0 else "▼"
    color = UP if ix.change >= 0 else DOWN
    return f"{arrow} {abs(ix.pct):.2f}%   {ix.change:+,.2f}", color


def _chart(indices: list[IndexClose], width: int, height: int) -> Image.Image:
    """One axis: each index as % change from the first day shown."""
    dpi = 100
    fig, ax = plt.subplots(figsize=(width / dpi, height / dpi), dpi=dpi)
    fig.patch.set_facecolor(CARD)
    ax.set_facecolor(CARD)

    ends = []
    for ix in indices:
        base = ix.history[0][1]
        xs = list(range(len(ix.history)))
        ys = [(c / base - 1) * 100 for _, c in ix.history]
        ax.plot(xs, ys, color=ix.color, linewidth=3.2, solid_capstyle="round")
        ax.scatter([xs[-1]], [ys[-1]], s=70, color=ix.color, edgecolors=CARD, linewidths=2, zorder=3)
        ends.append((xs[-1], ys[-1], ix))

    # Direct labels at the line ends, nudged apart if they would overlap.
    ends.sort(key=lambda e: e[1])
    lo, hi = ax.get_ylim()
    min_gap = (hi - lo) * 0.12
    placed = []
    for x, y, ix in ends:
        ly = y if not placed or y - placed[-1] >= min_gap else placed[-1] + min_gap
        placed.append(ly)
        ax.text(x + 0.7, ly, f"{ix.name} {y:+.1f}%", va="center", fontsize=15,
                color=TEXT, fontweight="bold", clip_on=False)

    ax.axhline(0, color=TEXT_2, linewidth=1, linestyle=(0, (4, 4)), zorder=1)
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.tick_params(colors=TEXT_2, labelsize=13, length=0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
    first, last = indices[0].history[0][0], indices[0].history[-1][0]
    n = len(indices[0].history) - 1
    ax.set_xticks([0, n])
    ax.set_xticklabels([first.strftime("%b %-d"), last.strftime("%b %-d")])
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_xlim(-0.3, n + 7)  # room on the right for labels
    fig.subplots_adjust(left=0.08, right=0.98, top=0.95, bottom=0.12)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=CARD)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _rounded(draw: ImageDraw.ImageDraw, box, fill, radius: int = 24) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def render(indices: list[IndexClose], headline: Headline | None, day: date, out: Path) -> Path:
    img = Image.new("RGB", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)

    # Header
    d.text((PAD, PAD), config.BRAND_NAME, font=font(40, bold=True), fill=TEXT)
    date_txt = day.strftime("%a, %b %-d, %Y")
    f = font(28)
    d.text((SIZE - PAD - d.textlength(date_txt, font=f), PAD + 8), date_txt, font=f, fill=TEXT_2)
    d.text((PAD, PAD + 54), "S&P 500 and TSX daily wrap", font=font(26), fill=TEXT_2)

    # Index cards
    top = 190
    gap = 24
    card_w = (SIZE - 2 * PAD - gap) // 2
    card_h = 210
    for i, ix in enumerate(indices):
        x0 = PAD + i * (card_w + gap)
        _rounded(d, (x0, top, x0 + card_w, top + card_h), CARD)
        d.ellipse((x0 + 32, top + 38, x0 + 50, top + 56), fill=ix.color)
        d.text((x0 + 64, top + 30), ix.name, font=font(30, bold=True), fill=TEXT)
        d.text((x0 + 32, top + 80), f"{ix.close:,.2f}", font=font(54, bold=True), fill=TEXT)
        move, color = _move_text(ix)
        d.text((x0 + 32, top + 152), move, font=font(28, bold=True), fill=color)
        if ix.as_of != day:
            d.text((x0 + card_w - 32 - d.textlength("closed today", font=font(20)), top + 38),
                   "closed today", font=font(20), fill=TEXT_2)

    # Chart
    chart_top = top + card_h + gap
    chart_h = 330 if headline else 560
    _rounded(d, (PAD, chart_top, SIZE - PAD, chart_top + chart_h), CARD)
    d.text((PAD + 32, chart_top + 24), "Past month, % change", font=font(22), fill=TEXT_2)
    chart = _chart(indices, SIZE - 2 * PAD - 32, chart_h - 76)
    img.paste(chart, (PAD + 16, chart_top + 62))

    # Headline
    if headline:
        y = chart_top + chart_h + 40
        d.text((PAD, y), "IN THE NEWS", font=font(22, bold=True), fill=TEXT_2)
        y += 38
        hf = font(34, bold=True)
        lines = textwrap.wrap(headline.title, width=46)[:3]
        if len(textwrap.wrap(headline.title, width=46)) > 3:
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
