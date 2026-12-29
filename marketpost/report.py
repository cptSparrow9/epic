"""Weekly performance report: which themes, formats and days work best.

Uses likes, comments and follower count (instagram_basic). With the
instagram_manage_insights permission it adds reach, views, saves and shares.
"""
from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from . import config, instagram, themes

THEME_NAMES = {"morning": "Morning brief", "ai": "AI stocks", "banks": "Banks", "usbanks": "US banks",
               "cabanks": "Canadian banks", "crypto": "Crypto", "breaking": "Breaking news", "burry": "Burry Watch", "musk": "Musk & Grok Watch", "trump": "Trump Watch", "explain": "Explained", "other": "Other"}
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _theme_of(caption: str) -> str:
    """Each theme's first fixed hashtag identifies it (#AIstocks, #bankstocks, …)."""
    tags = caption.lower().split()
    for key, theme in themes.THEMES.items():
        first = themes.hashtags(theme).split()[0].lower()
        if first in tags:
            return key
    return "other"


def _format_of(m: dict) -> str:
    if m.get("media_product_type") == "REELS":
        return "Reel"
    return {"CAROUSEL_ALBUM": "Carousel", "VIDEO": "Video"}.get(m.get("media_type"), "Image")


def _score(m: dict) -> float:
    """Engagement score: saves and shares weigh most, as Instagram's ranking does."""
    return (m.get("like_count", 0) + 2 * m.get("comments_count", 0)
            + 2 * m.get("saved", 0) + 3 * m.get("shares", 0))


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if v >= 10 or v == int(v) else f"{v:.1f}"


