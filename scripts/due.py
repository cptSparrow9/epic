"""Print the themes that should post now (space-separated). Standard library only.

  python scripts/due.py --existing posts.txt [--theme all|ai|...] [--manual] [--force]

Scheduled (hourly) runs: a theme is due from its posting hour for 3 hours,
once per day. Manual runs: the chosen theme(s), unless already posted today
(use --force to post again).
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from marketpost.themes import THEMES  # noqa: E402

WINDOW_HOURS = 3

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
    done = any(line.startswith(f"posts/{today}-{key}-") and line.endswith(".done")
               for line in existing.splitlines())
    if args.manual:
        if args.theme in ("all", key) and (args.force or not done):
            due.append(key)
    elif theme.hour <= now.hour < theme.hour + WINDOW_HOURS and not done:
        due.append(key)
print(" ".join(due))
