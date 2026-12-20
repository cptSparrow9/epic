"""Settings, read from environment variables (and a local .env file if present)."""
from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Toronto")
ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Load KEY=VALUE lines from .env without overriding real env vars."""
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key, value)


_load_dotenv()


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


BRAND_HANDLE = env("BRAND_HANDLE", "")

# Show at most this many assets per post (the biggest moves).
MAX_STOCKS = max(1, min(5, int(env("MAX_STOCKS", "5"))))

# Theme lists, labels, hashtags and news feeds live in themes.py.
