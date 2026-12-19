"""Command line.

  python -m marketpost build [--out out] [--force] [--respect-schedule]
      Fetch prices and news, write out/post.jpg, out/caption.txt, out/meta.json.

  python -m marketpost publish --image-url URL --caption-file out/caption.txt
      Post to Instagram (needs IG_USER_ID and IG_ACCESS_TOKEN).

  python -m marketpost check-token
      Confirm the Instagram token works; prints only the account's username.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from . import caption, config, image, instagram, market, news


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


def cmd_build(args) -> int:
    now = datetime.now(config.TZ)
    today = now.date()

    if args.respect_schedule:
        if now.weekday() >= 5:
            return _skip("weekend")
        # Two cron entries cover EST and EDT; only the one landing near 5:30 pm runs.
        if not (17 <= now.hour < 19):
            return _skip(f"outside the posting window (Toronto time {now:%H:%M})")

    print("Fetching closing prices…")
    indices = market.fetch_all()
    for ix in indices:
        print(f"  {ix.name}: {ix.close:,.2f} ({ix.pct:+.2f}%) as of {ix.as_of}")

    if not args.force and all(ix.as_of != today for ix in indices):
        return _skip("both markets were closed today")

    print("Fetching headlines…")
    top = news.top_headline()
    print(f"  {top.source}: {top.title}" if top else "  no suitable headline found")

    out = Path(args.out)
    image.render(indices, top, today, out / "post.jpg")
    text = caption.build(indices, top, today)
    (out / "caption.txt").write_text(text)
    meta = {
        "date": today.isoformat(),
        "stamp": now.strftime("%Y-%m-%d-%H%M"),
        "indices": [{"name": i.name, "close": i.close, "pct": round(i.pct, 3), "as_of": i.as_of.isoformat()}
                    for i in indices],
        "headline": {"title": top.title, "source": top.source, "link": top.link} if top else None,
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"\nWrote {out / 'post.jpg'} and {out / 'caption.txt'}\n\n{text}")
    _github_output(skip="false", stamp=meta["stamp"])
    return 0


def cmd_publish(args) -> int:
    text = Path(args.caption_file).read_text()
    media_id = instagram.publish(args.image_url, text)
    print(f"Published to Instagram. Media id: {media_id}")
    return 0


def cmd_check(_args) -> int:
    print(f"Token works for Instagram account: @{instagram.check()}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="marketpost")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="make the image and caption")
    b.add_argument("--out", default="out")
    b.add_argument("--force", action="store_true", help="build even if markets were closed")
    b.add_argument("--respect-schedule", action="store_true", help="only run near 5:30 pm Toronto time")
    b.set_defaults(func=cmd_build)

    pub = sub.add_parser("publish", help="post to Instagram")
    pub.add_argument("--image-url", required=True)
    pub.add_argument("--caption-file", default="out/caption.txt")
    pub.set_defaults(func=cmd_publish)

    c = sub.add_parser("check-token", help="check the Instagram token")
    c.set_defaults(func=cmd_check)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except instagram.InstagramError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
