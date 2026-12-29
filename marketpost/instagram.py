"""Publish to Instagram with Meta's official API (content publishing).

Default: "Instagram API with Unified Login" (graph.facebook.com), the setup
Meta gives new apps since late 2026. Its token is a system-user token whose
expiry you choose (it can be "Never"). For an older app that uses
"Instagram Login", set IG_API_HOST=graph.instagram.com.

The token is read from IG_ACCESS_TOKEN, sent in an Authorization header,
and never printed or logged.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

from . import config


class InstagramError(RuntimeError):
    pass


def _host() -> str:
    return config.env("IG_API_HOST", "graph.facebook.com")


def _base() -> str:
    # Meta retires each version about two years after release; v21.0 ends on 2027-01-21.
    return f"https://{_host()}/{config.env('IG_API_VERSION', 'v27.0')}"


def _token() -> str:
    token = config.env("IG_ACCESS_TOKEN")
    if not token:
        raise InstagramError("IG_ACCESS_TOKEN is not set (in .env or GitHub secrets).")
    return token


def _call(method: str, path: str, token: str, base: str | None = None, **params) -> dict:
    resp = requests.request(
        method, f"{base or _base()}/{path}",
        headers={"Authorization": f"Bearer {token}"},
        data=params if method == "POST" else None,
        params=params if method == "GET" else None,
        timeout=60,
    )
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code >= 400 or "error" in body:
        err = body.get("error", {})
        # Report Meta's message only, never the request (which holds the token).
        raise InstagramError(f"Instagram API error {resp.status_code}: {err.get('message', resp.text[:300])}")
    return body


def _user_id(token: str) -> str:
    """IG_USER_ID if set; otherwise looked up from the token."""
    uid = config.env("IG_USER_ID")
    if uid:
        return uid
    if _host() == "graph.instagram.com":  # Instagram Login
        return str(_call("GET", "me", token, fields="user_id")["user_id"])
    # Unified Login: the token belongs to a system user with Instagram accounts assigned.
    accounts = _call("GET", "me/assigned_instagram_accounts", token, fields="id,username").get("data", [])
    if len(accounts) == 1:
        return str(accounts[0]["id"])
    if not accounts:
        raise InstagramError("No Instagram account is connected to this token. Generate it again with your account added.")
    names = ", ".join(f"@{a.get('username')} ({a['id']})" for a in accounts)
    raise InstagramError(f"Several Instagram accounts on this token: {names}. Set IG_USER_ID to the one to post to.")


def check() -> tuple[str, str]:
    """Confirm the token works. Returns (username, Instagram user id)."""
    token = _token()
    uid = _user_id(token)
    return _call("GET", uid, token, fields="username").get("username", "?"), uid


def wait_for_url(url: str, kind: str = "image", timeout: int = 90) -> None:
    """Make sure the file is publicly reachable (with the right type) before Instagram fetches it."""
    deadline = time.time() + timeout
    while True:
        try:
            r = requests.head(url, timeout=20, allow_redirects=True)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith(f"{kind}/"):
                return
        except requests.RequestException:
            pass
        if time.time() > deadline:
            hint = "is the repo public?" if kind == "image" else "is GitHub Pages switched on?"
            raise InstagramError(f"{kind.title()} is not publicly reachable: {url} ({hint})")
        time.sleep(5)


def _publish_container(uid: str, container: str, token: str) -> str:
    """media_publish, retrying while Instagram says the media isn't ready yet.
    Before each retry, check the container wasn't published already (no duplicates)."""
    for attempt in range(6):
        try:
            return _call("POST", f"{uid}/media_publish", token, creation_id=container)["id"]
        except InstagramError as exc:
            if "not available" not in str(exc).lower() and "not ready" not in str(exc).lower():
                raise
            time.sleep(10 * (attempt + 1))
            status = _call("GET", container, token, fields="status_code").get("status_code")
            if status == "PUBLISHED":
                return f"(container {container}, published)"
    raise InstagramError("Instagram kept saying the media isn't ready (Media ID is not available).")


def _wait_container(container: str, token: str, tries: int, every: int) -> None:
    for _ in range(tries):
        status = _call("GET", container, token, fields="status_code").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise InstagramError(f"Instagram could not process the media (status {status}).")
        time.sleep(every)
    raise InstagramError("Timed out waiting for Instagram to process the media.")


def publish(image_url: str, caption: str) -> str:
    """Create a media container, wait for it, publish it. Returns the media id."""
    token = _token()
    uid = _user_id(token)
    wait_for_url(image_url, kind="image")

    container = _call("POST", f"{uid}/media", token, image_url=image_url, caption=caption)["id"]
    _wait_container(container, token, tries=30, every=5)
    return _publish_container(uid, container, token)