def _table(groups: dict, has_insights: bool, order=None) -> list[str]:
    cols = ["Posts", "Avg likes", "Avg comments"] + (["Avg reach", "Avg views", "Avg saves", "Avg shares"]
                                                      if has_insights else [])
    lines = ["| | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    keys = order or sorted(groups, key=lambda k: -sum(_score(m) for m in groups[k]) / len(groups[k]))
    for k in keys:
        ms = groups.get(k)
        if not ms:
            continue
        n = len(ms)
        row = [str(n), _fmt(sum(m.get("like_count", 0) for m in ms) / n),
               _fmt(sum(m.get("comments_count", 0) for m in ms) / n)]
        if has_insights:
            row += [_fmt(sum(m.get(x, 0) for m in ms) / n) for x in ("reach", "views", "saved", "shares")]
        lines.append(f"| **{k}** | " + " | ".join(row) + " |")
    return lines


def _avg(ms, key):
    return sum(m.get(key, 0) for m in ms) / len(ms) if ms else 0


def build(days: int = 7, followers_file: Path | None = None) -> tuple[str, str]:
    """Returns (title, markdown body)."""
    now = datetime.now(config.TZ)
    since = time.time() - days * 86400
    acc = instagram.account()
    media = instagram.recent_media(since)

    has_insights = True
    for m in media:
        if not has_insights:
            break
        try:
            m.update(instagram.media_insights(m["id"]))
        except instagram.NoInsights:
            has_insights = False

    start = datetime.fromtimestamp(since, config.TZ)
    period = f"{start:%b %-d} – {now:%b %-d, %Y}"
    title = f"📊 Weekly Instagram report: {period}"

    # Follower change since the last report.
    followers = acc.get("followers_count", 0)
    change = ""
    if followers_file:
        if followers_file.exists():
            last = followers_file.read_text().strip().splitlines()
            if last:
                prev = int(last[-1].split(",")[1])
                diff = followers - prev
                change = f" ({'▲' if diff >= 0 else '▼'}{abs(diff)} since the last report)"
        with followers_file.open("a") as fh:
            fh.write(f"{now:%Y-%m-%d},{followers}\n")

    out = [f"**@{acc.get('username')}** · **{followers:,} followers**{change}", ""]
    if not media:
        out += ["No posts in this period."]
        return title, "\n".join(out)

    likes = sum(m.get("like_count", 0) for m in media)
    comments = sum(m.get("comments_count", 0) for m in media)
    summary = f"**{len(media)} posts** · **{likes:,} likes** · **{comments:,} comments**"
    if has_insights:
        summary += (f" · **{sum(m.get('reach', 0) for m in media):,} reach** · "
                    f"**{sum(m.get('views', 0) for m in media):,} views** · "
                    f"**{sum(m.get('saved', 0) for m in media):,} saves** · "
                    f"**{sum(m.get('shares', 0) for m in media):,} shares**")
    out += [summary, ""]

    by_theme, by_format, by_day = defaultdict(list), defaultdict(list), defaultdict(list)
    by_voice = defaultdict(list)
    for m in media:
        if m.get("media_product_type") == "REELS":
            voiced = "Narrated by an AI voice" in (m.get("caption") or "")
            by_voice["AI voice" if voiced else "No voice"].append(m)
        by_theme[THEME_NAMES[_theme_of(m.get("caption", ""))]].append(m)
        by_format[_format_of(m)].append(m)
        by_day[WEEKDAYS[datetime.fromtimestamp(m["ts"], config.TZ).weekday()]].append(m)

    # Plain-language takeaways (only where there's enough data to say something).
    tips = []
    metric = "reach" if has_insights else "like_count"
    metric_name = "reach" if has_insights else "likes"
    ranked = sorted(((k, _avg(v, metric)) for k, v in by_theme.items() if len(v) >= 2), key=lambda x: -x[1])
    if len(ranked) >= 2 and ranked[0][1] > 0:
        tips.append(f"**{ranked[0][0]}** posts did best (avg {metric_name} {_fmt(ranked[0][1])}); "
                    f"**{ranked[-1][0]}** did least well (avg {_fmt(ranked[-1][1])}).")
    if len(by_format.get("Reel", [])) >= 2 and len(by_format.get("Image", [])) >= 2:
        r, i = _avg(by_format["Reel"], metric), _avg(by_format["Image"], metric)
        if r and i:
            better, ratio = ("Reels", r / i) if r >= i else ("Images", i / r)
            tips.append(f"**{better}** got {ratio:.1f}× the {metric_name} of the other format.")
    days_ranked = sorted(((k, _avg(v, metric)) for k, v in by_day.items() if len(v) >= 2), key=lambda x: -x[1])
    if len(days_ranked) >= 2 and days_ranked[0][1] > 0:
        tips.append(f"Best day: **{days_ranked[0][0]}**.")
    if len(by_voice.get("AI voice", [])) >= 2 and len(by_voice.get("No voice", [])) >= 2:
        v, nv = _avg(by_voice["AI voice"], metric), _avg(by_voice["No voice"], metric)
        if v and nv:
            better, ratio = ("voiced Reels", v / nv) if v >= nv else ("silent Reels", nv / v)
            tips.append(f"Voice test: **{better}** got {ratio:.1f}× the {metric_name} "
                        f"({len(by_voice['AI voice'])} voiced vs {len(by_voice['No voice'])} silent).")
    if tips:
        out += ["### Takeaways", ""] + [f"- {t}" for t in tips] + [""]

    out += ["### By theme", ""] + _table(by_theme, has_insights) + [""]
    out += ["### Image vs Reel", ""] + _table(by_format, has_insights) + [""]
    if by_voice:
        out += ["### AI voice vs no voice (Reels)", ""] + _table(by_voice, has_insights, order=["AI voice", "No voice"]) + [""]
    out += ["### By day", ""] + _table(by_day, has_insights, order=WEEKDAYS) + [""]

    top = sorted(media, key=_score, reverse=True)[:3]
    out += ["### Top posts", ""]
    for i, m in enumerate(top, 1):
        first_line = (m.get("caption") or "").splitlines()[0][:90]
        stats = f"{m.get('like_count', 0)} likes, {m.get('comments_count', 0)} comments"
        if has_insights:
            stats += f", {m.get('reach', 0)} reach, {m.get('saved', 0)} saves"
        out.append(f"{i}. [{first_line}]({m.get('permalink')}) · {_format_of(m)} · {stats}")
    out.append("")

    if not has_insights:
        out += ["> Reach, views, saves and shares aren't included: the token needs the "
                "`instagram_manage_insights` permission (see the README, \"Weekly report\")."]
    return title, "\n".join(out)
