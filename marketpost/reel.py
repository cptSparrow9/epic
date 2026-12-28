"""Render the daily post as a short vertical video (Reel): 1080x1920, 30 fps, 9 s.

Storyboard
  0.0 s      hook already on screen: label, "<Company> <verb>", the big %, mood line, tally
  0.5-2.6 s  scoreboard: rows slide in one by one, bars grow, % labels count up
  2.9 s      headline fades in; everything holds so people can read it
  6.6-9 s    end card: follow prompt
Soft synthesized plucks mark each step (no third-party music).
"""
from __future__ import annotations

import math
import subprocess
import tempfile
import textwrap
import wave
from datetime import date
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config, story
from .image import BG_BOTTOM, BG_TOP, DOWN, FONT_DIR, TEXT, TEXT_2, TEXT_3, UP, VIOLET
from .market import DAY, Period, Quote, fmt_price
from .themes import AI, Theme
from .news import Headline

W, H = 1080, 1920
FPS = 30
DURATION = 9.0
PAD = 90
CW = W - 2 * PAD            # content width (keeps clear of the Reels side buttons)
THUMB_MS = 5000             # frame used as the cover: full scoreboard + headline

# The hook is fully visible on the very first frame (people decide in under a second);
# the rows animate in right after. Short (9 s) so more people watch to the end and replay.
ROW_START, ROW_GAP_T, ROW_ANIM = 0.5, 0.25, 0.6
HEADLINE_T = 2.9
OUTRO_T = 6.6


def F(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Montserrat-{weight}.ttf"), int(size))


def ease(x: float) -> float:
    """Ease-out cubic, clamped to 0..1."""
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def prog(t: float, start: float, dur: float) -> float:
    return ease((t - start) / dur)


def a(c, alpha: float):
    return (*c, int(max(0, min(1, alpha)) * 255))


# ---------- static background ----------

def _background(color, w: int = W, h: int = H) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(0.7 * yy / h + 0.3 * xx / w, 0, 1)[..., None]
    arr = (np.array(BG_TOP) * (1 - t) + np.array(BG_BOTTOM) * t).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(18, h, 36):
        for x in range(18, w, 36):
            d.ellipse((x - 1.4, y - 1.4, x + 1.4, y + 1.4), fill=(255, 255, 255, 16))
    img = Image.alpha_composite(img, layer)

    for (cx, cy, r, c, al) in [(w - 200, h * 0.22, 420, color, 80), (140, h * 0.88, 380, VIOLET, 60)]:
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*c, al))
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(r * 0.45)))
    return img


# ---------- helpers ----------

def _arrow(d, x, cy, size, up, fill) -> float:
    w, h = size, size * 0.86
    pts = ([(x, cy + h / 2), (x + w, cy + h / 2), (x + w / 2, cy - h / 2)] if up
           else [(x, cy - h / 2), (x + w, cy - h / 2), (x + w / 2, cy + h / 2)])
    d.polygon(pts, fill=fill)
    return w


def _fit(d, text, weight, max_size, max_w, min_size=36):
    size = max_size
    while size > min_size and d.textlength(text, font=F(weight, size)) > max_w:
        size -= 2
    return F(weight, size), size


def _spaced(d, xy, text, f, fill, spacing) -> float:
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + spacing
    return x - xy[0] - spacing


# ---------- one frame ----------

