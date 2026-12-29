"""Command line.

  python -m marketpost build --theme morning|ai|banks|crypto|breaking|burry|musk|trump [--out out]
                            [--period auto|day|week|month] [--respect-schedule] [--no-reel]
      Fetch prices and news for a theme; write post.jpg, reel.mp4, caption.txt, meta.json.

  python -m marketpost publish [--video-url URL] [--image-url URL] [--story-url URL] --caption-file out/caption.txt
      Post a Reel and/or the image. With both URLs the image is the Reel's fallback;
      add --both to post the two of them.

  python -m marketpost report [--days 7] [--out report.md] [--followers-file followers.csv]
      Weekly performance report: themes, formats, days, top posts, follower change.

  python -m marketpost check-token
      Confirm the Instagram token works; prints the account's username and id.

  python -m marketpost refresh-token --out-file new_token.txt
      Renew a 60-day Instagram Login token; the new token goes to the file only.
"""
from __future__ import annotations

import argparse
import json
import shutil
import os
import sys
from datetime import datetime
from pathlib import Path

from . import caption, config, image, instagram, market, news, reel, story, themes, voice


def _github_output(**values) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as fh:
            for k, v in values.items():
                fh.write(f"{k}={v}\n")


def _quiet(out: Path, stamp: str, reason: str) -> int:
    """Nothing worth posting today: write a meta.json the workflow records as done."""
    print(f"Skipping for today: {reason}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps({"stamp": stamp, "skip": reason}))
    _github_output(skip="true")
    return 0


def _skip(reason: str) -> int:
    print(f"Skipping: {reason}")
    _github_output(skip="true")
    return 0


def _companies(quotes, assets) -> list[str]:
    """Names headlines use for the assets shown, e.g. ["Anthropic", "RBC", "Royal Bank"]."""
    by_symbol = {x.symbol: x for x in assets}
    names = []
    for q in quotes:
        a = by_symbol.get(q.symbol)
        names += list(a.news_names) if a else [q.name.split()[0]]
    return names


def cmd_build(args) -> int:
    now = datetime.now(config.TZ)
    today = now.date()
    theme = themes.THEMES[args.theme]
    assets = themes.assets(theme)

    if theme.key in ("breaking", "burry", "musk", "trump"):
        from . import breaking, burry, musk, trump

        existing = Path(args.existing).read_text() if args.existing and Path(args.existing).exists() else ""
        mod = {"breaking": breaking, "burry": burry, "musk": musk, "trump": trump}[theme.key]
        meta = mod.build(Path(args.out), existing=existing, no_reel=args.no_reel)
        if not meta:
            return _skip(f"nothing new for {theme.key}")
        _github_output(skip="false", stamp=meta["stamp"])
        return 0

    if theme.key == "explain":
        from . import explain

        meta = explain.build(Path(args.out))
        _github_output(skip="false", stamp=meta["stamp"])
        return 0

    if theme.key == "morning":
        from . import morning

        when = datetime.fromisoformat(args.as_of).replace(tzinfo=morning.ET) if args.as_of else None
        try:
            meta = morning.build(Path(args.out), when, no_reel=args.no_reel)
        except morning.NoPremarket as exc:
            return _skip(str(exc))
        _github_output(skip="false", stamp=meta["stamp"])
        return 0

    if args.respect_schedule and not (theme.hour <= now.hour):
        return _skip(f"{theme.key} posts from {theme.hour}:00 Toronto time (now {now:%H:%M})")

    periods = {"day": market.DAY, "week": market.WEEK, "month": market.MONTH}
    print(f"[{theme.key}] {len(assets)} assets")
    if theme.crypto:
        period = market.H24  # crypto trades every day: always the last 24 hours
        quotes = market.fetch_24h(assets)
    else:
        if args.period != "auto":
            period = periods[args.period]
        elif now.weekday() == 5:
            period = market.WEEK      # Saturday: week in review
        elif now.weekday() == 6:
            period = market.MONTH     # Sunday: month in review
        else:
            period = market.DAY
        if period is market.DAY:
            # Daily close from today's 5-minute bars (Yahoo's daily bars can lag for hours).
            quotes = market.fetch_session(assets, now)
            if len(quotes) < 2:
                if args.period != "auto":
                    raise SystemExit("No trading today, so there is no daily close to post.")
                print("  Market closed today (holiday); posting the week in review instead.")
                period = market.WEEK
                quotes = market.fetch_quotes(assets, period.bars)
        else:
            quotes = market.fetch_quotes(assets, period.bars)
        latest = max(q.as_of for q in quotes)
        quotes = [q for q in quotes if q.as_of == latest]  # drop any without the latest price

    for q in quotes:
        print(f"  {q.ticker:6} {market.fmt_price(q.close, theme.currency):>12}  {q.pct:+7.2f}%  {q.since} → {q.as_of}")

    shown = market.biggest_moves(quotes, config.MAX_STOCKS)
    print("Showing: " + ", ".join(q.ticker for q in shown))
    stamp = f"{today.isoformat()}-{theme.key}-{now:%H%M}"
    # Skip dead-quiet days (only on automatic runs: picking a period by hand always posts).
    if args.period == "auto" and story.too_quiet(shown, period, theme):
        return _quiet(Path(args.out), stamp, f"too quiet: biggest move {story.leader(shown).pct:+.2f}%")

    print("Fetching headlines…")
    top = news.top_headline(_companies(shown, assets), theme)
    print(f"  {top.source}: {top.title}" if top else "  no suitable headline found")

    out = Path(args.out)

    # Saturday's AI recap is a sector carousel (cover heatmap + one slide per sector).
    if theme.key == "ai" and period is market.WEEK and (now.weekday() == 5 or args.period == "week"):
        from . import sectors

        slides, groups = sectors.build_carousel(quotes, period, out)
        shutil.copy(slides[0], out / "post.jpg")   # the cover, also the fallback image
        when = story.date_range(quotes, period)
        handle = config.BRAND_HANDLE or "our profile"
        sectors.heatmap_story(quotes, today, out / "story.jpg", label="AI STOCKS · SECTORS THIS WEEK",
                              right=when.upper(), banner=f"Every sector, slide by slide, on {handle}")
        text = sectors.carousel_caption(groups, quotes, period)
        (out / "caption.txt").write_text(text)
        meta = {"theme": theme.key, "date": today.isoformat(), "period": period.key, "format": "carousel",
                "stamp": stamp, "slides": len(slides),
                "sectors": [{"name": g.name, "avg": round(g.avg, 3)} for g in groups]}
        (out / "meta.json").write_text(json.dumps(meta, indent=2))
        print(f"\nWrote {len(slides)} carousel slides in {out / 'slides'}\n\n{text}")
        _github_output(skip="false", stamp=stamp)
        return 0

    image.render(shown, quotes, top, today, out / "post.jpg", period, theme)
    if theme.key == "ai" and period is market.DAY:
        from . import sectors

        sectors.heatmap_story(quotes, today, out / "story2.jpg")   # second Story: every sector today
    reel.story_image(shown, top, today, out / "story.jpg", period, theme, quotes)
    voiced = not args.no_reel and voice.should_voice(theme.key, today)
    if not args.no_reel:
        print("Rendering the Reel video" + (" with AI voiceover…" if voiced else "…"))
        script = None
        if voiced:
            h = story.hook(shown, period, theme, quotes)
            script = voice.script_for_theme(h, shown, theme, period)
        voiced = reel.render(shown, top, today, out / "reel.mp4", period, theme, quotes, voice_script=script)
    text = caption.build(shown, quotes, top, today, period, theme, assets)
    if voiced:
        text = voice.disclose(text)
    (out / "caption.txt").write_text(text)
    meta = {
        "theme": theme.key,
        "date": today.isoformat(),
        "period": period.key,
        "voiced": voiced,
        "stamp": stamp,
        "stocks": [{"symbol": q.symbol, "name": q.name, "close": q.close, "pct": round(q.pct, 3),
                    "as_of": q.as_of.isoformat()} for q in shown],
        "headline": {"title": top.title, "source": top.source, "link": top.link} if top else None,
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out / 'post.jpg'} and {out / 'caption.txt'}\n\n{text}")
    _github_output(skip="false", stamp=meta["stamp"])
    return 0


PUBLISHED: list[str] = []


def _record(item: str) -> None:
    PUBLISHED.append(item)
    if _RECORD:
        with open(_RECORD, "a") as fh:
            fh.write(item + "\n")


_RECORD = None


def cmd_publish(args) -> int:
    global _RECORD
    _RECORD = args.record
    code = 0
    if args.carousel:
        try:
            urls = [u for u in args.carousel.split(",") if u]
            media_id = instagram.publish_carousel(urls, Path(args.caption_file).read_text())
            print(f"Published the carousel ({len(urls)} slides). Media id: {media_id}")
            _record("carousel")
        except instagram.InstagramError as exc:
            print(f"Error: the carousel failed: {exc}", file=sys.stderr)
            code = 1
    elif args.image_url or args.video_url:
        code = _publish_posts(args)
    if args.story_video_url:
        try:
            print(f"Published the video Story. Media id: {instagram.publish_story_video(args.story_video_url)}")
            _record("story")
        except instagram.InstagramError as exc:
            print(f"Error: the video Story failed: {exc}", file=sys.stderr)
            code = 1
    for i, url in enumerate(args.story_url or [], 1):
        try:
            print(f"Published Story {i}. Media id: {instagram.publish_story(url)}")
            _record("story")
        except instagram.InstagramError as exc:
            print(f"Error: Story {i} failed: {exc}", file=sys.stderr)
            code = 1
    if not (args.carousel or args.image_url or args.video_url or args.story_url or args.story_video_url):
        raise instagram.InstagramError("Give --carousel, --image-url, --video-url, --story-url and/or --story-video-url.")
    return code


def _publish_posts(args) -> int:
    text = Path(args.caption_file).read_text()

    if args.both:
        # Post the image first, then the Reel (so the Reel sits on top of the grid).
        # Each is tried on its own, so one failing doesn't block the other.
        failures = []
        for label, fn, url in [("image", lambda: instagram.publish(args.image_url, text), args.image_url),
                               ("Reel", lambda: instagram.publish_reel(args.video_url, text, reel.THUMB_MS),
                                args.video_url)]:
            if not url:
                failures.append(f"{label}: no URL")
                continue
            try:
                print(f"Published the {label} to Instagram. Media id: {fn()}")
                _record(label.lower())
            except instagram.InstagramError as exc:
                print(f"Error: the {label} failed: {exc}", file=sys.stderr)
                failures.append(label)
        return 1 if failures else 0

    if args.video_url:
        try:
            media_id = instagram.publish_reel(args.video_url, text, reel.THUMB_MS, trial=args.trial)
            print(f"Published the Reel to Instagram. Media id: {media_id}")
            _record("reel")
            return 0
        except instagram.InstagramError as exc:
            if not args.image_url:
                raise
            # Don't lose the day: fall back to the image post.
            print(f"Reel failed ({exc}); posting the image instead.")
    media_id = instagram.publish(args.image_url, text)
    print(f"Published the image to Instagram. Media id: {media_id}")
    _record("image")
    return 0


def cmd_report(args) -> int:
    from . import report

    title, body = report.build(args.days, Path(args.followers_file) if args.followers_file else None)
    Path(args.out).write_text(body)
    Path(args.out).with_suffix(".title").write_text(title)
    print(title + "\n\n" + body)
    return 0


def cmd_check(_args) -> int:
    username, uid = instagram.check()
    print(f"Token works for Instagram account @{username} (user id {uid})")
    return 0


def cmd_refresh(args) -> int:
    days = instagram.refresh(Path(args.out_file))
    print(f"Token renewed; valid for about {days} more days. New token written to {args.out_file}.")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="marketpost")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="make the image and caption")
    b.add_argument("--out", default="out")
    b.add_argument("--theme", choices=list(themes.THEMES), default="ai")
    b.add_argument("--existing", help="file listing today's posts (breaking news uses it for daily limits)")
    b.add_argument("--as-of", help="morning brief only: replay a past morning, e.g. 2026-12-21T09:00 (New York time)")
    b.add_argument("--no-reel", action="store_true", help="skip rendering the video")
    b.add_argument("--period", choices=["auto", "day", "week", "month"], default="auto",
                   help="auto: weekdays daily, Saturday weekly, Sunday monthly, holidays weekly")
    b.add_argument("--respect-schedule", action="store_true", help="skip if it's before the theme's posting hour")
    b.set_defaults(func=cmd_build)

    pub = sub.add_parser("publish", help="post to Instagram")
    pub.add_argument("--image-url", help="public JPEG URL (also the fallback if the Reel fails)")
    pub.add_argument("--video-url", help="public MP4 URL: posts a Reel")
    pub.add_argument("--both", action="store_true", help="post the image and the Reel (no fallback)")
    pub.add_argument("--story-url", action="append", help="public 1080x1920 JPEG URL to post as a Story (repeatable)")
    pub.add_argument("--story-video-url", help="public MP4 URL to post as a video Story")
    pub.add_argument("--trial", action="store_true",
                     help="post the Reel as a trial Reel (non-followers first; normal Reel if not available)")
    pub.add_argument("--carousel", help="comma-separated public JPEG URLs: posts them as one carousel")
    pub.add_argument("--record", help="file to append each published item to (image, reel, story)")
    pub.add_argument("--caption-file", default="out/caption.txt")
    pub.set_defaults(func=cmd_publish)

    rp = sub.add_parser("report", help="weekly performance report (markdown)")
    rp.add_argument("--days", type=int, default=7)
    rp.add_argument("--out", default="report.md")
    rp.add_argument("--followers-file", help="CSV of past follower counts, appended to")
    rp.set_defaults(func=cmd_report)

    c = sub.add_parser("check-token", help="check the Instagram token")
    c.set_defaults(func=cmd_check)

    r = sub.add_parser("refresh-token", help="renew an Instagram Login token (writes it to a file)")
    r.add_argument("--out-file", required=True)
    r.set_defaults(func=cmd_refresh)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except instagram.InstagramError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
