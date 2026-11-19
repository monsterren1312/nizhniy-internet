"""Настройки, редактируемые из панели (data/settings.json). Переменные окружения — значения по умолчанию."""
import json
import os
import threading

import config

_PATH = config.DATA_DIR / "settings.json"
_lock = threading.Lock()

# ключ -> (переменная окружения, значение по умолчанию, подпись)
FIELDS = {
    "telegram_bot_token": ("TELEGRAM_BOT_TOKEN", "", "Telegram: токен бота (@BotFather)"),
    "telegram_chat_id": ("TELEGRAM_CHAT_ID", "", "Telegram: ваш chat id (бот пришлёт его на /start)"),
    "elevenlabs_api_key": ("ELEVENLABS_API_KEY", "", "ElevenLabs API key (для премиум-голосов и клона голоса)"),
    "default_preset_id": ("DEFAULT_PRESET_ID", "1", "Шаблон по умолчанию (для Telegram-бота)"),
    "watch_interval_min": ("WATCH_INTERVAL_MIN", "3", "Как часто проверять каналы автопилота, мин"),
    "keep_sources_days": ("KEEP_SOURCES_DAYS", "3", "Удалять исходники (не клипы) старше N дней, 0 = никогда"),
}


def _load() -> dict:
    if _PATH.exists():
        return json.loads(_PATH.read_text(encoding="utf-8"))
    return {}


def get(key: str) -> str:
    env, default, _ = FIELDS[key]
    v = _load().get(key)
    return v if v not in (None, "") else os.environ.get(env, default)


def all_() -> dict:
    return {k: get(k) for k in FIELDS}


def save(values: dict):
    with _lock:
        data = _load()
        for k, v in values.items():
            if k in FIELDS:
                data[k] = str(v).strip()
        _PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