class Scene:
    def __init__(self, quotes: list[Quote], headline: Headline | None, day: date, period: Period,
                 theme: Theme = AI, universe: list[Quote] | None = None):
        self.theme = theme
        self.q = quotes
        self.universe = universe or quotes
        self.headline = headline
        self.day = day
        self.period = period
        self.lead = story.leader(quotes)
        self.h = story.hook(quotes, period, theme, self.universe)
        self.color = UP if self.h.pct >= 0 else DOWN
        self.bg = _background(self.color)
        self.subject, self.figure, self.mood = self.h.subject, self.h.figure, self.h.mood
        self.ups, self.downs = story.tally(self.universe)

        # Bar geometry, shared by all frames.
        self.row_h = {5: 96, 4: 110}.get(len(quotes), 124)
        self.row_gap = 12
        x0 = PAD
        from . import brand
        # Logo cards (or ticker badges) at the start of each row, made once per Reel.
        self.badges = {q.symbol: brand.row_badge(q.ticker or q.symbol, 92, 56, 14) for q in quotes} \
            if brand.enabled() else {}
        self.tx = 24 + (112 if self.badges else 0)          # ticker/name start
        self.price_r = 330 + (90 if self.badges else 0)     # price column (right edge)
        self.bar_x0, self.bar_x1 = x0 + self.price_r + 30, x0 + CW - 20
        room = 128
        pos_max = max(max(q.pct for q in quotes), 0)
        neg_max = max(-min(q.pct for q in quotes), 0)
        room_l = room if neg_max else 0
        room_r = room if pos_max else 0
        self.px_per_pct = ((self.bar_x1 - self.bar_x0) - room_l - room_r) / ((pos_max + neg_max) or 1)
        self.mid = self.bar_x0 + room_l + neg_max * self.px_per_pct

    def frame(self, t: float) -> Image.Image:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        self._header(d, t)
        self._hook(d, t)
        y = self._rows(d, t)
        y = self._news(d, t, y)
        f = F("Medium", 22)
        d.text((PAD, y + 22), "Prices: Yahoo Finance · Not financial advice", font=f,
               fill=a(TEXT_3, prog(t, HEADLINE_T, 0.6)))
        img = Image.alpha_composite(self.bg, layer)
        if t >= OUTRO_T:
            img = self._outro(img, t)
        return img.convert("RGB")

    def _header(self, d, t):
        al = 1.0  # on screen from the first frame
        f = F("Bold", 24)
        label = f"{self.theme.label} · {self.period.tag}".upper()
        lw = sum(d.textlength(ch, font=f) + 3 for ch in label) - 3
        x0, y0 = PAD, 190
        d.rounded_rectangle((x0, y0, x0 + lw + 76, y0 + 56), radius=28, fill=a(VIOLET, 0.16 * al),
                            outline=a(VIOLET, 0.55 * al), width=2)
        d.ellipse((x0 + 24, y0 + 20, x0 + 40, y0 + 36), fill=a(VIOLET, al))
        _spaced(d, (x0 + 54, y0 + 14), label, f, a(TEXT, al), 3)
        if self.period.key == "day":
            txt = self.day.strftime("%b %-d, %Y").upper()
        else:
            txt = story.date_range(self.q, self.period).upper()
        df = F("SemiBold", 26)
        d.text((W - PAD - d.textlength(txt, font=df), y0 + 14), txt, font=df, fill=a(TEXT_2, al))

    def _hook(self, d, t):
        # Everything in the hook is on screen from the first frame; the big number
        # gives a short "pop" (slightly larger, settling in the first 0.35 s).
        p = 1.0
        f1, size1 = _fit(d, self.subject, "Black", 96, CW)
        d.text((PAD, 330), self.subject, font=f1, fill=a(TEXT, p))

        y = 330 + size1 * 1.15
        al = 1.0
        pop = 1 + 0.08 * (1 - prog(t, 0.0, 0.35))
        aw = _arrow(d, PAD + 6, y + 104, 86, self.h.pct >= 0, a(self.color, al))
        d.text((PAD + aw + 34, y - 8 - 10 * (pop - 1) * 10), self.figure, font=F("Black", int(196 * pop)),
               fill=a(self.color, al))

        pm = 1.0
        mf, _ = _fit(d, self.mood, "SemiBold", 46, CW)
        my = y + 236
        d.text((PAD, my), self.mood, font=mf, fill=a(TEXT_2, pm))

        # Tally chip under the mood line.
        pc = 1.0
        cf = F("Bold", 28)
        cy = my + 78
        parts = [(f"{self.ups} up", UP, True), (f"{self.downs} down", DOWN, False)]
        cw = 30 + sum(d.textlength(s, font=cf) + 50 for s, _, _ in parts)
        d.rounded_rectangle((PAD, cy, PAD + cw, cy + 64), radius=32, fill=(255, 255, 255, int(18 * pc)),
                            outline=(255, 255, 255, int(46 * pc)), width=2)
        x = PAD + 24
        for s, col, up in parts:
            x += _arrow(d, x, cy + 32, 22, up, a(col, pc)) + 12
            d.text((x, cy + 16), s, font=cf, fill=a(TEXT, pc))
            x += d.textlength(s, font=cf) + 34
        self.rows_top = int(cy + 64 + 44)

    def _rows(self, d, t) -> int:
        tf, nf, pf, lf = F("ExtraBold", 34), F("Medium", 21), F("Bold", 30), F("Bold", 28)
        y = self.rows_top
        x0, x1 = PAD, PAD + CW
        for i, q in enumerate(self.q):
            start = ROW_START + ROW_GAP_T * i
            ps = prog(t, start, 0.35)
            if ps <= 0:
                y += self.row_h + self.row_gap
                continue
            dx = -60 * (1 - ps)
            up = q.pct >= 0
            col = UP if up else DOWN
            is_lead = q is self.lead
            d.rounded_rectangle((x0 + dx, y, x1 + dx, y + self.row_h), radius=24,
                                fill=(255, 255, 255, int((24 if is_lead else 14) * ps)),
                                outline=a(col, 0.8 * ps) if is_lead else (255, 255, 255, int(34 * ps)),
                                width=3 if is_lead else 2)
            cy = y + self.row_h / 2
            badge = self.badges.get(q.symbol)
            if badge is not None:
                b = badge.copy()
                b.putalpha(b.getchannel("A").point(lambda v, k=ps: int(v * k)))
                d._image.alpha_composite(b, (int(x0 + 20 + dx), int(cy - 28)))
            d.text((x0 + self.tx + dx, cy - 36), q.ticker or q.symbol, font=tf, fill=a(TEXT, ps))
            price = fmt_price(q.close, q.currency or self.theme.currency)
            price_left = x0 + self.price_r - d.textlength(price, font=pf)
            # Long names ("JPMorgan Chase") shrink so they never touch the price.
            room = price_left - (x0 + self.tx) - 14
            name, size = q.label, 21
            while size > 15 and d.textlength(name, font=F("Medium", size)) > room:
                size -= 1
            nf_fit = F("Medium", size)
            while d.textlength(name, font=nf_fit) > room and len(name) > 4:
                name = name[:-2].rstrip() + "…"
            d.text((x0 + self.tx + dx, cy + 6), name, font=nf_fit, fill=a(TEXT_3, ps))
            d.text((price_left + dx, cy - 19), price, font=pf, fill=a(TEXT, ps))

            pb = prog(t, start + 0.1, ROW_ANIM)
            mid = self.mid + dx
            d.line((mid, y + 18, mid, y + self.row_h - 18), fill=(255, 255, 255, int(60 * ps)), width=2)
            length = max(6, abs(q.pct) * self.px_per_pct * pb)
            label = f"{abs(q.pct) * pb:.2f}%"
            lw = 20 + 10 + d.textlength(label, font=lf)
            if up:
                d.rounded_rectangle((mid, cy - 15, mid + length, cy + 15), radius=15, fill=a(col, ps))
                lx = mid + length + 16
            else:
                d.rounded_rectangle((mid - length, cy - 15, mid, cy + 15), radius=15, fill=a(col, ps))
                lx = mid - length - 16 - lw
            _arrow(d, lx, cy, 20, up, a(col, ps))
            d.text((lx + 30, cy - 18), label, font=lf, fill=a(TEXT, ps))
            y += self.row_h + self.row_gap
        return y - self.row_gap

    def _news(self, d, t, top) -> int:
        """Returns the y just below the headline block (or the rows if none)."""
        if not self.headline:
            return top
        wrapped = textwrap.wrap(self.headline.title, width=44)
        lines = wrapped[:3]
        end = int(top + 36 + 40 + 46 * len(lines))
        p = prog(t, HEADLINE_T, 0.5)
        if p <= 0:
            return end
        y = top + 36 + 20 * (1 - p)
        lf = F("Bold", 22)
        w = _spaced(d, (PAD, y), "IN THE NEWS", lf, a(VIOLET, p), 3)
        d.text((PAD + w + 16, y), f"·  {self.headline.source.upper()}", font=lf, fill=a(TEXT_3, p))
        y += 40
        hf = F("Bold", 36)
        if len(wrapped) > 3:
            lines[-1] = lines[-1].rstrip(" .,;:") + "…"
        for line in lines:
            d.text((PAD, y), line, font=hf, fill=a(TEXT, p))
            y += 46
        return end

    def _outro(self, img, t):
        p = prog(t, OUTRO_T, 0.45)
        img = img.filter(ImageFilter.GaussianBlur(22 * p))
        dim = Image.new("RGBA", (W, H), (8, 10, 24, int(205 * p)))
        img = Image.alpha_composite(img, dim)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pt = prog(t, OUTRO_T + 0.25, 0.5)
        cy = 720 + 30 * (1 - pt)

        def centered(text, f, y, fill):
            d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)

        centered("Follow", F("Black", 120), cy, a(TEXT, pt))
        handle = config.BRAND_HANDLE
        if handle:
            hf, _ = _fit(d, handle, "ExtraBold", 72, CW)
            centered(handle, hf, cy + 150, a(self.color, pt))
            centered("for daily AI-stock, bank & crypto wraps", F("SemiBold", 38), cy + 250, a(TEXT_2, pt))
        else:
            centered("for daily AI-stock, bank & crypto wraps", F("SemiBold", 40), cy + 160, a(TEXT_2, pt))
        centered("Not financial advice", F("Medium", 24), cy + 360, a(TEXT_3, pt))
        return Image.alpha_composite(img, layer)


