"""Подключённые аккаунты соцсетей — у каждого пользователя свои (таблица accounts)."""
import db


def get(user_id: int, platform: str) -> dict:
    return db.get_account(user_id, platform)


def save(user_id: int, platform: str, data: dict):
    db.save_account(user_id, platform, data)


def remove(user_id: int, platform: str):
    db.remove_account(user_id, platform)


def connected(user_id: int) -> dict:
    ig = get(user_id, "instagram")
    return {
        "youtube": bool(get(user_id, "youtube").get("refresh_token")),
        "tiktok": bool(get(user_id, "tiktok").get("access_token")),
        "instagram": bool(ig.get("access_token") and ig.get("user_id")),
    }
