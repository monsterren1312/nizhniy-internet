"""Диагностика: одна кнопка проверяет всё, что нужно сайту, и объясняет, как исправить проблему."""
import importlib
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import requests

import config

_state = {"running": False, "started": 0.0, "finished": 0.0, "results": []}
_lock = threading.Lock()


def _r(group, name, status, detail="", fix=""):
    return {"group": group, "name": name, "status": status, "detail": detail, "fix": fix}


def _check_tools():
    out = []
    ff = shutil.which("ffmpeg")
    if not ff:
        return [_r("Видео", "ffmpeg", "fail", "не найден", "Установи ffmpeg (в Docker-образе он уже есть)")]
    ver = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    out.append(_r("Видео", "ffmpeg", "ok", ver[:80]))
    filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    out.append(_r("Видео", "Субтитры (libass)", "ok" if " ass " in filters else "fail",
                  "" if " ass " in filters else "ffmpeg собран без libass",
                  "Нужна сборка ffmpeg с libass (в Docker-образе есть)"))
    try:
        import yt_dlp
        out.append(_r("Видео", "yt-dlp (скачивание по ссылке)", "ok", yt_dlp.version.__version__,
                      "Если перестали качаться видео с YouTube/Twitch — обнови: docker compose up -d --build"))
    except Exception as e:
        out.append(_r("Видео", "yt-dlp", "fail", str(e), "pip install -U yt-dlp"))
    try:
        import cv2
        ok = Path(cv2.data.haarcascades, "haarcascade_frontalface_default.xml").exists()
        out.append(_r("Видео", "Слежение за лицом (OpenCV)", "ok" if ok else "warn", cv2.__version__,
                      "" if ok else "Установи opencv-python-headless версии 4.x"))
    except Exception:
        out.append(_r("Видео", "Слежение за лицом (OpenCV)", "warn", "не установлен",
                      "pip install 'opencv-python-headless<5' — без него кадр режется по центру"))
    return out


def _check_server():
    out = []
    du = shutil.disk_usage(config.DATA_DIR)
    free_gb = du.free / 1e9
    out.append(_r("Сервер", "Свободное место", "ok" if free_gb > 20 else "warn" if free_gb > 5 else "fail",
                  f"{free_gb:.1f} ГБ свободно из {du.total / 1e9:.0f}",
                  "Освободи место или уменьши KEEP_SOURCES_DAYS / KEEP_CLIPS_DAYS"))
    cpus = os.cpu_count() or 1
    out.append(_r("Сервер", "Процессор", "ok" if cpus >= 4 else "warn", f"{cpus} ядер, задач одновременно: {config.WORKERS}",
                  "Для быстрой обработки нужно 4+ ядра"))
    out.append(_r("Сайт", "Адрес сайта (PUBLIC_BASE_URL)", "ok" if config.PUBLIC_BASE_URL.startswith("https://") else "warn",
                  config.PUBLIC_BASE_URL or "не задан",
                  "Впиши PUBLIC_BASE_URL=https://твой-домен — без него не работают соцсети, оплата и письма"))
    out.append(_r("Сайт", "Секретный ключ (SECRET_KEY)", "ok" if os.environ.get("SECRET_KEY") else "warn",
                  "задан" if os.environ.get("SECRET_KEY") else "сгенерирован автоматически",
                  "Лучше задать SECRET_KEY в .env, чтобы входы не сбрасывались при переносе сервера"))
    return out


def _check_whisper():
    try:
        importlib.import_module("faster_whisper")
    except Exception as e:
        return [_r("ИИ", "Распознавание речи (Whisper)", "fail", str(e), "pip install faster-whisper")]
    hf = Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface"))
    cached = any(config.WHISPER_MODEL.replace("large-v3-turbo", "turbo") in p.name or config.WHISPER_MODEL in p.name
                 for p in hf.rglob("models--*")) if hf.exists() else False
    try:
        from pipeline import transcribe
        t = time.time()
        transcribe._model()
        return [_r("ИИ", "Распознавание речи (Whisper)", "ok",
                   f"модель {config.WHISPER_MODEL} загружена за {time.time() - t:.0f} с")]
    except Exception as e:
        return [_r("ИИ", "Распознавание речи (Whisper)", "fail", f"{config.WHISPER_MODEL}: {e}"[:200],
                   "Модель скачивается с huggingface.co при первом запуске — проверь интернет на сервере" +
                   ("" if cached else " (модель ещё не скачана)"))]