# ---------- sound ----------

def _sound(path: Path, n_rows: int, has_headline: bool, row_start: float = ROW_START,
           row_gap: float = ROW_GAP_T, headline_t: float = HEADLINE_T, outro_t: float = OUTRO_T,
           duration: float = DURATION, scale: float = 1.0) -> None:
    """scale stretches every cue time (for voiced Reels, which run longer)."""
    row_start, row_gap, headline_t, outro_t = (row_start * scale, row_gap * scale, headline_t * scale,
                                               outro_t * scale)
    """Soft plucks on each step, rising through a pentatonic scale."""
    sr = 44100
    n = int(sr * duration)
    out = np.zeros(n, dtype=np.float32)
    notes = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66, 1318.5]  # C5 D5 E5 G5 A5 C6 D6 E6

    def pluck(t0: float, freq: float, vol: float = 0.22, decay: float = 7.0):
        i0 = int(t0 * sr)
        length = int(sr * 0.9)
        tt = np.arange(length) / sr
        tone = (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(4 * np.pi * freq * tt)) * np.exp(-decay * tt)
        tone *= np.minimum(1, tt * 200)  # tiny attack, no click
        end = min(n, i0 + length)
        out[i0:end] += vol * tone[: end - i0]

    def whoosh(t0: float, dur: float = 0.5, vol: float = 0.05):
        i0 = int(t0 * sr)
        length = int(sr * dur)
        noise = np.random.default_rng(7).standard_normal(length).astype(np.float32)
        noise = np.convolve(noise, np.ones(40) / 40, mode="same")  # soften
        env = np.sin(np.linspace(0, np.pi, length)) ** 2
        end = min(n, i0 + length)
        out[i0:end] += vol * (noise * env)[: end - i0]

    pluck(0.02, notes[2], 0.26)   # the hook is on screen from frame 1
    for i in range(n_rows):
        pluck(row_start + row_gap * i, notes[min(i + 1, len(notes) - 1)], 0.18)
    if has_headline:
        pluck(headline_t, notes[4], 0.16)
    whoosh(outro_t, 0.6, 0.06)
    for k, f in enumerate([notes[3], notes[5], notes[7]]):  # little arpeggio on the end card
        pluck(outro_t + 0.3 + 0.12 * k, f, 0.18, 5.0)

    out = np.clip(out, -0.95, 0.95)
    pcm = (out * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).ravel()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(stereo.tobytes())


