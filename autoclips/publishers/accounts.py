"""Хранилище подключённых аккаунтов (токены OAuth) в data/accounts.json."""
import json
import threading

import config

_PATH = config.DATA_DIR / "accounts.json"
_lock = threading.Lock()


def load() -> dict:
    if _PATH.exists():
        return json.loads(_PATH.read_text(encoding="utf-8"))
    return {}


def get(platform: str) -> dict:
    acc = load().get(platform, {})
    # значения из .env используются как запасной вариант
    env = {
        "youtube": {"refresh_token": config.YOUTUBE_REFRESH_TOKEN},
        "tiktok": {"access_token": config.TIKTOK_ACCESS_TOKEN},
        "instagram": {"access_token": config.INSTAGRAM_ACCESS_TOKEN, "user_id": config.INSTAGRAM_USER_ID},
    }.get(platform, {})
    return {**{k: v for k, v in env.items() if v}, **acc}


def save(platform: str, data: dict):
    with _lock:
        all_ = load()
        all_[platform] = {**all_.get(platform, {}), **data}
        _PATH.write_text(json.dumps(all_, ensure_ascii=False, indent=2), encoding="utf-8")


def remove(platform: str):
    with _lock:
        all_ = load()
        all_.pop(platform, None)
        _PATH.write_text(json.dumps(all_, ensure_ascii=False, indent=2), encoding="utf-8")


def connected() -> dict:
    return {
        "youtube": bool(get("youtube").get("refresh_token")),
        "tiktok": bool(get("tiktok").get("access_token")),
        "instagram": bool(get("instagram").get("access_token") and get("instagram").get("user_id")),
    }
