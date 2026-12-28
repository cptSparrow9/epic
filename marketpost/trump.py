"""Trump Watch: President Trump's major actions and market-moving statements, as reported
by the press.

Truth Social blocks automated access, so this works from news coverage, which reports
his posts within minutes. A post goes out when:
  - at least 2 outlets in the last 3 hours report a Trump statement or post, led by a
    trusted outlet's headline that starts with him ("Trump says...", "Trump's ...");
  - it is a major action (military orders and strikes, executive orders, sanctions,
    foreign policy) or about markets (tariffs, trade, the Fed and rates, taxes, oil,
    crypto, AI and chips, or a company we follow); rallies, campaigns, polls and feuds
    are skipped;
  - it isn't something the Breaking post already covers (a tariff or rate *decision*).
At most 3 a day, 2 hours apart, each story once. A war event goes to Breaking first;
his follow-up actions on it can then appear here. Neutral: headline, sources and the
market numbers, no commentary.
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

from . import breaking, config, news
from .breaking import ET, HEADERS, MIN_OUTLETS, Item, MacroScene, MacroStory, _domain, _write_outputs
from .burry import _mentioned, _tiles, _uid

STATEMENT = (r"^(president )?(donald )?trump(['’]s)?\b.{0,40}\b(says?|said|posts?|posted|writes?|wrote|threatens?|"
             r"calls?|urges?|demands?|announces?|vows?|warns?|slams?|blasts?|praises?|orders?|signs?|"
             r"pushes|wants|floats|touts|claims|attacks|truth social|nominates?|appoints?|names|fires|fired|"
             r"pardons?|launch(es|ed)?|deploys?|imposes?|bans?|meets|hosts|approves?|revokes?|suspends?)\b")
MARKET = (r"\b(tariffs?|trade|china|chinese|fed|federal reserve|powell|interest rates?|rates?|inflation|"
          r"stocks?|markets?|dow|nasdaq|s&p|economy|recession|tax|taxes|oil|opec|gas prices|dollar|"
          r"crypto|bitcoin|stablecoin|chips?|semiconductors?|ai|nvidia|tesla|apple|intel|exports?|"
          r"sanctions|deal|jobs|bonds?|treasur(y|ies)|debt|banks?|mortgage|housing|canada|mexico|eu|europe|japan)\b")
MAJOR = (r"\b(executive orders?|orders?|ordered|signs?|signed|launch(es|ed)?|strikes?|struck|military|troops|"
         r"deploy\w*|sanctions?|pardons?|fires|fired|nominates?|nominee|appoints?|declares?|emergency|"
         r"bans?|banned|deport\w*|border|national guard|treaty|summit|meets? with|talks with|ceasefire|"
         r"cuba|venezuela|iran|china|russia|ukraine|israel|nato|greenland|panama|mexico|canada)\b")
NOT_MAJOR = (r"\b(rally|rallies|campaign|polls?|midterms?|election|endorse\w*|golf|ballroom|birthday|feud|"
             r"insults?|mocks?|nickname|ratings|tv|book|lawsuit against)\b")

FEEDS = (
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    "https://www.cnbc.com/id/10000113/device/rss/rss.html",          # CNBC politics
    "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain",
    "https://feeds.content.dowjones.io/public/rss/RSSWorldNews",
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SPY&region=US&lang=en-US",
    "https://feeds.finance.yahoo.com/rss/2.0/headline?s=DX-Y.NYB&region=US&lang=en-US",
    "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/business/",
    "https://financialpost.com/feed",
    "https://www.cnbc.com/id/100727362/device/rss/rss.html",          # CNBC world
)
MAX_PER_DAY = 3
GAP_HOURS = 2


def _is_breaking_decision(title: str) -> bool:
    """Tariff or rate *decisions* belong to the Breaking post (avoid posting twice)."""
    low = title.lower()
    for key, (_, patterns, needs_rate, _) in breaking.MACRO_TOPICS.items():
        if any(re.search(p, low) for p in patterns):
            if needs_rate and re.search(breaking.OPINION, low):
                continue   # his view on rates is Trump Watch material, not a Fed decision
            if (not needs_rate or re.search(breaking.RATE_WORDS, low)) and re.search(breaking.ACTION_WORDS, low) \
                    and not re.search(breaking.NOT_NEWS, low):
                return True
    return False


def _items(hours: float = 3) -> list[Item]:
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
            if now - ts > hours * 3600:
                continue
            if not re.search(STATEMENT, low):
                continue
            if not (re.search(MARKET, low) or re.search(MAJOR, low)) or re.search(NOT_MAJOR, low):
                continue
            if any(re.search(p, low) for p in news.BLOCK_PATTERNS) or low.startswith("opinion"):
                continue
            if news.is_filler(title, _domain(e.get("link", ""))):
                continue
            seen.add(title)
            out.append(Item(title, _domain(e.get("link", "")), e.get("link", ""), ts))
    return sorted(out, key=lambda it: (it.trusted, it.published), reverse=True)


def _story_key(title: str) -> str:
    """Same statement, different outlets -> same key (its main words)."""
    words = sorted(set(re.findall(r"[a-z]{5,}", title.lower())) - {"trump", "donald", "president", "says", "posts"})
    return _uid(" ".join(words[:6]))


def find(now: datetime, existing: str):
    local = now.astimezone(config.TZ)
    today = local.strftime("%Y-%m-%d")
    mine = [line for line in existing.splitlines() if line.startswith(f"posts/{today}-trump-") and line.endswith(".done")]
    if len(mine) >= MAX_PER_DAY:
        print("Already posted Trump Watch twice today.")
        return None, ""
    for line in mine:   # keep posts at least GAP_HOURS apart
        hhmm = line.rsplit("-", 1)[1][:4]
        posted = local.replace(hour=int(hhmm[:2]), minute=int(hhmm[2:]))
        if (local - posted).total_seconds() < GAP_HOURS * 3600:
            print("Last Trump Watch was less than 2 hours ago.")
            return None, ""
    done_ids = {line.split("-trump-")[1].split("-")[0] for line in existing.splitlines()
                if "-trump-" in line and line.endswith(".done")}

    posted_geo = {line.split("-breaking-")[1].split("-")[0] for line in existing.splitlines()
                  if line.startswith(f"posts/{today}-breaking-GEO") and line.endswith(".done")}

    def breaking_first(title: str) -> bool:
        low = title.lower()
        country = breaking._geo_country(title)
        is_geo = bool(country and re.search(breaking.GEO_EVENT, low) and re.search(breaking.GEO_ACTION, low))
        return is_geo and ("GEO" + country.upper().replace(" ", "")) not in posted_geo

    items = [it for it in _items() if not _is_breaking_decision(it.title) and not breaking_first(it.title)]
    if not items:
        print("  No major Trump actions or market-related statements in the last 3 hours.")
        return None, ""
    # Group the coverage of the lead story (headlines sharing its main words).
    lead = items[0]
    lead_words = set(re.findall(r"[a-z]{5,}", lead.title.lower())) - {"trump", "donald", "president"}
    same = [it for it in items if len(set(re.findall(r"[a-z]{5,}", it.title.lower())) & lead_words) >= 2]
    outlets = sorted({it.source for it in same})
    print(f"  Lead: {lead.title[:80]} | {len(outlets)} outlets")
    if len(outlets) < MIN_OUTLETS or not lead.trusted:
        return None, ""
    uid = "S" + _story_key(lead.title)
    if uid in done_ids:
        print("  That statement was already posted.")
        return None, ""
    tiles = breaking._market_tiles(now)[:2] + _tiles(_mentioned([it.title for it in same[:4]])[:1], now)
    return MacroStory("TRUMP", "Trump Watch", "#trump #stockmarket", same, outlets, now, tiles), uid


def caption(st: MacroStory) -> str:
    lead = st.lead
    parts = [f"🇺🇸 Trump Watch: {lead.title} ({lead.source})", ""]
    second = next((it for it in st.items[1:] if it.source != lead.source), None)
    if second:
        parts += [f"📰 Also: {second.title} ({second.source})", ""]
    parts += ["Reported by: " + ", ".join(st.outlets[:6])]
    if st.tiles:
        bits = []
        for lab, val, num in st.tiles:
            bits.append(f"{lab}: {val}" if "yield" in lab else f"{lab}: {'+' if num >= 0 else '−'}{val}")
        parts += ["", f"📊 Markets (as of {st.as_of:%b %-d, %-I:%M %p} ET): " + " · ".join(bits)]
    low = lead.title.lower()
    tag = "#tariffs" if "tariff" in low else "#fed" if re.search(r"\bfed\b|powell|rates?", low) else \
          "#crypto" if re.search(r"crypto|bitcoin", low) else \
          "#geopolitics" if re.search(breaking.GEO_EVENT, low) or breaking._geo_country(lead.title) else "#economy"
    from . import brand
    badge = brand.person("trump", 10)
    if badge and badge[1]:
        parts += ["", f"📷 {badge[1]}"]
    parts += ["", "💬 What's your read on this?",
              "🔔 Follow for breaking market news, the morning brief and the daily wraps.", "",
              "Headlines from the outlets named above; market data from Yahoo Finance. "
              "For information only, not investment advice.", "", f"#trump {tag} #stockmarket"]
    return "\n".join(parts)[:2200]


def build(out: Path, now: datetime | None = None, existing: str = "", no_reel: bool = False) -> dict | None:
    now = (now or datetime.now(ET)).astimezone(ET)
    st, uid = find(now, existing)
    if not st:
        print("Nothing new for Trump Watch.")
        return None
    print(f"Trump Watch ({uid}): {st.lead.source}: {st.lead.title}")
    scene = MacroScene(st, pill="TRUMP WATCH", tiles_title="MARKETS",
                       person="trump")
    meta = _write_outputs(out, scene, caption(st), uid, now,
                          {"headlines": [{"title": i.title, "source": i.source, "link": i.link} for i in st.items[:5]]},
                          no_reel, theme_key="trump",
                          voice_script=__import__("marketpost.voice", fromlist=["x"]).script_for_headline(
                              "Trump Watch", st.lead.title))
    meta["theme"] = "trump"
    meta["stamp"] = meta["stamp"].replace("-breaking-", "-trump-")
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta
