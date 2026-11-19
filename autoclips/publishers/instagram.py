"""Instagram Reels: Instagram API with Instagram Login (бизнес/автор аккаунт).

Загрузка идёт напрямую файлом (resumable upload), публичный URL не нужен.
"""
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

import config
from . import accounts

GRAPH = "https://graph.instagram.com/v21.0"


def auth_url(redirect_uri: str, state: str) -> str:
    return "https://www.instagram.com/oauth/authorize?" + urlencode({
        "client_id": config.INSTAGRAM_APP_ID, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights",
        "state": state,
    })


def exchange_code(uid: int, code: str, redirect_uri: str):
    r = requests.post("https://api.instagram.com/oauth/access_token", data={
        "client_id": config.INSTAGRAM_APP_ID, "client_secret": config.INSTAGRAM_APP_SECRET,
        "grant_type": "authorization_code", "redirect_uri": redirect_uri, "code": code,
    }, timeout=30)
    r.raise_for_status()
    short = r.json()
    # меняем на долгоживущий токен (60 дней)
    lr = requests.get("https://graph.instagram.com/access_token", params={
        "grant_type": "ig_exchange_token", "client_secret": config.INSTAGRAM_APP_SECRET,
        "access_token": short["access_token"],
    }, timeout=30)
    lr.raise_for_status()
    tok = lr.json()["access_token"]
    me = requests.get(f"{GRAPH}/me", params={"fields": "user_id,username", "access_token": tok}, timeout=30).json()
    accounts.save(uid, "instagram", {"access_token": tok, "user_id": str(me.get("user_id") or short.get("user_id")),
                                "username": me.get("username", ""), "refreshed_at": time.time()})


def _refresh_if_needed(uid: int, acc: dict) -> dict:
    if time.time() - acc.get("refreshed_at", time.time()) > 30 * 86400:
        r = requests.get("https://graph.instagram.com/refresh_access_token", params={
            "grant_type": "ig_refresh_token", "access_token": acc["access_token"]}, timeout=30)
        if r.ok:
            accounts.save(uid, "instagram", {"access_token": r.json()["access_token"], "refreshed_at": time.time()})
            acc = accounts.get(uid, "instagram")
    return acc


def publish(uid: int, video: Path, title: str, description: str, hashtags: list[str]) -> str:
    acc = accounts.get(uid, "instagram")
    if not acc.get("access_token") or not acc.get("user_id"):
        raise RuntimeError("Instagram не подключён")
    acc = _refresh_if_needed(uid, acc)
    tok, ig_id = acc["access_token"], acc["user_id"]
    caption = f"{description}\n\n" + " ".join("#" + t.lstrip("#") for t in hashtags)
    c = requests.post(f"{GRAPH}/{ig_id}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
        "share_to_feed": "true", "access_token": tok,
    }, timeout=60)
    c.raise_for_status()
    container = c.json()["id"]
    size = video.stat().st_size
    with open(video, "rb") as f:
        up = requests.post(f"https://rupload.facebook.com/ig-api-upload/v21.0/{container}", data=f,
                           headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size)},
                           timeout=3600)
    up.raise_for_status()
    for _ in range(90):
        time.sleep(5)
        st = requests.get(f"{GRAPH}/{container}", params={"fields": "status_code,status", "access_token": tok},
                          timeout=30).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram обработка: {st.get('status')}")
    p = requests.post(f"{GRAPH}/{ig_id}/media_publish", data={"creation_id": container, "access_token": tok},
                      timeout=60)
    p.raise_for_status()
    return f"instagram:{p.json()['id']}"


def post_id(result: str) -> str | None:
    return result.split(":", 1)[1] if result.startswith("instagram:") else None
