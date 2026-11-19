"""TikTok: Content Posting API (Direct Post, загрузка файла чанками).

Важно: пока приложение TikTok не прошло аудит, публиковать можно только с privacy_level=SELF_ONLY.
"""
import math
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

import config
from . import accounts

API = "https://open.tiktokapis.com/v2"
CHUNK = 10 * 1024 * 1024


def auth_url(redirect_uri: str, state: str) -> str:
    return "https://www.tiktok.com/v2/auth/authorize/?" + urlencode({
        "client_key": config.TIKTOK_CLIENT_KEY, "response_type": "code",
        "scope": "user.info.basic,video.publish,video.upload,video.list",
        "redirect_uri": redirect_uri, "state": state,
    })


def _token_request(uid: int, data: dict):
    r = requests.post(f"{API}/oauth/token/", data={
        "client_key": config.TIKTOK_CLIENT_KEY, "client_secret": config.TIKTOK_CLIENT_SECRET, **data,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    r.raise_for_status()
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(f"TikTok OAuth: {j}")
    accounts.save(uid, "tiktok", {
        "access_token": j["access_token"], "refresh_token": j.get("refresh_token", ""),
        "expires_at": time.time() + int(j.get("expires_in", 86400)) - 300, "open_id": j.get("open_id", ""),
    })


def exchange_code(uid: int, code: str, redirect_uri: str):
    _token_request(uid, {"code": code, "grant_type": "authorization_code", "redirect_uri": redirect_uri})


def _access_token(uid: int) -> str:
    acc = accounts.get(uid, "tiktok")
    if acc.get("refresh_token") and acc.get("expires_at", 0) < time.time() and config.TIKTOK_CLIENT_KEY:
        _token_request(uid, {"grant_type": "refresh_token", "refresh_token": acc["refresh_token"]})
        acc = accounts.get(uid, "tiktok")
    if not acc.get("access_token"):
        raise RuntimeError("TikTok не подключён")
    return acc["access_token"]


def publish(uid: int, video: Path, title: str, description: str, hashtags: list[str]) -> str:
    token = _access_token(uid)
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}
    size = video.stat().st_size
    chunk = size if size < CHUNK * 2 else CHUNK
    count = max(1, size // chunk)
    caption = f"{description} " + " ".join("#" + t.lstrip("#") for t in hashtags)
    r = requests.post(f"{API}/post/publish/video/init/", headers=h, json={
        "post_info": {"title": caption[:2200], "privacy_level": config.TIKTOK_PRIVACY,
                      "disable_duet": False, "disable_comment": False, "disable_stitch": False},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                        "chunk_size": chunk, "total_chunk_count": count},
    }, timeout=60)
    j = r.json()
    if j.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok init: {j['error']}")
    upload_url, publish_id = j["data"]["upload_url"], j["data"]["publish_id"]
    with open(video, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            data = f.read(end - start + 1)
            requests.put(upload_url, data=data, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}",
            }).raise_for_status()
    # ждём обработки
    for _ in range(60):
        time.sleep(5)
        s = requests.post(f"{API}/post/publish/status/fetch/", headers=h,
                          json={"publish_id": publish_id}, timeout=30).json()
        status = s.get("data", {}).get("status")
        if status == "PUBLISH_COMPLETE":
            ids = s["data"].get("publicaly_available_post_id") or []
            return f"tiktok-video:{ids[0]}" if ids else f"tiktok:{publish_id}"
        if status == "FAILED":
            raise RuntimeError(f"TikTok: {s['data'].get('fail_reason')}")
    return f"tiktok:{publish_id} (обрабатывается)"


def post_id(result: str) -> str | None:
    return result.split(":", 1)[1] if result.startswith("tiktok-video:") else None
