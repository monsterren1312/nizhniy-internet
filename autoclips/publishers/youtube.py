"""YouTube Shorts: YouTube Data API v3, resumable upload."""
import json
from pathlib import Path
from urllib.parse import urlencode

import requests

import config
from . import accounts

# upload — публикация, readonly — статистика просмотров
SCOPE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"


def auth_url(redirect_uri: str, state: str) -> str:
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": config.YOUTUBE_CLIENT_ID, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state,
    })


def exchange_code(uid: int, code: str, redirect_uri: str):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": config.YOUTUBE_CLIENT_ID, "client_secret": config.YOUTUBE_CLIENT_SECRET,
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    }, timeout=30)
    r.raise_for_status()
    accounts.save(uid, "youtube", {"refresh_token": r.json()["refresh_token"]})


def _access_token(uid: int) -> str:
    rt = accounts.get(uid, "youtube").get("refresh_token")
    if not rt:
        raise RuntimeError("YouTube не подключён")
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": config.YOUTUBE_CLIENT_ID, "client_secret": config.YOUTUBE_CLIENT_SECRET,
        "refresh_token": rt, "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def publish(uid: int, video: Path, title: str, description: str, hashtags: list[str]) -> str:
    token = _access_token(uid)
    tags = [h.lstrip("#") for h in hashtags]
    if "Shorts" not in tags:
        tags.append("Shorts")
    body = {
        "snippet": {
            "title": title[:100],
            "description": (description + "\n\n" + " ".join("#" + t for t in tags))[:4900],
            "tags": tags[:15],
            "categoryId": "20",  # Gaming
        },
        "status": {"privacyStatus": config.YOUTUBE_PRIVACY, "selfDeclaredMadeForKids": False},
    }
    size = video.stat().st_size
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        data=json.dumps(body), timeout=60,
    )
    init.raise_for_status()
    with open(video, "rb") as f:
        up = requests.put(init.headers["Location"], data=f,
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
                          timeout=3600)
    up.raise_for_status()
    return f"https://youtube.com/shorts/{up.json()['id']}"


def post_id(result: str) -> str | None:
    return result.rsplit("/", 1)[-1] if "youtube.com/shorts/" in result else None
