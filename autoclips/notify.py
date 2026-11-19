"""Telegram: уведомления о клипах (с кнопками «Опубликовать/Пропустить») и бот-пульт.

Отправь боту ссылку → нарезка. «/tr ссылка» → перевод с озвучкой. /status — последние задачи.
"""
import json
import logging
import re
import threading
import time
from pathlib import Path

import requests

import settings

log = logging.getLogger("telegram")
URL_RE = re.compile(r"https?://\S+")


def _api(method: str, **kw):
    token = settings.get("telegram_bot_token")
    if not token:
        return None
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=kw.pop("_timeout", 60), **kw)
        return r.json()
    except Exception as e:
        log.warning("Telegram %s: %s", method, e)
        return None


def enabled() -> bool:
    return bool(settings.get("telegram_bot_token") and settings.get("telegram_chat_id"))


def send(text: str, buttons: list[list[tuple[str, str]]] | None = None, chat_id: str | None = None):
    if not settings.get("telegram_bot_token"):
        return
    data = {"chat_id": chat_id or settings.get("telegram_chat_id"), "text": text[:4000],
            "parse_mode": "HTML", "disable_web_page_preview": True}
    if buttons:
        data["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row]
                                                               for row in buttons]})
    if data["chat_id"]:
        _api("sendMessage", data=data)


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def clip_ready(clip: dict, review: bool):
    if not enabled():
        return
    cap = (f"🎬 <b>{_esc(clip['title'])}</b>\n{_esc(clip['description'])}\n"
           f"{' '.join('#' + h for h in clip['hashtags'])}")
    if clip.get("score"):
        cap = f"🔥 {clip['score']}/10\n" + cap
    kb = None
    if review:
        kb = json.dumps({"inline_keyboard": [[
            {"text": "✅ Опубликовать", "callback_data": f"pub:{clip['id']}"},
            {"text": "🗓 В очередь", "callback_data": f"queue:{clip['id']}"},
            {"text": "❌ Пропустить", "callback_data": f"skip:{clip['id']}"}]]})
    p = Path(clip["path"])
    data = {"chat_id": settings.get("telegram_chat_id"), "caption": cap[:1000], "parse_mode": "HTML",
            "supports_streaming": "true"}
    if kb:
        data["reply_markup"] = kb
    if p.exists() and p.stat().st_size < 49 * 1024 * 1024:
        with open(p, "rb") as f:
            _api("sendVideo", data=data, files={"video": f}, _timeout=300)
    else:
        send(cap + "\n(файл больше 50 МБ — смотри в панели)")


# ---------------- бот-пульт ----------------

def _handle_message(msg: dict):
    import db
    import jobs
    chat = str(msg["chat"]["id"])
    text = (msg.get("text") or "").strip()
    owner = settings.get("telegram_chat_id")
    if text.startswith("/start"):
        send(f"Привет! Твой chat id: <code>{chat}</code>\nВпиши его в Настройки панели AutoClips.\n\n"
             "Пришли ссылку на стрим/видео — нарежу клипы.\n<code>/tr ссылка</code> — перевод с озвучкой.\n"
             "/status — последние задачи.", chat_id=chat)
        return
    if not owner or chat != owner:
        send("⛔ Этот бот приватный.", chat_id=chat)
        return
    if text.startswith("/status"):
        lines = [f"#{j['id']} {j['kind']} — {j['status']}: {j['progress']}" for j in db.list_jobs(8)]
        send("\n".join(lines) or "Задач нет")
        return
    m = URL_RE.search(text)
    if not m:
        send("Пришли ссылку на видео или стрим 🙂")
        return
    url = m.group(0)
    pid = int(settings.get("default_preset_id") or 1)
    kind = "translate" if text.lower().startswith(("/tr", "перевод", "/translate")) else "clips"
    jid = jobs.submit(kind, url, pid)
    send(f"✅ Задача #{jid} ({'перевод' if kind == 'translate' else 'нарезка'}) запущена")


def _handle_callback(cb: dict):
    import db
    import jobs
    action, _, cid = cb.get("data", "").partition(":")
    clip = db.get_clip(int(cid or 0))
    note = "Клип не найден"
    if clip:
        preset = jobs.preset_of_clip(clip)
        if action == "pub":
            res = jobs.publish_clip(clip["id"], preset["publish"]["platforms"] or [])
            note = "Опубликовано: " + ", ".join(f"{k}: {v}" for k, v in res.items()) if res else \
                "В шаблоне не выбраны площадки"
        elif action == "queue":
            jobs.schedule_clip(clip["id"], preset)
            note = "Добавлено в очередь публикаций 🗓"
        elif action == "skip":
            db.update_clip(clip["id"], status="rejected")
            note = "Пропущено"
    _api("answerCallbackQuery", data={"callback_query_id": cb["id"], "text": note[:190]})
    if cb.get("message"):
        send(note, chat_id=str(cb["message"]["chat"]["id"]))


def _poll():
    offset = 0
    while True:
        if not settings.get("telegram_bot_token"):
            time.sleep(30)
            continue
        res = _api("getUpdates", data={"offset": offset, "timeout": 50}, _timeout=70)
        if not res or not res.get("ok"):
            time.sleep(10)
            continue
        for u in res.get("result") or []:
            offset = u["update_id"] + 1
            try:
                if "message" in u:
                    _handle_message(u["message"])
                elif "callback_query" in u:
                    _handle_callback(u["callback_query"])
            except Exception as e:
                log.exception("Ошибка обработки апдейта")
                send(f"⚠️ Ошибка: {_esc(str(e))[:500]}")


def start_bot():
    threading.Thread(target=_poll, daemon=True, name="telegram-bot").start()
