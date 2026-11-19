"""Автопилот: следит за каналами пользователей, публикует по расписанию, чистит диск."""
import logging
import shutil
import threading
import time
from pathlib import Path

import config
import db
import jobs
from pipeline import download

log = logging.getLogger("autopilot")


def _job_active(job_id) -> bool:
    j = db.get_job(job_id) if job_id else None
    return bool(j and j["status"] in ("queued", "running"))


def _start(w: dict, kind: str, url: str) -> int | None:
    user = db.get_user(w["user_id"])
    if not user or user["blocked"]:
        return None
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        db.update_watcher(w["id"], last_check=time.time(), last_status=f"⏸ {e}")
        return None
    return jobs.submit(w["user_id"], kind, url, w["preset_id"], watcher_id=w["id"])


def check_watcher(w: dict):
    """mode=live: стрим начался → нарезка в реальном времени.
    mode=videos: на канале новое видео → нарезка или перевод."""
    now = time.time()
    if w["mode"] == "live":
        if _job_active(w["active_job_id"]):
            db.update_watcher(w["id"], last_check=now, last_status="🔴 идёт запись стрима")
            return
        if download.is_live(w["url"]):
            jid = _start(w, "clips", w["url"])
            if jid:
                db.update_watcher(w["id"], last_check=now, active_job_id=jid, last_status=f"🔴 стрим! задача #{jid}")
        else:
            db.update_watcher(w["id"], last_check=now, last_status="⚪ оффлайн")
        return
    vids = download.latest_videos(w["url"], limit=5)
    seen = list(w["seen"] or [])
    if not seen and not w["last_check"]:
        # при добавлении канала старые видео не трогаем — только новые
        db.update_watcher(w["id"], seen=[v["id"] for v in vids], last_check=now,
                          last_status=f"запомнил {len(vids)} видео, жду новые")
        return
    new = [v for v in vids if v["id"] not in seen]
    started = 0
    for v in reversed(new):
        if not _start(w, w["action"], v["url"]):
            break
        seen.append(v["id"])
        started += 1
    if started < len(new):  # упёрлись в лимит — статус уже выставил _start, остальные возьмём позже
        db.update_watcher(w["id"], seen=seen[-200:], last_check=now)
    else:
        db.update_watcher(w["id"], seen=seen[-200:], last_check=now,
                          last_status=f"новых: {started}" if new else "новых видео нет")


def _watch_loop():
    while True:
        interval = max(1, config.WATCH_INTERVAL_MIN) * 60
        for w in db.list_watchers():
            if not w["enabled"] or time.time() - (w["last_check"] or 0) < interval:
                continue
            try:
                check_watcher(w)
            except Exception as e:
                log.warning("Watcher %s: %s", w["id"], e)
                db.update_watcher(w["id"], last_check=time.time(), last_status=f"ошибка: {e}"[:300])
        time.sleep(20)


def _publish_loop():
    while True:
        for p in db.due_posts():
            db.update_post(p["id"], status="running")
            try:
                res = jobs.publish_now(p["clip_id"], p["platform"])
                db.update_post(p["id"], status="done", result=res)
            except Exception as e:
                att = (p["attempts"] or 0) + 1
                if att >= 3:
                    db.update_post(p["id"], status="failed", result=str(e)[:500], attempts=att)
                else:  # повтор через 15 минут
                    db.update_post(p["id"], status="pending", run_at=time.time() + 900,
                                   result=f"повтор: {e}"[:500], attempts=att)
        time.sleep(30)


def _rm(p: Path):
    shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)


def cleanup():
    """Удаляет тяжёлые исходники через KEEP_SOURCES_DAYS и готовые клипы через KEEP_CLIPS_DAYS."""
    if config.KEEP_SOURCES_DAYS > 0:
        cutoff = time.time() - config.KEEP_SOURCES_DAYS * 86400
        for j in db.list_jobs(None, 100000):
            if j["status"] in ("done", "error", "cancelled") and j["updated"] < cutoff:
                d = config.DATA_DIR / "jobs" / str(j["id"])
                for pat in ("source.*", "audio.wav", "*/audio.wav", "*_tts", "*/*_tts", "tts", "live"):
                    for f in d.glob(pat):
                        _rm(f)
                if j["source"].startswith("file:"):
                    src = Path(j["source"][5:])
                    if (config.DATA_DIR / "uploads") in src.parents:
                        _rm(src.parent)
    if config.KEEP_CLIPS_DAYS > 0:
        for c in db.old_clips(time.time() - config.KEEP_CLIPS_DAYS * 86400):
            for f in (c["path"], c["thumb"]):
                if f:
                    Path(f).unlink(missing_ok=True)
            db.update_clip(c["id"], path="", status="expired")


def _cleanup_loop():
    while True:
        try:
            cleanup()
        except Exception:
            log.exception("cleanup")
        time.sleep(3600)


def start():
    for fn in (_watch_loop, _publish_loop, _cleanup_loop):
        threading.Thread(target=fn, daemon=True, name=fn.__name__).start()
