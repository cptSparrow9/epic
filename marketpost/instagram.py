"""Publish to Instagram with the official Graph API (content publishing).

The token is read from the IG_ACCESS_TOKEN environment variable and is never
printed or logged.
"""
from __future__ import annotations

import time

import requests

from . import config

API_VERSION = "v21.0"


class InstagramError(RuntimeError):
    pass


def _base() -> str:
    host = config.env("IG_API_HOST", "graph.facebook.com")
    return f"https://{host}/{API_VERSION}"


def _creds() -> tuple[str, str]:
    user_id, token = config.env("IG_USER_ID"), config.env("IG_ACCESS_TOKEN")
    if not user_id or not token:
        raise InstagramError("IG_USER_ID and IG_ACCESS_TOKEN must be set (in .env or GitHub secrets).")
    return user_id, token


def _call(method: str, path: str, token: str, **params) -> dict:
    params["access_token"] = token
    resp = requests.request(method, f"{_base()}/{path}", data=params if method == "POST" else None,
                            params=params if method == "GET" else None, timeout=60)
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code >= 400 or "error" in body:
        err = body.get("error", {})
        # Report Meta's message, never the request (which holds the token).
        raise InstagramError(f"Instagram API error {resp.status_code}: {err.get('message', resp.text[:300])}")
    return body


def check() -> str:
    """Confirm the token works. Returns the account's username."""
    user_id, token = _creds()
    return _call("GET", user_id, token, fields="username").get("username", "?")


def wait_for_url(url: str, timeout: int = 90) -> None:
    """Make sure the image is publicly reachable before Instagram fetches it."""
    deadline = time.time() + timeout
    while True:
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                return
        except requests.RequestException:
            pass
        if time.time() > deadline:
            raise InstagramError(f"Image is not publicly reachable: {url} (is the repo public?)")
        time.sleep(5)


def publish(image_url: str, caption: str) -> str:
    """Create a media container, wait for it, publish it. Returns the media id."""
    user_id, token = _creds()
    wait_for_url(image_url)

    container = _call("POST", f"{user_id}/media", token, image_url=image_url, caption=caption)["id"]

    for _ in range(30):
        status = _call("GET", container, token, fields="status_code").get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise InstagramError(f"Instagram could not process the image (status {status}).")
        time.sleep(5)
    else:
        raise InstagramError("Timed out waiting for Instagram to process the image.")

    return _call("POST", f"{user_id}/media_publish", token, creation_id=container)["id"]
