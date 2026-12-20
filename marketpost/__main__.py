"""Command line.

  python -m marketpost build [--out out] [--period auto|day|week|month] [--respect-schedule]
      Fetch AI-stock prices and tech news, write out/post.jpg, out/caption.txt, out/meta.json.

  python -m marketpost publish [--video-url URL] [--image-url URL] --caption-file out/caption.txt
      Post a Reel and/or the image. With both URLs the image is the Reel's fallback;
      add --both to post the two of them.

  python -m marketpost check-token
      Confirm the Instagram token works; prints the account's username and id.

  python -m marketpost refresh-token --out-file new_token.txt
      Renew a 60-day Instagram Login token; the new token goes to the file only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from . import caption, config, image, instagram, market, news, reel


def _github_output(**values) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as fh:
            for k, v in values.items():
                fh.write(f"{k}={v}\n")


def _skip(reason: str) -> int:
    print(f"Skipping: {reason}")
    _github_output(skip="true")
    return 0


# Other names headlines use for some companies.
ALIASES = {"GOOGL": ["Google"], "GOOG": ["Google"], "TSM": ["Taiwan Semiconductor"], "META": ["Meta"]}


def _companies(quotes) -> list[str]:
    names = []
    for q in quotes:
        names.append(q.name.split()[0])  # "Meta Platforms" -> "Meta", "Arm Holdings" -> "Arm"
        names += ALIASES.get(q.symbol, [])
    return names


def cmd_build(args) -> int:
    now = datetime.now(config.TZ)
    today = now.date()

    if args.respect_schedule:
        # Two cron entries cover EST and EDT; only the one landing near 5:30 pm runs.
        if not (17 <= now.hour < 19):
            return _skip(f"outside the posting window (Toronto time {now:%H:%M})")

    watch = config.watchlist()
    periods = {"day": market.DAY, "week": market.WEEK, "month": market.MONTH}
    if args.period != "auto":
        period = periods[args.period]
    elif now.weekday() == 5:
        period = market.WEEK      # Saturday: week in review
    elif now.weekday() == 6:
        period = market.MONTH     # Sunday: month in review
    else:
        period = market.DAY

    print(f"Fetching prices for {len(watch)} stocks ({period.key})…")
    quotes = market.fetch_quotes(watch, period.bars)
    if period is market.DAY and args.period == "auto" and not any(q.as_of == today for q in quotes):
        print("  US market closed today (holiday); posting the week in review instead.")
        period = market.WEEK
        quotes = market.fetch_quotes(watch, period.bars)

    latest = max(q.as_of for q in quotes)
    quotes = [q for q in quotes if q.as_of == latest]  # drop any stock without the latest price
    for q in quotes:
        print(f"  {q.symbol:6} {q.close:>10,.2f}  {q.pct:+7.2f}%  {q.since} → {q.as_of}")

    shown = market.biggest_moves(quotes, config.MAX_STOCKS)
    print("Showing: " + ", ".join(q.symbol for q in shown))

    print("Fetching headlines…")
    top = news.top_headline(_companies(shown))
    print(f"  {top.source}: {top.title}" if top else "  no suitable headline found")

    out = Path(args.out)
    image.render(shown, len(quotes), top, today, out / "post.jpg", period)
    if not args.no_reel:
        print("Rendering the Reel video…")
        reel.render(shown, top, today, out / "reel.mp4", period)
    text = caption.build(shown, len(quotes), top, today, period)
    (out / "caption.txt").write_text(text)
    meta = {
        "date": today.isoformat(),
        "period": period.key,
        "stamp": now.strftime("%Y-%m-%d-%H%M"),
        "stocks": [{"symbol": q.symbol, "name": q.name, "close": round(q.close, 2), "pct": round(q.pct, 3),
                    "as_of": q.as_of.isoformat()} for q in shown],
        "headline": {"title": top.title, "source": top.source, "link": top.link} if top else None,
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out / 'post.jpg'} and {out / 'caption.txt'}\n\n{text}")
    _github_output(skip="false", stamp=meta["stamp"])
    return 0


def cmd_publish(args) -> int:
    text = Path(args.caption_file).read_text()
    if not args.image_url and not args.video_url:
        raise instagram.InstagramError("Give --image-url and/or --video-url.")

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
            except instagram.InstagramError as exc:
                print(f"Error: the {label} failed: {exc}", file=sys.stderr)
                failures.append(label)
        return 1 if failures else 0

    if args.video_url:
        try:
            media_id = instagram.publish_reel(args.video_url, text, reel.THUMB_MS)
            print(f"Published the Reel to Instagram. Media id: {media_id}")
            return 0
        except instagram.InstagramError as exc:
            if not args.image_url:
                raise
            # Don't lose the day: fall back to the image post.
            print(f"Reel failed ({exc}); posting the image instead.")
    media_id = instagram.publish(args.image_url, text)
    print(f"Published the image to Instagram. Media id: {media_id}")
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
    b.add_argument("--no-reel", action="store_true", help="skip rendering the video")
    b.add_argument("--period", choices=["auto", "day", "week", "month"], default="auto",
                   help="auto: weekdays daily, Saturday weekly, Sunday monthly, holidays weekly")
    b.add_argument("--respect-schedule", action="store_true", help="only run near 5:30 pm Toronto time")
    b.set_defaults(func=cmd_build)

    pub = sub.add_parser("publish", help="post to Instagram")
    pub.add_argument("--image-url", help="public JPEG URL (also the fallback if the Reel fails)")
    pub.add_argument("--video-url", help="public MP4 URL: posts a Reel")
    pub.add_argument("--both", action="store_true", help="post the image and the Reel (no fallback)")
    pub.add_argument("--caption-file", default="out/caption.txt")
    pub.set_defaults(func=cmd_publish)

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