def publish_reel(video_url: str, caption: str, thumb_offset_ms: int = 8000, trial: bool = False) -> str:
    """Publish a Reel (also shown in the main feed). Returns the media id.

    trial=True makes it a trial Reel: Instagram shows it to non-followers first and adds it to
    the profile on its own if it does well. If the account can't post trial Reels, it is
    posted as a normal Reel instead."""
    token = _token()
    uid = _user_id(token)
    wait_for_url(video_url, kind="video", timeout=300)  # GitHub Pages can take a minute or two

    params = dict(media_type="REELS", video_url=video_url, caption=caption, thumb_offset=str(thumb_offset_ms))
    container = None
    if trial:
        try:
            container = _call("POST", f"{uid}/media", token, **params,
                              trial_params='{"graduation_strategy":"SS_PERFORMANCE"}')["id"]
            print("Posting as a trial Reel (shown to non-followers first).")
        except InstagramError as exc:
            print(f"Trial Reel not available ({exc}); posting a normal Reel.")
    if container is None:
        container = _call("POST", f"{uid}/media", token, **params, share_to_feed="true")["id"]
    _wait_container(container, token, tries=60, every=10)  # video processing: up to 10 minutes
    return _publish_container(uid, container, token)


def refresh(out_file: Path) -> int:
    """Renew a long-lived Instagram Login token (valid 60 days; must be over 24 hours old).
    Writes the new token to out_file (never to the screen). Returns days until expiry."""
    if _host() != "graph.instagram.com":
        raise InstagramError("Token refresh only applies to Instagram Login tokens. "
                             "Unified Login tokens set to never expire need no refresh.")
    body = _call("GET", "refresh_access_token", _token(), base=f"https://{_host()}",
                 grant_type="ig_refresh_token")
    out_file.write_text(body["access_token"])
    out_file.chmod(0o600)
    return int(body.get("expires_in", 0)) // 86400


def publish_story_video(video_url: str) -> str:
    """Publish a video Story (visible for 24 hours). Returns the media id."""
    token = _token()
    uid = _user_id(token)
    wait_for_url(video_url, kind="video", timeout=300)
    container = _call("POST", f"{uid}/media", token, media_type="STORIES", video_url=video_url)["id"]
    _wait_container(container, token, tries=60, every=10)
    return _publish_container(uid, container, token)


def publish_story(image_url: str) -> str:
    """Publish an image Story (visible for 24 hours). Returns the media id."""
    token = _token()
    uid = _user_id(token)
    wait_for_url(image_url, kind="image")
    container = _call("POST", f"{uid}/media", token, media_type="STORIES", image_url=image_url)["id"]
    _wait_container(container, token, tries=30, every=5)
    return _publish_container(uid, container, token)


# ---------- reading stats (for the weekly report) ----------

MEDIA_FIELDS = "id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink"


def account() -> dict:
    """Username and follower count (needs only instagram_basic)."""
    token = _token()
    uid = _user_id(token)
    return _call("GET", uid, token, fields="username,followers_count,media_count")


def recent_media(since_ts: float, limit: int = 200) -> list[dict]:
    """Posts and Reels published after since_ts (unix time), newest first."""
    from datetime import datetime

    token = _token()
    uid = _user_id(token)
    out, after = [], None
    while len(out) < limit:
        params = {"fields": MEDIA_FIELDS, "limit": "50"}
        if after:
            params["after"] = after
        page = _call("GET", f"{uid}/media", token, **params)
        items = page.get("data", [])
        for m in items:
            ts = datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
            if ts < since_ts:
                return out
            m["ts"] = ts
            out.append(m)
        after = page.get("paging", {}).get("cursors", {}).get("after")
        if not items or not page.get("paging", {}).get("next"):
            break
    return out


class NoInsights(InstagramError):
    """The token lacks instagram_manage_insights."""


def media_insights(media_id: str) -> dict:
    """Reach, views, saves, shares for one post (needs instagram_manage_insights).
    Returns {} if Instagram has no data for that post yet."""
    token = _token()
    for metrics in ("reach,views,saved,shares,total_interactions", "reach,saved,shares"):
        try:
            body = _call("GET", f"{media_id}/insights", token, metric=metrics)
            return {d["name"]: (d.get("values") or [{}])[0].get("value", 0) for d in body.get("data", [])}
        except InstagramError as exc:
            msg = str(exc).lower()
            if "permission" in msg or "(#10)" in msg or "(#200)" in msg or "403" in msg:
                raise NoInsights(str(exc)) from exc
            continue  # a metric not offered for this kind of post: try the smaller set
    return {}


def publish_carousel(image_urls: list[str], caption: str) -> str:
    """Publish 2-10 images as one carousel post. Returns the media id."""
    if not 2 <= len(image_urls) <= 10:
        raise InstagramError(f"A carousel needs 2-10 images, got {len(image_urls)}.")
    token = _token()
    uid = _user_id(token)
    children = []
    for url in image_urls:
        wait_for_url(url, kind="image")
        cid = _call("POST", f"{uid}/media", token, image_url=url, is_carousel_item="true")["id"]
        _wait_container(cid, token, tries=30, every=3)
        children.append(cid)
    parent = _call("POST", f"{uid}/media", token, media_type="CAROUSEL", children=",".join(children),
                   caption=caption)["id"]
    _wait_container(parent, token, tries=30, every=5)
    return _publish_container(uid, parent, token)