# ---------- encode ----------

def render(quotes: list[Quote], headline: Headline | None, day: date, out: Path,
           period: Period = DAY, theme: Theme = AI, universe: list[Quote] | None = None,
           voice_script: str | None = None) -> bool:
    """Renders the Reel; returns True if it was narrated."""
    scene = Scene(quotes, headline, day, period, theme, universe)
    if voice_script:
        from . import voice
        return voice.render(scene.frame, out,
                            lambda wav, dur: _sound(wav, len(quotes), headline is not None, duration=dur,
                                                    scale=dur / DURATION),
                            voice_script, DURATION, OUTRO_T)
    encode(scene.frame, out, lambda wav: _sound(wav, len(quotes), headline is not None))
    return False


def encode(frame_fn, out: Path, make_sound, duration: float = DURATION) -> Path:
    """Render frame_fn(t) for every frame, add the sound make_sound(wav_path) writes, encode MP4."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "sound.wav"
        make_sound(wav)
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-r", str(FPS), "-g", str(FPS * 2),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-shortest", "-movflags", "+faststart", str(out),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(duration * FPS)):
            proc.stdin.write(frame_fn(i / FPS).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed to encode the reel")
    return out


def cover_frame(quotes: list[Quote], headline: Headline | None, day: date, out: Path,
                period: Period = DAY, theme: Theme = AI) -> Path:
    """Still of the finished scoreboard, handy for previews."""
    Scene(quotes, headline, day, period, theme).frame(THUMB_MS / 1000).save(out, "JPEG", quality=92)
    return out


def story_image(quotes: list[Quote], headline: Headline | None, day: date, out: Path,
                period: Period = DAY, theme: Theme = AI, universe: list[Quote] | None = None) -> Path:
    """A 1080x1920 Story: the finished scoreboard plus a pointer to the profile."""
    scene = Scene(quotes, headline, day, period, theme, universe)
    img = scene.frame(THUMB_MS / 1000).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    handle = config.BRAND_HANDLE
    text = f"Today's Reel is on {handle}" if handle else "Today's Reel is on our profile"
    f = F("Bold", 34)
    tw = d.textlength(text, font=f)
    w, h = tw + 96, 84
    x0, y0 = (W - w) / 2, 1660   # above the Story reply bar
    color = scene.color
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=42, fill=(*color, 235))
    d.text((x0 + 48, y0 + 21), text, font=f, fill=(8, 10, 24, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, layer).convert("RGB").save(out, "JPEG", quality=92)
    return out
