"""AI voiceover for Reels (A/B test): a short script from the post's data, read by a
free, open-source Piper voice, mixed over the sound cues, with big on-screen captions.

VOICE: "never" (default; silent Reels reached twice as many people in the test), "ab" (about half of Reels, alternating by day and theme) or "always".
Voiced posts say so in the caption ("🎙️ Narrated by an AI voice"), which is also how
the weekly report compares voiced and silent Reels.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import wave
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import config

VOICE_NAME = os.environ.get("VOICE_MODEL") or "en_US-amy-medium"   # "or": GitHub passes unset variables as ""
VOICE_URL = ("https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/"
             "{speaker}/{quality}/{name}.{ext}")
CACHE = Path(os.environ.get("VOICE_CACHE") or Path.home() / ".cache" / "marketpost" / "voices")
DISCLOSURE = "🎙️ Narrated by an AI voice."
THEME_ORDER = ["morning", "ai", "banks", "crypto", "breaking", "burry", "musk", "trump"]


# ---------- A/B ----------

def should_voice(theme_key: str, day: date) -> bool:
    mode = (os.environ.get("VOICE") or "never").strip().lower()
    if mode in ("always", "on", "true"):
        return True
    if mode in ("never", "off", "false"):
        return False
    idx = THEME_ORDER.index(theme_key) if theme_key in THEME_ORDER else 0
    return (day.toordinal() + idx) % 2 == 0


def disclose(caption_text: str) -> str:
    """Add the AI-voice note just above the hashtags (the last line)."""
    lines = caption_text.rstrip().split("\n")
    return "\n".join(lines[:-1] + [DISCLOSURE, ""] + lines[-1:]) if len(lines) > 1 else caption_text + "\n" + DISCLOSURE


# ---------- text for speech ----------

def speakable(text: str) -> str:
    t = text
    t = re.sub(r"\$(\d[\d,.]*)\s*(billion|million|trillion)", r"\1 \2 dollars", t, flags=re.I)
    t = re.sub(r"\$(\d[\d,.]*)", r"\1 dollars", t)
    t = t.replace("%", " percent").replace("&", " and ").replace("S and P", "S and P")
    t = re.sub(r"[“”\"'‘’]", "", t)
    t = t.replace("·", ",").replace("—", ",").replace("–", " to ").replace("−", "minus ")
    t = re.sub(r"\(([A-Z]{1,5})\)", "", t)          # drop "(NBIS)"-style tickers
    t = re.sub(r"\s+", " ", t).strip()
    return t


def short(text: str, words: int = 18) -> str:
    w = text.split()
    return " ".join(w[:words]) + ("…" if len(w) > words else "")


def pct_words(p: float) -> str:
    v = abs(p)
    return f"{v:.1f} percent" if v < 10 else f"{v:.0f} percent"


# ---------- synthesis ----------

def _model() -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    onnx = CACHE / f"{VOICE_NAME}.onnx"
    cfg = CACHE / f"{VOICE_NAME}.onnx.json"
    _, speaker, quality = VOICE_NAME.split("-", 2)
    for path, ext in ((onnx, "onnx"), (cfg, "onnx.json")):
        if not path.exists():
            url = VOICE_URL.format(speaker=speaker, quality=quality, name=VOICE_NAME, ext=ext)
            print(f"  downloading voice {path.name}…")
            urllib.request.urlretrieve(url, path)
    return onnx


def synth(text: str) -> tuple[np.ndarray, int]:
    """Speech for text: (float32 mono samples, sample rate)."""
    model = _model()
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "v.wav"
        speed = "0.84" if "amy" in VOICE_NAME else "0.92"   # Amy speaks slowly: a little faster
        subprocess.run([sys.executable, "-m", "piper", "-m", str(model), "-f", str(wav_path),
                        "--length-scale", speed, "--sentence-silence", "0.12"],
                       input=text.encode(), check=True, capture_output=True)
        with wave.open(str(wav_path)) as w:
            sr = w.getframerate()
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return data, sr


def mix_into(wav_path: Path, voice: np.ndarray, voice_sr: int, start: float = 0.25, cue_gain: float = 0.45) -> None:
    """Mix the voice over the sound-cue track already written at wav_path (stereo 44.1 kHz)."""
    with wave.open(str(wav_path)) as w:
        sr, n = w.getframerate(), w.getnframes()
        cues = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32).reshape(-1, 2) / 32768
    t_src = np.arange(len(voice)) / voice_sr
    t_dst = np.arange(int(len(voice) * sr / voice_sr)) / sr
    v = np.interp(t_dst, t_src, voice).astype(np.float32) * 0.95
    out = cues * cue_gain
    i0 = int(start * sr)
    end = min(len(out), i0 + len(v))
    out[i0:end, 0] += v[: end - i0]
    out[i0:end, 1] += v[: end - i0]
    out = np.clip(out, -0.98, 0.98)
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


# ---------- captions ----------

def phrases(text: str, max_words: int = 6) -> list[str]:
    """Caption phrases: split at sentence ends and commas, then into chunks of at most
    max_words, balanced so no phrase is left with one or two dangling words."""
    parts = []
    for clause in re.split(r"(?<=[.!?,])\s+", text.strip()):
        words = clause.split()
        if not words:
            continue
        n = -(-len(words) // max_words)            # number of chunks needed
        size = -(-len(words) // n)                  # even chunk size
        for i in range(0, len(words), size):
            parts.append(" ".join(words[i:i + size]))
    return parts


def caption_track(text: str, start: float, length: float) -> list[tuple[float, float, str]]:
    """(from, to, phrase), timed by each phrase's share of the characters."""
    ps = phrases(text)
    total = sum(len(p) for p in ps) or 1
    out, t = [], start
    for p in ps:
        d = length * len(p) / total
        out.append((t, t + d, p))
        t += d
    return out