def _check_ai():
    out = []
    if config.GEMINI_API_KEY:
        ok_model, err = None, ""
        for m in config.GEMINI_MODELS:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                              json={"contents": [{"parts": [{"text": "Ответь одним словом: ок"}]}]},
                              headers={"x-goog-api-key": config.GEMINI_API_KEY}, timeout=30)
            if r.ok:
                ok_model = m
                break
            err = f"{m}: HTTP {r.status_code} {r.text[:120]}"
            if r.status_code in (400, 401, 403) and "API key" in r.text:
                break
        out.append(_r("ИИ", "Google Gemini (бесплатный ИИ)", "ok" if ok_model else "fail",
                      f"работает модель {ok_model}" if ok_model else err,
                      "Проверь GEMINI_API_KEY (aistudio.google.com) или впиши актуальную модель в GEMINI_MODEL"))
    else:
        out.append(_r("ИИ", "Google Gemini (бесплатный ИИ)", "warn", "ключ не задан",
                      "Получи бесплатный ключ на aistudio.google.com и впиши GEMINI_API_KEY — клипы станут заметно лучше. "
                      "Сейчас работает встроенный алгоритм"))
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            import anthropic
            anthropic.Anthropic().models.retrieve(config.CLAUDE_MODEL)
            out.append(_r("ИИ", "Claude", "ok", config.CLAUDE_MODEL))
        except Exception as e:
            out.append(_r("ИИ", "Claude", "fail", str(e)[:200], "Проверь ANTHROPIC_API_KEY и CLAUDE_MODEL"))
    try:
        from pipeline import builtin_ai
        tr = builtin_ai._gtx("Hello, world", "ru")
        out.append(_r("ИИ", "Бесплатный переводчик", "ok", f"«Hello, world» → «{tr}»"))
    except Exception as e:
        out.append(_r("ИИ", "Бесплатный переводчик", "warn", str(e)[:150],
                      "Нужен для перевода, когда ИИ недоступен. Проверь доступ сервера к translate.googleapis.com"))
    return out


def _check_tts():
    try:
        from pipeline import tts
        f = config.DATA_DIR / "cache" / "diag_tts.mp3"
        f.parent.mkdir(exist_ok=True)
        tts.synth("Проверка озвучки", f, {"provider": "edge", "voice": "ru-RU-DmitryNeural"})
        ok = f.exists() and f.stat().st_size > 1000
        f.unlink(missing_ok=True)
        return [_r("ИИ", "Озвучка (Microsoft Edge)", "ok" if ok else "fail", "голос отвечает" if ok else "пустой ответ")]
    except Exception as e:
        return [_r("ИИ", "Озвучка (Microsoft Edge)", "fail", str(e)[:200],
                   "Проверь доступ сервера к speech.platform.bing.com; обнови edge-tts")]


def _check_payments():
    import billing
    if not billing.enabled():
        return [_r("Оплата", "CryptoCloud", "warn", "не настроен",
                   "Впиши CRYPTOCLOUD_API_KEY и CRYPTOCLOUD_SHOP_ID — без них кнопки оплаты не появятся")]
    try:
        billing._api("/invoice/merchant/info", {"uuids": ["INV-00000000"]})
        res = _r("Оплата", "CryptoCloud", "ok", "ключ принят")
    except Exception as e:
        txt = str(e)
        bad = any(x in txt.lower() for x in ("auth", "token", "401", "403", "forbidden"))
        res = _r("Оплата", "CryptoCloud", "fail" if bad else "ok",
                 txt[:200] if bad else "API отвечает (тестовый счёт ожидаемо не найден)",
                 "Проверь API-ключ и Shop ID в кабинете CryptoCloud" if bad else "")
    hooks = _r("Оплата", "Адреса для CryptoCloud", "ok" if config.PUBLIC_BASE_URL else "warn",
               f"postback: {config.PUBLIC_BASE_URL}/billing/postback · успех: {config.PUBLIC_BASE_URL}/billing/return",
               "Скопируй эти адреса в настройки проекта CryptoCloud")
    return [res, hooks]


