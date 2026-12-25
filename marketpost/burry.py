"""Burry Watch: Michael Burry's disclosed activity, from public sources only.

Triggers, best first (at most one post a day, each item once):
  1. A new SEC filing by Scion Asset Management (13F, 13D, 13G) on EDGAR.
     (Scion's last 13F was filed 2025-11-03; this catches any new one.)
  2. News about Burry from at least 2 outlets in the last 24 hours, led by a trusted
     outlet's headline that is about him. Stocks the headlines name get today's move.
  3. A new post on his Substack, Cassandra Unchained, whose title or subtitle is about
     positions (short, puts, portfolio...). Only the public title, subtitle and link are
     used: the posts themselves are paid and are not copied.

Everything is attributed; nothing is advice.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import time as _time
from datetime import datetime
from pathlib import Path

import feedparser
import requests

from . import config, news, themes
from .breaking import (ET, HEADERS, MIN_OUTLETS, Item, MacroScene, MacroStory, _domain, _write_outputs)

SCION_CIK = "0001649339"
SUBSTACK_FEED = "https://michaeljburry.substack.com/feed"
SUBSTACK_NAME = "Cassandra Unchained"
FILING_FORMS = ("13F-HR", "13F-HR/A", "SC 13D", "SC 13G", "SC 13D/A", "SC 13G/A", "13D", "13G")
POSITION_WORDS = r"\b(portpourri|short|shorts|shorting|puts?|calls?|positions?|portfolio|stake|bet|bets|buys?|bought|sells?|sold|covers?|covered|own|owns)\b"
SEC_UA = os.environ.get("SEC_USER_AGENT") or "marketpost-bot/1.0 admin@example.com"


def _all_assets() -> list[themes.Asset]:
    seen, out = set(), []
    for th in (themes.AI, themes.BANKS, themes.CRYPTO):
        for a in th.assets:
            if a.ticker not in seen:
                seen.add(a.ticker)
                out.append(a)
    return out


def _mentioned(texts: list[str]) -> list[themes.Asset]:
    """Followed stocks named in the headlines (by name, or as $TICKER)."""
    blob = " ".join(texts)
    low = blob.lower()
    found = []
    for a in _all_assets():
        positions = [low.find(n.lower()) for n in a.news_names if news._has(n.lower(), low)]
        if f"${a.ticker}" in blob:
            positions.append(blob.find(f"${a.ticker}"))
        if positions:
            found.append((min(positions), a))
    return [a for _, a in sorted(found, key=lambda x: x[0])][:3]   # in the order the news names them


def _tiles(assets: list[themes.Asset], now: datetime) -> list:
    from .morning import _session_prices

    if not assets:
        return []
    prices = _session_prices([a.symbol for a in assets], now)
    tiles = []
    missing = [a for a in assets if a.symbol not in prices]
    closes = {}
    if missing:   # market closed today (weekend / holiday): use the last session's move
        from . import market
        try:
            closes = {q.symbol: q for q in market.fetch_quotes(missing, 1)}
        except RuntimeError:
            closes = {}
    for a in assets:
        if a.symbol in prices:
            last, prev, _ = prices[a.symbol]
            pct = (last / prev - 1) * 100
            tiles.append((f"{a.name} ({a.ticker})", f"{abs(pct):.2f}%", pct))
        elif a.symbol in closes:
            q = closes[a.symbol]
            tiles.append((f"{a.name} ({a.ticker}) · {q.as_of:%b %-d} close", f"{abs(q.pct):.2f}%", q.pct))
    return tiles


def _uid(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:8].upper()


# ---------- the three sources ----------

def _sec_filing(hours: float = 36):
    try:
        r = requests.get(f"https://data.sec.gov/submissions/CIK{SCION_CIK}.json",
                         headers={"User-Agent": SEC_UA}, timeout=15)
        r.raise_for_status()
        recent = r.json()["filings"]["recent"]
    except Exception as exc:
        print(f"  ! SEC EDGAR: {exc}")
        return None
    for form, filed, acc in zip(recent["form"], recent["filingDate"], recent["accessionNumber"]):
        if form not in FILING_FORMS:
            continue
        ts = calendar.timegm(datetime.strptime(filed, "%Y-%m-%d").timetuple())
        if _time.time() - ts > hours * 3600:
            return None   # newest relevant filing is older than the window
        link = (f"https://www.sec.gov/Archives/edgar/data/{int(SCION_CIK)}/"
                f"{acc.replace('-', '')}/{acc}-index.htm")
        return Item(f"Scion Asset Management files a new {form} with the SEC", "sec.gov", link, ts), acc
    return None


def _news(hours: float = 24) -> list[Item]:
    items, seen = [], set()
    feeds = [f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={s}&region=US&lang=en-US"
             for s in ("PLTR", "NVDA", "SPY")]
    feeds += [u for _, u in themes.AI.feeds]
    now = _time.time()
    for url in feeds:
        try:
            f = feedparser.parse(requests.get(url, headers=HEADERS, timeout=15).content)
        except Exception:
            continue
        for e in f.entries:
            title = news._clean(e.get("title", ""))
            parsed = e.get("published_parsed") or e.get("updated_parsed")
            if not title or not parsed or title in seen:
                continue
            ts = calendar.timegm(parsed)
            low = title.lower()
            if now - ts > hours * 3600 or "burry" not in low:
                continue
            if any(re.search(p, low) for p in news.BLOCK_PATTERNS):
                continue
            if news.is_filler(title, _domain(e.get("link", ""))):
                continue
            seen.add(title)
            items.append(Item(title, _domain(e.get("link", "")), e.get("link", ""), ts))
    return sorted(items, key=lambda it: (it.trusted, 0 <= it.title.lower().find("burry") <= 25, it.published),
                  reverse=True)


def _substack(hours: float = 30):
    try:
        f = feedparser.parse(requests.get(SUBSTACK_FEED, headers=HEADERS, timeout=15).content)
    except Exception as exc:
        print(f"  ! Substack: {exc}")
        return []
    out = []
    for e in f.entries:
        parsed = e.get("published_parsed")
        if not parsed or _time.time() - calendar.timegm(parsed) > hours * 3600:
            continue
        title = news._clean(e.get("title", ""))
        sub = news._clean(e.get("description", ""))
        if re.search(POSITION_WORDS, f"{title} {sub}".lower()) or _mentioned([title, sub]):
            out.append((title, sub, e.get("link", ""), calendar.timegm(parsed)))
    return out


# ---------- pick and build ----------

def find(now: datetime, existing: str):
    today = now.astimezone(config.TZ).strftime("%Y-%m-%d")
    lines = existing.splitlines()
    if any(line.startswith(f"posts/{today}-burry-") and line.endswith(".done") for line in lines):
        print("Already posted Burry Watch today.")
        return None, ""
    done_ids = {line.split("-burry-")[1].split("-")[0] for line in lines if "-burry-" in line and line.endswith(".done")}

    sec = _sec_filing()
    if sec:
        item, acc = sec
        uid = "SEC" + _uid(acc)
        if uid not in done_ids:
            st = MacroStory("BURRY", "Burry Watch", "#michaelburry #bigshort", [item], ["SEC EDGAR"], now, [])
            return st, uid

    items = _news()
    outlets = sorted({it.source for it in items})
    print(f"  News: {len(items)} Burry headlines from {len(outlets)} outlets")
    if len(outlets) >= MIN_OUTLETS and items and items[0].trusted:
        uid = "NEWS" + _uid(items[0].title)
        if uid not in done_ids:
            mentioned = _mentioned([it.title for it in items[:5]])
            return MacroStory("BURRY", "Burry Watch", "#michaelburry #bigshort", items, outlets, now,
                              _tiles(mentioned, now)), uid

    for title, sub, link, ts in _substack():
        uid = "SUB" + _uid(link or title)
        if uid in done_ids:
            continue
        headline = f"Michael Burry on his Substack: “{title}”" + (f" — {sub}" if sub else "")
        item = Item(headline, "substack.com", link, ts)
        mentioned = _mentioned([title, sub])
        return MacroStory("BURRY", "Burry Watch", "#michaelburry #bigshort", [item], [SUBSTACK_NAME], now,
                          _tiles(mentioned, now)), uid
    return None, ""


def caption(st: MacroStory) -> str:
    lead = st.lead
    if lead.domain == "sec.gov":
        parts = [f"🔎 Burry Watch: {lead.title}.", "",
                 f"📄 Filing on SEC EDGAR: {lead.link}", "",
                 "Note: 13F filings show long positions and options, not shares sold short."]
    elif lead.domain == "substack.com":
        parts = [f"🔎 Burry Watch: {lead.title}", "",
                 f"New post on {SUBSTACK_NAME}, Michael Burry's Substack (the full post is for paid subscribers).",
                 f"🔗 {lead.link}"]
    else:
        parts = [f"🔎 Burry Watch: {lead.title} ({lead.source})", ""]
        second = next((it for it in st.items[1:] if it.source != lead.source), None)
        if second:
            parts += [f"📰 Also: {second.title} ({second.source})", ""]
        parts += ["Reported by: " + ", ".join(st.outlets[:6])]
    if st.tiles:
        bits = [f"{lab}: {'+' if num >= 0 else '−'}{val}" for lab, val, num in st.tiles]
        parts += ["", f"📊 Prices (as of {st.as_of:%b %-d, %-I:%M %p} ET): " + " · ".join(bits)]
    parts += ["", "💬 Do you follow Burry's moves? What's your take?",
              "🔔 Follow for the morning brief, breaking news and the daily wraps.", "",
              "From public sources (SEC filings, news reports, his Substack's public titles). "
              "Positions can change at any time. For information only, not investment advice.", "",
              f"#michaelburry #bigshort #stockmarket"]
    return "\n".join(parts)[:2200]


def build(out: Path, now: datetime | None = None, existing: str = "", no_reel: bool = False) -> dict | None:
    now = (now or datetime.now(ET)).astimezone(ET)
    st, uid = find(now, existing)
    if not st:
        print("Nothing new from Burry.")
        return None
    print(f"Burry Watch ({uid}): {st.lead.source}: {st.lead.title}")
    scene = MacroScene(st, pill="BURRY WATCH", tiles_title="STOCKS MENTIONED")
    meta = _write_outputs(out, scene, caption(st), uid, now,
                          {"source": st.lead.domain, "link": st.lead.link,
                           "headlines": [{"title": i.title, "source": i.source, "link": i.link} for i in st.items[:5]]},
                          no_reel, theme_key="burry",
                          voice_script=__import__("marketpost.voice", fromlist=["x"]).script_for_headline(
                              "Burry Watch", st.lead.title))
    meta["theme"] = "burry"
    meta["stamp"] = meta["stamp"].replace("-breaking-", "-burry-")
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta
