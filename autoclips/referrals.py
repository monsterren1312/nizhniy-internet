"""Пробный Pro для новых пользователей и реферальная программа.

Защита от накрутки: награда пригласившему — только когда приглашённый реально обработал первое видео,
не с того же IP, что и пригласивший, и не больше REF_MAX_REWARDS раз.
"""
import logging
import secrets

import billing
import config
import db

log = logging.getLogger("referrals")


def ensure_code(user: dict) -> str:
    if user.get("ref_code"):
        return user["ref_code"]
    while True:
        code = secrets.token_urlsafe(5).replace("-", "").replace("_", "")[:7].lower()
        if len(code) >= 5 and not db.user_by_ref(code):
            db.update_user(user["id"], ref_code=code)
            return code


def on_register(user: dict, ref_code: str | None, ip: str):
    """Новый пользователь: пробный Pro (или больше, если пришёл по приглашению)."""
    days = config.TRIAL_DAYS
    inviter = db.user_by_ref(ref_code.strip().lower()) if ref_code else None
    if inviter and inviter["id"] != user["id"] and inviter.get("signup_ip") != ip:
        db.update_user(user["id"], referred_by=inviter["id"])
        days = max(days, config.REF_FRIEND_DAYS)
    db.update_user(user["id"], signup_ip=ip)
    if days > 0 and not user.get("is_admin"):
        billing.grant(user["id"], "pro", days)
    ensure_code(db.get_user(user["id"]))


def on_job_done(uid: int):
    """Первое готовое видео приглашённого → бонус пригласившему."""
    u = db.get_user(uid)
    if not u or not u.get("referred_by") or u.get("ref_rewarded"):
        return
    inviter = db.get_user(u["referred_by"])
    if not inviter or inviter["blocked"] or db.rewards_count(inviter["id"]) >= config.REF_MAX_REWARDS:
        db.update_user(uid, ref_rewarded=2)   # 2 = награда не положена
        return
    plan = billing.active_plan(inviter)
    billing.grant(inviter["id"], plan if plan != "free" else "pro", config.REF_INVITER_DAYS)
    db.update_user(uid, ref_rewarded=1)
    log.info("Реферальный бонус: %s за %s", inviter["email"], u["email"])
    try:
        import emailer
        emailer.send(inviter["email"], f"{config.SITE_NAME}: +{config.REF_INVITER_DAYS} дней за друга 🎁",
                     f"Твой друг начал пользоваться сервисом — тебе начислено {config.REF_INVITER_DAYS} дней тарифа.")
    except Exception:
        pass
