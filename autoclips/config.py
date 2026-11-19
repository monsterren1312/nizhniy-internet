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

# --- Нарезка ---
CLIPS_PER_VIDEO = int(os.environ.get("CLIPS_PER_VIDEO", "5"))
CLIP_MIN_SEC = int(os.environ.get("CLIP_MIN_SEC", "15"))
CLIP_MAX_SEC = int(os.environ.get("CLIP_MAX_SEC", "60"))
LIVE_CHUNK_MINUTES = int(os.environ.get("LIVE_CHUNK_MINUTES", "20"))

# --- Озвучка ---
TTS_VOICE = os.environ.get("TTS_VOICE", "ru-RU-DmitryNeural")  # или ru-RU-SvetlanaNeural
ORIGINAL_AUDIO_VOLUME = float(os.environ.get("ORIGINAL_AUDIO_VOLUME", "0.15"))

# --- Шрифт для субтитров/заголовков ---
FONT_NAME = os.environ.get("FONT_NAME", "DejaVu Sans")

# --- Публикация ---
YOUTUBE_CLIENT_ID = os.environ.get("YOUTUBE_CLIENT_ID", "")
YOUTUBE_CLIENT_SECRET = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
YOUTUBE_REFRESH_TOKEN = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")
YOUTUBE_PRIVACY = os.environ.get("YOUTUBE_PRIVACY", "public")  # public / unlisted / private

TIKTOK_ACCESS_TOKEN = os.environ.get("TIKTOK_ACCESS_TOKEN", "")
TIKTOK_PRIVACY = os.environ.get("TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE")  # SELF_ONLY для неаудированных приложений


# Простая защита веб-панели паролем (пусто = без пароля)
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")  # адрес сервиса для OAuth redirect
PANEL_PASSWORD = os.environ.get("PANEL_PASSWORD", "")

# OAuth-приложения для кнопок «Подключить аккаунт» в панели
TIKTOK_CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "")
INSTAGRAM_APP_ID = os.environ.get("INSTAGRAM_APP_ID", "")
INSTAGRAM_APP_SECRET = os.environ.get("INSTAGRAM_APP_SECRET", "")
INSTAGRAM_USER_ID = os.environ.get("INSTAGRAM_USER_ID", "")
INSTAGRAM_ACCESS_TOKEN = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
