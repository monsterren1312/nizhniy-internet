"""Скачивание видео: Twitch VOD/клипы/live, YouTube и всё, что умеет yt-dlp."""
import logging
import subprocess
import time
from pathlib import Path

import yt_dlp

log = logging.getLogger(__name__)


def download(url: str, out_dir: Path, max_height: int = 1080) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    opts = {
        "outtmpl": str(out_dir / "source.%(ext)s"),
        "format": f"bv*[height<={max_height}]+ba/b[height<={max_height}]/b",
        "merge_output_format": "mp4",
        "quiet": True,
        "noprogress": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
    if not path.exists():
        cands = sorted(out_dir.glob("source.*"))
        if not cands:
            raise RuntimeError("yt-dlp не скачал файл")
        path = cands[0]
    log.info("Скачано: %s (%s)", path, info.get("title"))
    return path


def video_title(url: str) -> str:
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as ydl:
            return ydl.extract_info(url, download=False).get("title") or ""
    except Exception:
        return ""


def is_live(url: str) -> bool:
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True}) as ydl:
            return bool(ydl.extract_info(url, download=False).get("is_live"))
    except Exception:
        return False


def stream_url(url: str) -> str:
    """Прямой HLS-адрес live-трансляции."""
    with yt_dlp.YoutubeDL({"quiet": True, "format": "best[height<=1080]/best"}) as ydl:
        return ydl.extract_info(url, download=False)["url"]


def record_live_chunks(url: str, out_dir: Path, chunk_minutes: int, should_stop):
    """Пишет идущий стрим кусками по N минут. Генератор: отдаёт путь каждого готового куска."""
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = 0
    while not should_stop():
        if not is_live(url):
            log.info("Стрим оффлайн, жду 60с…")
            for _ in range(60):
                if should_stop():
                    return
                time.sleep(1)
            continue
        part = out_dir / f"live_{idx:04d}.mp4"
        try:
            hls = stream_url(url)
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", hls, "-t", str(chunk_minutes * 60),
                 "-c", "copy", "-bsf:a", "aac_adtstoasc", str(part)],
                check=True,
            )
        except Exception as e:
            log.warning("Ошибка записи стрима: %s", e)
            time.sleep(10)
            continue
        if part.exists() and part.stat().st_size > 1_000_000:
            yield part
            idx += 1
