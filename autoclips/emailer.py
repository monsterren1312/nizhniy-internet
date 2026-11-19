"""Письма: восстановление пароля и «клипы готовы». SMTP любого провайдера (Brevo/Resend — бесплатно)."""
import logging
import smtplib
import ssl
import threading
from email.message import EmailMessage
from pathlib import Path
from email.utils import formataddr

import config
import db

log = logging.getLogger("email")


def enabled() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_FROM)


def _base() -> str:
    return config.PUBLIC_BASE_URL or "http://localhost:8000"


def send(to: str, subject: str, text: str, html: str | None = None, sync: bool = False, attachments=None):
    if not enabled():
        log.info("SMTP не настроен — письмо «%s» для %s не отправлено", subject, to)
        return False

    def _do():
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = config.SMTP_FROM if "<" in config.SMTP_FROM else formataddr((config.SITE_NAME, config.SMTP_FROM))
        msg["To"] = to
        msg.set_content(text)
        if html:
            msg.add_alternative(html, subtype="html")
        for f in attachments or []:
            msg.add_attachment(Path(f).read_bytes(), maintype="application", subtype="zip", filename=Path(f).name)
        ctx = ssl.create_default_context()
        if config.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(config.SMTP_HOST, 465, context=ctx, timeout=30) as s:
                if config.SMTP_USER:
                    s.login(config.SMTP_USER, config.SMTP_PASSWORD)
                s.send_message(msg)
        else:
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as s:
                s.starttls(context=ctx)
                if config.SMTP_USER:
                    s.login(config.SMTP_USER, config.SMTP_PASSWORD)
                s.send_message(msg)
        return True

    if sync:
        return _do()

    def _bg():
        try:
            _do()
        except Exception as e:
            log.warning("Письмо %s не отправлено: %s", to, e)
    threading.Thread(target=_bg, daemon=True).start()
    return True


def _html(title: str, body: str, button: tuple[str, str] | None = None) -> str:
    btn = (f'<p><a href="{button[1]}" style="background:#9147ff;color:#fff;padding:12px 22px;border-radius:8px;'
           f'text-decoration:none;display:inline-block">{button[0]}</a></p>') if button else ""
    return (f'<div style="font-family:system-ui,Arial;max-width:520px;margin:auto;padding:24px">'
            f'<h2>🎬 {config.SITE_NAME}</h2><h3>{title}</h3><p>{body}</p>{btn}'
            f'<p style="color:#888;font-size:12px">Это автоматическое письмо, отвечать на него не нужно.</p></div>')


def password_reset(user: dict, link: str):
    send(user["email"], f"{config.SITE_NAME}: восстановление пароля",
         f"Чтобы задать новый пароль, перейди по ссылке (действует 1 час):\n{link}\n\n"
         "Если ты не запрашивал восстановление — просто проигнорируй письмо.",
         _html("Восстановление пароля", "Нажми кнопку, чтобы задать новый пароль. Ссылка действует 1 час. "
               "Если ты не запрашивал восстановление — просто проигнорируй письмо.", ("Задать новый пароль", link)))


def job_finished(job: dict, ok: bool, msg: str):
    u = db.get_user(job["user_id"])
    if not u or not u.get("notify_email"):
        return
    link = f"{_base()}/app"
    if ok:
        n = len(db.clips_for(job["id"]))
        what = "Перевод готов" if job["kind"] == "translate" else f"Готово клипов: {n}"
        send(u["email"], f"{config.SITE_NAME}: {what} ✅", f"{what}. Смотри: {link}",
             _html(what, "Можно посмотреть, поправить заголовки и опубликовать.", ("Открыть", link)))
    else:
        send(u["email"], f"{config.SITE_NAME}: задача #{job['id']} не выполнена",
             f"Ошибка: {msg[:300]}\n{link}", _html("Задача не выполнена", msg[:300], ("Открыть", link)))