def _check_email():
    import emailer
    if not emailer.enabled():
        return [_r("Почта", "SMTP", "warn", "не настроена",
                   "Без почты не работает восстановление пароля и уведомления. Бесплатно: Brevo (smtp-relay.brevo.com)")]
    import smtplib
    import ssl
    try:
        if config.SMTP_PORT == 465:
            s = smtplib.SMTP_SSL(config.SMTP_HOST, 465, timeout=15, context=ssl.create_default_context())
        else:
            s = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
            s.starttls(context=ssl.create_default_context())
        if config.SMTP_USER:
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
        s.quit()
        return [_r("Почта", "SMTP", "ok", f"{config.SMTP_HOST} принимает логин")]
    except Exception as e:
        return [_r("Почта", "SMTP", "fail", str(e)[:200], "Проверь SMTP_HOST/PORT/USER/PASSWORD")]


def _check_socials():
    base = config.PUBLIC_BASE_URL or "https://ДОМЕН"
    rows = []
    for key, name, ok in (("youtube", "YouTube", config.YOUTUBE_CLIENT_ID and config.YOUTUBE_CLIENT_SECRET),
                          ("tiktok", "TikTok", config.TIKTOK_CLIENT_KEY and config.TIKTOK_CLIENT_SECRET),
                          ("instagram", "Instagram", config.INSTAGRAM_APP_ID and config.INSTAGRAM_APP_SECRET)):
        rows.append(_r("Соцсети", name, "ok" if ok else "warn",
                       f"Redirect URI: {base}/auth/{key}/callback" if ok else "ключи приложения не заданы",
                       "" if ok else f"Создай приложение {name} (инструкция в README) и впиши ключи в .env; "
                                     f"Redirect URI: {base}/auth/{key}/callback"))
    if config.TIKTOK_CLIENT_KEY and config.TIKTOK_PRIVACY == "SELF_ONLY":
        rows.append(_r("Соцсети", "TikTok: видимость постов", "warn", "SELF_ONLY — посты приватные",
                       "После прохождения аудита TikTok поставь TIKTOK_PRIVACY=PUBLIC_TO_EVERYONE"))
    return rows


def _check_fonts():
    from pipeline import fonts
    names = fonts.names()
    ok = "Montserrat ExtraBold" in names
    return [_r("Оформление", "Шрифт по умолчанию", "ok" if ok else "warn",
               "Montserrat ExtraBold установлен" if ok else "не установлен",
               "" if ok else "Открой «Шрифты · Медиа · Голоса» и нажми «+ Montserrat ExtraBold»")]


def _check_backup():
    import backup
    items = backup.listing()
    if not items:
        return [_r("Сервер", "Резервные копии", "warn", "копий ещё нет",
                   "Первая копия создаётся через пару минут после запуска; можно сделать вручную в Админке → Копии")]
    age_h = (time.time() - items[0]["time"]) / 3600
    off = "" if config.BACKUP_EMAIL else " · копии только на сервере"
    return [_r("Сервер", "Резервные копии", "ok" if age_h < config.BACKUP_EVERY_HOURS * 2 else "warn",
               f"последняя {age_h:.0f} ч назад, всего {len(items)}{off}",
               "" if config.BACKUP_EMAIL else "Впиши BACKUP_EMAIL, чтобы копии уходили тебе на почту")]


CHECKS = [_check_server, _check_backup, _check_tools, _check_fonts, _check_ai, _check_tts, _check_whisper,
          _check_payments, _check_email, _check_socials]


def _run():
    results = []
    for fn in CHECKS:
        try:
            results += fn()
        except Exception as e:
            results.append(_r("Прочее", fn.__name__, "fail", str(e)[:200]))
        _state["results"] = list(results)
    _state.update(running=False, finished=time.time())


def start():
    with _lock:
        if _state["running"]:
            return
        _state.update(running=True, started=time.time(), results=[])
    threading.Thread(target=_run, daemon=True, name="diagnostics").start()


def state() -> dict:
    return dict(_state)