def draw_caption(img: Image.Image, phrase: str, y: int = 1615) -> Image.Image:
    """Caption band below the post's content, above Instagram's own caption area."""
    from .reel import F, W

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = F("ExtraBold", 50)
    tw = d.textlength(phrase, font=f)
    while tw > W - 160 and f.size > 30:
        f = F("ExtraBold", f.size - 2)
        tw = d.textlength(phrase, font=f)
    x0 = (W - tw) / 2 - 30
    d.rounded_rectangle((x0, y, x0 + tw + 60, y + f.size + 36), radius=24, fill=(8, 10, 24, 215))
    d.text((x0 + 30, y + 14), phrase, font=f, fill=(255, 255, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


# ---------- render ----------

def render(frame_fn, out: Path, make_sound, script: str, base_duration: float, outro_at: float) -> bool:
    """A voiced Reel: the scene stretched to fit the narration, captions until the end card.
    Returns True if it was voiced; if speech fails, makes the normal silent Reel instead."""
    from .reel import encode

    text = speakable(script)
    try:
        voice, vsr = synth(text)
    except Exception as exc:   # never lose the post over the voice
        print(f"  ! voiceover failed ({exc}); making the silent Reel instead")
        encode(frame_fn, out, lambda wav: make_sound(wav, base_duration), base_duration)
        return False
    vlen = len(voice) / vsr
    duration = float(min(14.0, max(base_duration, vlen + 1.6)))
    stretch = base_duration / duration                  # scene time = real time x stretch
    outro_real = outro_at / stretch
    track = caption_track(text, 0.25, min(vlen, outro_real - 0.3))
    print(f"  voiceover: {vlen:.1f} s of speech, Reel {duration:.1f} s")

    def frame(t: float):
        img = frame_fn(t * stretch)
        if t < outro_real:
            for a, b, p in track:
                if a <= t < b:
                    return draw_caption(img, p)
        return img

    def sound(wav: Path):
        make_sound(wav, duration)
        mix_into(wav, voice, vsr)

    encode(frame, out, sound, duration)
    return True


# ---------- scripts for each kind of post ----------

def script_for_theme(h, quotes, theme, period) -> str:
    """Hook, then the next two movers, then a follow line."""
    from . import story

    if h.quiet:
        body = f"{h.subject}. The average move was {h.figure}. Biggest: {h.biggest}."
    else:
        lead = story.leader(quotes)
        others = sorted([q for q in quotes if q is not lead], key=lambda q: abs(q.pct), reverse=True)[:2]
        extra = ", ".join(f"{q.name} {'up' if q.pct >= 0 else 'down'} {pct_words(q.pct)}" for q in others)
        body = f"{h.subject} {pct_words(h.pct if h.pct else lead.pct)} {h.mood}." + (f" {extra}." if extra else "")
    return f"{body} Follow for the daily wrap."


def script_for_morning(subject: str, lead_pct: float, movers) -> str:
    big = max(movers, key=lambda q: abs(q.pct)) if movers else None
    line = f"Good morning. {subject}, with S&P futures {'up' if lead_pct >= 0 else 'down'} {pct_words(lead_pct)}."
    if big:
        line += f" {big.name} is {'up' if big.pct >= 0 else 'down'} {pct_words(big.pct)} before the bell."
    return line + " Follow for the closing wrap."


def script_for_headline(label: str, headline: str, move: str = "") -> str:
    return f"{label}. {move + ' ' if move else ''}{short(headline)}. Follow for more."
