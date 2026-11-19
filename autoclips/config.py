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
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "small")      # tiny/base/small/medium/large-v3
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

# --- Лимиты для пользователей (админов не касаются) ---
FREE_MINUTES_PER_DAY = int(os.environ.get("FREE_MINUTES_PER_DAY", "60"))   # минут исходного видео в сутки
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "2048"))
MAX_ACTIVE_JOBS = int(os.environ.get("MAX_ACTIVE_JOBS", "2"))              # задач в очереди/работе на человека
MAX_WATCHERS = int(os.environ.get("MAX_WATCHERS", "3"))
MAX_MEDIA_MB = int(os.environ.get("MAX_MEDIA_MB", "200"))                  # баннеры и музыка на человека
LIVE_ALLOWED = os.environ.get("LIVE_ALLOWED", "1") == "1"                  # разрешить запись live-стримов

# --- Сервер ---
WORKERS = int(os.environ.get("WORKERS", "3"))                 # одновременных задач на сервере
WATCH_INTERVAL_MIN = int(os.environ.get("WATCH_INTERVAL_MIN", "3"))
KEEP_SOURCES_DAYS = int(os.environ.get("KEEP_SOURCES_DAYS", "2"))
KEEP_CLIPS_DAYS = int(os.environ.get("KEEP_CLIPS_DAYS", "30"))  # готовые клипы удаляются через N дней (0 = никогда)
