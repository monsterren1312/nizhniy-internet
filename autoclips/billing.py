"""Тарифы и оплата криптовалютой через CryptoCloud.

Безопасность: уведомлению (postback) не доверяем — статус счёта всегда перепроверяется
запросом к API CryptoCloud. Тариф включается только если счёт там реально оплачен.
"""
import logging
import threading
import time

import requests

import config
import db

log = logging.getLogger("billing")
_lock = threading.Lock()
DAY = 86400


def enabled() -> bool:
    return bool(config.CRYPTOCLOUD_API_KEY and config.CRYPTOCLOUD_SHOP_ID)


def active_plan(u: dict) -> str:
    plan = u.get("plan") or "free"
    if plan != "free" and (u.get("plan_until") or 0) < time.time():
        return "free"
    return plan if plan in config.PLANS else "free"


def limits(u: dict) -> dict:
    """Лимиты пользователя: тариф + индивидуальное значение минут от админа. Админы — без лимитов."""
    if u.get("is_admin"):
        return {"plan": "admin", "minutes": None, "jobs": 99, "watchers": 999, "live": True,
                "watermark": False, "media_mb": 100000}
    plan = active_plan(u)
    lim = dict(config.PLANS[plan], plan=plan)
    if u.get("minutes_limit") is not None:
        lim["minutes"] = u["minutes_limit"]
    return lim


def price(plan: str, months: int) -> float:
    base = config.PLANS[plan]["price"] * months
    return round(base * (100 - config.PERIODS.get(months, 0)) / 100, 2)


def _api(path: str, payload: dict) -> dict:
    r = requests.post(f"{config.CRYPTOCLOUD_API}{path}", json=payload, timeout=30,
                      headers={"Authorization": f"Token {config.CRYPTOCLOUD_API_KEY}"})
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"CryptoCloud: HTTP {r.status_code}")
    if r.status_code >= 400 or data.get("status") != "success":
        raise RuntimeError(f"CryptoCloud: {data.get('result') or data}")
    return data["result"]


def create_invoice(u: dict, plan: str, months: int) -> str:
    """Создаёт счёт и возвращает ссылку на страницу оплаты CryptoCloud."""
    if plan not in config.PLANS or plan == "free" or months not in config.PERIODS:
        raise ValueError("Неизвестный тариф")
    if config.PLANS[plan].get("soon"):
        raise ValueError(f"Тариф {config.PLANS[plan]['name']} ещё в разработке")
    if not enabled():
        raise RuntimeError("Оплата ещё не настроена администратором")
    amount = price(plan, months)
    pid = db.add_payment(user_id=u["id"], plan=plan, months=months, amount=amount,
                         currency=config.PRICE_CURRENCY, invoice="", link="", status="created")
    res = _api("/invoice/create", {
        "shop_id": config.CRYPTOCLOUD_SHOP_ID, "amount": amount, "currency": config.PRICE_CURRENCY,
        "order_id": f"ac-{pid}", "email": u["email"],
    })
    invoice = str(res.get("uuid") or "")
    link = res.get("link") or ""
    if not invoice or not link:
        db.update_payment(pid, status="error")
        raise RuntimeError("CryptoCloud не вернул ссылку на оплату")
    db.update_payment(pid, invoice=invoice, link=link)
    return link


def _norm(invoice: str) -> str:
    invoice = (invoice or "").strip()
    return invoice if invoice.upper().startswith("INV-") else f"INV-{invoice}"


def invoice_status(invoice: str) -> str:
    res = _api("/invoice/merchant/info", {"uuids": [_norm(invoice)]})
    items = res if isinstance(res, list) else [res]
    return str((items[0] or {}).get("status", "")).lower() if items else ""


def activate(payment: dict):
    """Включает/продлевает тариф. Тот же тариф продлевается, другой — начинается сейчас."""
    u = db.get_user(payment["user_id"])
    now = time.time()
    start = u["plan_until"] if active_plan(u) == payment["plan"] and u["plan_until"] > now else now
    db.update_user(u["id"], plan=payment["plan"], plan_until=start + payment["months"] * 30 * DAY)
    db.update_payment(payment["id"], status="paid", paid_at=now)
    log.info("Оплата #%s: %s → %s на %s мес.", payment["id"], u["email"], payment["plan"], payment["months"])


def check_payment(payment: dict) -> str:
    """Проверяет счёт в CryptoCloud и включает тариф при оплате. Возвращает статус."""
    if not payment or payment["status"] != "created" or not payment["invoice"]:
        return (payment or {}).get("status", "")
    with _lock:
        payment = db.get_payment(payment["id"])
        if payment["status"] != "created":
            return payment["status"]
        st = invoice_status(payment["invoice"])
        if st in ("paid", "overpaid"):
            activate(payment)
            return "paid"
        if st in ("canceled", "cancelled", "expired"):
            db.update_payment(payment["id"], status="canceled")
            return "canceled"
        return st or "created"


def handle_postback(data: dict) -> bool:
    """Уведомление от CryptoCloud. Находим платёж и перепроверяем его через API."""
    order = str(data.get("order_id") or "")
    payment = None
    if order.startswith("ac-") and order[3:].isdigit():
        payment = db.get_payment(int(order[3:]))
    if not payment and data.get("invoice_id"):
        payment = db.payment_by_invoice(_norm(str(data["invoice_id"])))
    if not payment:
        return False
    return check_payment(payment) == "paid"


def grant(uid: int, plan: str, days: int):
    """Ручная выдача тарифа админом."""
    if plan == "free" or days <= 0:
        db.update_user(uid, plan="free", plan_until=0)
        return
    u = db.get_user(uid)
    now = time.time()
    start = u["plan_until"] if active_plan(u) == plan and u["plan_until"] > now else now
    db.update_user(uid, plan=plan, plan_until=start + days * DAY)


def _poll_loop():
    """Подстраховка, если уведомление не дошло: каждые 2 минуты проверяем свежие неоплаченные счета."""
    while True:
        if enabled():
            for p in db.pending_payments(time.time() - 2 * DAY):
                try:
                    check_payment(p)
                except Exception as e:
                    log.debug("check payment %s: %s", p["id"], e)
        time.sleep(120)


def start():
    threading.Thread(target=_poll_loop, daemon=True, name="billing").start()
