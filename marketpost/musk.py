"""Musk & Grok Watch: news about Elon Musk and his companies (Tesla, SpaceX, xAI / Grok).

Posts when at least 2 outlets covered the same subject in the last 24 hours and the
headline shown is from a trusted outlet and is *about* Musk or one of his companies
(the name near the start, not a passing mention). Adds today's Tesla move and any other
followed stocks the headlines name. At most one post a day, each story once.

It covers companies and products; people other than Musk appear only when the news
itself names them (e.g. the engineers credited for a Grok launch).
"""
from __future__ import annotations

import calendar
import json
import re
import time as _time
from datetime import datetime
from pathlib import Path

import feedparser
import requests

from . import config, news, themes
from .breaking import ET, HEADERS, MIN_OUTLETS, Item, MacroScene, MacroStory, _domain, _write_outputs
from .burry import _mentioned, _tiles, _uid

SUBJECTS = (r"\bmusk\b", r"\belon\b", r"\btesla\b", r"\bspacex\b", r"\bspacexai\b", r"\bxai\b", r"\bgrok\b",
            r"\bstarlink\b", r"\bneuralink\b", r"\boptimus\b", r"\brobotaxi\b", r"\bcybercab\b")
FEEDS = (
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=TSLA&region=US&lang=en-US",
    "https://www.cnbc.com/id/19854910/device/rss/rss.html",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    "https://feeds.content.dowjones.io/public/rss/RSSWSJD",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
)


def _about(title: str) -> bool:
    """The subject appears early in the headline (it's what the story is about)."""
    low = title.lower()
    hits = [m.start() for p in SUBJECTS for m in [re.search(p, low)] if m]
    return bool(hits) and min(hits) <= 30


def _items(hours: float = 24) -> list[Item]:
    now = _time.time()
    out, seen = [], set()
    for url in FEEDS:
        try:
            f = feedparser.parse(requests.get(url, headers=HEADERS, timeout=15).content)
        except Exception as exc:
            print(f"  ! feed: {exc}")
            continue
        for e in f.entries:
            title = news._clean(e.get("title", ""))
            parsed = e.get("published_parsed") or e.get("updated_parsed")
            if not title or not parsed or title in seen:
                continue
            ts = calendar.timegm(parsed)
            low = title.lower()
            if now - ts > hours * 3600 or not any(re.search(p, low) for p in SUBJECTS):
                continue
            if any(re.search(p, low) for p in news.BLOCK_PATTERNS):
                continue
            seen.add(title)
            out.append(Item(title, _domain(e.get("link", "")), e.get("link", ""), ts))
    return sorted(out, key=lambda it: (it.trusted and _about(it.title), _about(it.title), it.trusted, it.published),
                  reverse=True)


def find(now: datetime, existing: str):
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    lines = existing.splitlines()
    if any(line.startswith(f"posts/{today}-musk-") and line.endswith(".done") for line in lines):
        print("Already posted Musk & Grok Watch today.")
        return None, ""
    done_ids = {line.split("-musk-")[1].split("-")[0] for line in lines if "-musk-" in line and line.endswith(".done")}
    items = _items()
    about = [it for it in items if _about(it.title)]
    outlets = sorted({it.source for it in about})
    print(f"  {len(about)} headlines about Musk / his companies from {len(outlets)} outlets")
    if len(outlets) < MIN_OUTLETS or not about or not about[0].trusted:
        return None, ""
    uid = "NEWS" + _uid(about[0].title)
    if uid in done_ids:
        print("  That story was already posted.")
        return None, ""
    tsla = next(a for a in themes.AI.assets if a.ticker == "TSLA")
    named = [a for a in _mentioned([it.title for it in about[:5]]) if a.ticker != "TSLA"]
    st = MacroStory("MUSK", "Musk & Grok Watch", "#elonmusk #tesla", about, outlets, now,
                    _tiles([tsla] + named[:2], now))
    return st, uid


def caption(st: MacroStory) -> str:
    lead = st.lead
    parts = [f"🛰️ Musk & Grok Watch: {lead.title} ({lead.source})", ""]
    second = next((it for it in st.items[1:] if it.source != lead.source), None)
    if second:
        parts += [f"📰 Also: {second.title} ({second.source})", ""]
    parts += ["Reported by: " + ", ".join(st.outlets[:6])]
    if st.tiles:
        bits = [f"{lab}: {'+' if num >= 0 else '−'}{val}" for lab, val, num in st.tiles]
        parts += ["", f"📊 Prices (as of {st.as_of:%b %-d, %-I:%M %p} ET): " + " · ".join(bits)]
    low = " ".join(it.title.lower() for it in st.items[:3])
    tags = "#elonmusk #tesla"
    if "grok" in low or "xai" in low:
        tags = "#elonmusk #grok #xai"
    elif "spacex" in low or "starlink" in low:
        tags = "#elonmusk #spacex"
    parts += ["", "💬 What's your take on this one?",
              "🔔 Follow for the morning brief, breaking news and the daily wraps.", "",
              "Headlines from the outlets named above; prices from Yahoo Finance. "
              "For information only, not investment advice.", "", f"{tags} #stockmarket"]
    return "\n".join(parts)[:2200]


def build(out: Path, now: datetime | None = None, existing: str = "", no_reel: bool = False) -> dict | None:
    now = (now or datetime.now(ET)).astimezone(ET)
    st, uid = find(now, existing)
    if not st:
        print("Nothing new on Musk / Tesla / SpaceX / xAI / Grok.")
        return None
    print(f"Musk & Grok Watch ({uid}): {st.lead.source}: {st.lead.title}")
    scene = MacroScene(st, pill="MUSK & GROK WATCH", tiles_title="STOCKS")
    meta = _write_outputs(out, scene, caption(st), uid, now,
                          {"headlines": [{"title": i.title, "source": i.source, "link": i.link} for i in st.items[:5]]},
                          no_reel)
    meta["theme"] = "musk"
    meta["stamp"] = meta["stamp"].replace("-breaking-", "-musk-")
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta
