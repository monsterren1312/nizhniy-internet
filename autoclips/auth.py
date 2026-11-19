"""Регистрация, вход, сессии. Пароли хранятся как scrypt-хэш."""
import hashlib
import hmac
import re
import secrets
import time
from collections import defaultdict

from fastapi import HTTPException, Request

import config
import db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_attempts: dict[str, list[float]] = defaultdict(list)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


def rate_limited(key: str, limit: int = 10, window: int = 600) -> bool:
    """Не больше limit попыток входа/регистрации за window секунд с одного IP."""
    now = time.time()
    _attempts[key] = [t for t in _attempts[key] if now - t < window]
    if len(_attempts[key]) >= limit:
        return True
    _attempts[key].append(now)
    return False


def register(email: str, password: str, name: str = "") -> dict:
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        raise ValueError("Некорректный email")
    if len(password) < 8:
        raise ValueError("Пароль должен быть не короче 8 символов")
    if db.user_by_email(email):
        raise ValueError("Такой email уже зарегистрирован")
    first = db.count_users() == 0
    is_admin = first or email in config.ADMIN_EMAILS
    if not config.ALLOW_SIGNUP and not is_admin:
        raise ValueError("Регистрация временно закрыта")
    uid = db.create_user(email, name.strip()[:60] or email.split("@")[0], hash_password(password), is_admin)
    return db.get_user(uid)


def login(email: str, password: str) -> dict:
    u = db.user_by_email(email.strip())
    if not u or not verify_password(password, u["pw_hash"]):
        raise ValueError("Неверный email или пароль")
    if u["blocked"]:
        raise ValueError("Аккаунт заблокирован")
    db.update_user(u["id"], last_login=time.time())
    return u


def current_user(request: Request) -> dict | None:
    uid = request.session.get("uid")
    u = db.get_user(uid) if uid else None
    if u and u["blocked"]:
        request.session.clear()
        return None
    return u


def require_user(request: Request) -> dict:
    u = current_user(request)
    if not u:
        raise HTTPException(303, headers={"Location": f"/login?next={request.url.path}"})
    return u


def require_admin(request: Request) -> dict:
    u = require_user(request)
    if not u["is_admin"]:
        raise HTTPException(403, "Только для администратора")
    return u


def minutes_limit(u: dict) -> int | None:
    """None = без лимита."""
    if u["is_admin"]:
        return None
    return u["minutes_limit"] if u["minutes_limit"] is not None else config.FREE_MINUTES_PER_DAY
