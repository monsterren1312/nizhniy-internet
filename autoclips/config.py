"""Настройки сервиса. Всё берётся из переменных окружения (или файла .env)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv():
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

DATA_DIR = Path(os.environ.get("AUTOCLIPS_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jobs.sqlite3"


# --- ИИ ---
# auto: Gemini (бесплатный ключ) → Claude (если задан ключ) → встроенный алгоритм (всегда бесплатно)
AI_PROVIDER = os.environ.get("AI_PROVIDER", "auto")          # auto | gemini | claude | builtin
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELS = [m.strip() for m in os.environ.get("GEMINI_MODEL", "gemini-flash-latest,gemini-2.5-flash,gemini-2.5-flash-lite").split(",") if m.strip()]
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
# large-v3-turbo — почти как large-v3 по точности, но в ~6 раз быстрее. На слабом CPU можно поставить small.
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "large-v3-turbo")  # tiny/base/small/medium/large-v3/large-v3-turbo
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "auto")      # cpu / cuda / auto

# Длина куска при записи live-стрима, мин
LIVE_CHUNK_MINUTES = int(os.environ.get("LIVE_CHUNK_MINUTES", "20"))



# --- Публикация ---
YOUTUBE_CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID", "")
YOUTUBE_CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
YOUTUBE_PRIVACY = os.environ.get("YOUTUBE_PRIVACY", "public")  # public / unlisted / private

TIKTOK_PRIVACY = os.environ.get("TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE")  # SELF_ONLY для неаудированных приложений



# OAuth-приложения для кнопок «Подключить аккаунт» в панели
TIKTOK_CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "")
INSTAGRAM_APP_ID = os.environ.get("INSTAGRAM_APP_ID", "")
INSTAGRAM_APP_SECRET = os.environ.get("INSTAGRAM_APP_SECRET", "")

# --- Сайт ---
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")  # https://твой-домен (для OAuth и cookies)
SECRET_KEY = os.environ.get("SECRET_KEY", "")                      # длинная случайная строка
SITE_NAME = os.environ.get("SITE_NAME", "AutoClips")
ALLOW_SIGNUP = os.environ.get("ALLOW_SIGNUP", "1") == "1"          # 0 = регистрация закрыта
ADMIN_EMAILS = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}

# --- Тарифы ---
# Free — бесплатно навсегда (с водяным знаком). Pro и Business — платные подписки.
PRICE_CURRENCY = os.environ.get("PRICE_CURRENCY", "USD")       # валюта счёта в CryptoCloud (USD, RUB, EUR…)
PLANS = {
    "free": {"name": "Free", "price": 0,
             "minutes": int(os.environ.get("FREE_MINUTES_PER_DAY", "20")), "jobs": 1, "watchers": 1,
             "live": False, "watermark": True, "media_mb": 50, "soon": False},
    "basic": {"name": "Basic", "price": float(os.environ.get("BASIC_PRICE", "5")),
              "minutes": int(os.environ.get("BASIC_MINUTES_PER_DAY", "120")), "jobs": 2, "watchers": 2,
              "live": False, "watermark": False, "media_mb": 200, "soon": False},
    "pro": {"name": "Pro", "price": float(os.environ.get("PRO_PRICE", "12")),
            "minutes": int(os.environ.get("PRO_MINUTES_PER_DAY", "400")), "jobs": 3, "watchers": 5,
            "live": True, "watermark": False, "media_mb": 500, "soon": False},
    "max": {"name": "Max", "price": float(os.environ.get("MAX_PRICE", "60")),
            "minutes": int(os.environ.get("MAX_MINUTES_PER_DAY", "2000")), "jobs": 6, "watchers": 20,
            "live": True, "watermark": False, "media_mb": 2000,
            "soon": os.environ.get("MAX_AVAILABLE", "0") != "1"},   # «в разработке» — купить нельзя
}
PERIODS = {1: 0, 3: 10, 12: 25}          # месяцев: скидка %
WATERMARK_TEXT = os.environ.get("WATERMARK_TEXT", "")  # пусто = название сайта
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "2048"))
FREE_MINUTES_PER_DAY = PLANS["free"]["minutes"]

# --- Оплата: CryptoCloud (cryptocloud.plus → Проекты → API) ---
CRYPTOCLOUD_API_KEY = os.environ.get("CRYPTOCLOUD_API_KEY", "")
CRYPTOCLOUD_SHOP_ID = os.environ.get("CRYPTOCLOUD_SHOP_ID", "")
CRYPTOCLOUD_API = os.environ.get("CRYPTOCLOUD_API", "https://api.cryptocloud.plus/v2")

# --- Сервер ---
WORKERS = int(os.environ.get("WORKERS", "3"))                 # одновременных задач на сервере
WATCH_INTERVAL_MIN = int(os.environ.get("WATCH_INTERVAL_MIN", "3"))
KEEP_SOURCES_DAYS = int(os.environ.get("KEEP_SOURCES_DAYS", "2"))
KEEP_CLIPS_DAYS = int(os.environ.get("KEEP_CLIPS_DAYS", "30"))  # готовые клипы удаляются через N дней (0 = никогда)

# --- Почта (восстановление пароля, уведомления). Бесплатно: Brevo (300 писем/день) или Resend ---
SMTP_HOST = os.environ.get("SMTP_HOST", "")          # smtp-relay.brevo.com / smtp.resend.com
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", "")          # AutoClips <noreply@твой-домен>

# --- Рост ---
TRIAL_DAYS = int(os.environ.get("TRIAL_DAYS", "3"))               # пробный Pro новым пользователям
REF_FRIEND_DAYS = int(os.environ.get("REF_FRIEND_DAYS", "7"))     # Pro другу по реф-ссылке (вместо пробных 3)
REF_INVITER_DAYS = int(os.environ.get("REF_INVITER_DAYS", "7"))   # бонус пригласившему
REF_MAX_REWARDS = int(os.environ.get("REF_MAX_REWARDS", "20"))    # максимум наград одному человеку
STATS_REFRESH_HOURS = int(os.environ.get("STATS_REFRESH_HOURS", "6"))

# --- Резервные копии ---
BACKUP_EVERY_HOURS = int(os.environ.get("BACKUP_EVERY_HOURS", "24"))
BACKUP_KEEP = int(os.environ.get("BACKUP_KEEP", "14"))
BACKUP_EMAIL = os.environ.get("BACKUP_EMAIL", "")      # куда слать копию письмом (нужен SMTP)
