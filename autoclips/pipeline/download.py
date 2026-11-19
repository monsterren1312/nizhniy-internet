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


def remote_duration(url: str) -> float:
    """Длительность видео по ссылке без скачивания (0 — неизвестно)."""
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True}) as ydl:
            return float(ydl.extract_info(url, download=False).get("duration") or 0)
    except Exception:
        return 0.0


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


def record_live_chunks(url: str, out_dir: Path, chunk_minutes: int, should_stop, offline_grace_min: int = 10):
    """Пишет идущий стрим кусками по N минут. Генератор: отдаёт путь каждого готового куска.
    Завершается, когда стрим оффлайн дольше offline_grace_min минут (или по кнопке «Стоп»)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = len(list(out_dir.glob("live_*.mp4")))
    offline_since = None
    while not should_stop():
        if not is_live(url):
            offline_since = offline_since or time.time()
            if time.time() - offline_since > offline_grace_min * 60:
                log.info("Стрим закончился")
                return
            for _ in range(60):
                if should_stop():
                    return
                time.sleep(1)
            continue
        offline_since = None
        part = out_dir / f"live_{idx:04d}.mp4"
        try:
            hls = stream_url(url)
            proc = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-i", hls, "-t", str(chunk_minutes * 60),
                 "-c", "copy", "-bsf:a", "aac_adtstoasc", str(part)], stdin=subprocess.PIPE)
            while proc.poll() is None:
                if should_stop():
                    proc.communicate(b"q", timeout=30)  # корректно закрыть файл
                    break
                time.sleep(2)
        except Exception as e:
            log.warning("Ошибка записи стрима: %s", e)
            time.sleep(10)
            continue
        if part.exists() and part.stat().st_size > 1_000_000:
            yield part
            idx += 1


def latest_videos(url: str, limit: int = 5) -> list[dict]:
    """Последние видео канала/плейлиста (YouTube /videos, Twitch /videos и т.п.)."""
    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "playlistend": limit,
                           "skip_download": True}) as ydl:
        info = ydl.extract_info(url, download=False)
    out = []
    for e in (info.get("entries") or [])[:limit]:
        if not e:
            continue
        link = e.get("url") or e.get("webpage_url") or ""
        if link and not link.startswith("http"):
            link = f"https://www.youtube.com/watch?v={e.get('id')}"
        out.append({"id": e.get("id") or link, "url": link, "title": e.get("title") or ""})
    return out
