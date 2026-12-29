"""Print the themes that should post now (space-separated). Standard library only.

  python scripts/due.py --existing posts.txt [--theme all|ai|...] [--manual] [--force]

Scheduled runs: a theme is due during its window (by default its posting
hour plus 3 hours; the morning brief 8:45-9:25 am on weekdays), once per day. Manual runs: the chosen theme(s), unless already posted today
(use --force to post again).
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marketpost.themes import THEMES  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--existing", help="file listing post files already on the post-images branch")
p.add_argument("--theme", default="all")
p.add_argument("--manual", action="store_true")
p.add_argument("--force", action="store_true")
args = p.parse_args()

now = datetime.now(ZoneInfo("America/Toronto"))
today = now.strftime("%Y-%m-%d")
existing = Path(args.existing).read_text() if args.existing and Path(args.existing).exists() else ""

due = []
for key, theme in THEMES.items():
    # Done = a post for this theme today that was published (or opened as a draft).
    # Repeatable themes (breaking news) are done once they reach max_per_day.
    n_done = sum(line.startswith(f"posts/{today}-{key}-") and line.endswith(".done")
                 for line in existing.splitlines())
    done = n_done >= theme.max_per_day
    if args.manual:
        if args.theme in ("all", key) and (args.force or not done):
            due.append(key)
    else:
        start, end = theme.window_minutes
        minute = now.hour * 60 + now.minute
        if theme.weekdays_only and now.weekday() >= 5:
            continue
        if theme.days and now.weekday() not in theme.days:
            continue
        if start <= minute < end and not done:
            due.append(key)
print(" ".join(due))
