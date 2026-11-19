"""Автопилот: следит за каналами, публикует по расписанию, чистит старые исходники."""
import logging
import shutil
import threading
import time

import config
import db
import jobs
import notify
import settings
from pipeline import download

log = logging.getLogger("autopilot")


def _job_active(job_id) -> bool:
    j = db.get_job(job_id) if job_id else None
    return bool(j and j["status"] in ("queued", "running"))


def check_watcher(w: dict):
    """mode=live: стрим начался → нарезка в реальном времени.
    mode=videos: на канале новое видео → нарезка или перевод."""
    now = time.time()
    if w["mode"] == "live":
        if _job_active(w["active_job_id"]):
            db.update_watcher(w["id"], last_check=now, last_status="🔴 идёт запись стрима")
            return
        if download.is_live(w["url"]):
            jid = jobs.submit("clips", w["url"], w["preset_id"], watcher_id=w["id"])
            db.update_watcher(w["id"], last_check=now, active_job_id=jid, last_status=f"🔴 стрим! задача #{jid}")
            notify.send(f"🔴 {w['name']} в эфире — автопилот запустил нарезку (#{jid})")
        else:
            db.update_watcher(w["id"], last_check=now, last_status="⚪ оффлайн")
        return
    vids = download.latest_videos(w["url"], limit=5)
    seen = set(w["seen"] or [])
    first_run = not seen and not w["last_check"]
    new = [v for v in vids if v["id"] not in seen]
    if first_run:
        # при добавлении канала старые видео не трогаем — только новые
        db.update_watcher(w["id"], seen=[v["id"] for v in vids], last_check=now,
                          last_status=f"запомнил {len(vids)} существующих видео, жду новые")
        return
    for v in reversed(new):
        jid = jobs.submit(w["action"], v["url"], w["preset_id"], watcher_id=w["id"])
        notify.send(f"🆕 {w['name']}: «{notify._esc(v['title'])}» → задача #{jid}")
        seen.add(v["id"])
    db.update_watcher(w["id"], seen=list(seen)[-200:], last_check=now,
                      last_status=f"новых: {len(new)}" if new else "новых видео нет")


def _watch_loop():
    while True:
        interval = max(1, int(settings.get("watch_interval_min") or 3)) * 60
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
                notify.send(f"📤 По расписанию → {p['platform']}: {res}")
            except Exception as e:
                att = (p["attempts"] or 0) + 1
                if att >= 3:
                    db.update_post(p["id"], status="failed", result=str(e)[:500], attempts=att)
                    notify.send(f"⚠️ {p['platform']}: не удалось опубликовать клип #{p['clip_id']} — "
                                f"{notify._esc(str(e))[:300]}")
                else:  # повтор через 15 минут
                    db.update_post(p["id"], status="pending", run_at=time.time() + 900,
                                   result=f"повтор: {e}"[:500], attempts=att)
        time.sleep(30)


def _cleanup_loop():
    """Удаляет тяжёлые исходники (скачанные видео, записи стрима, аудио). Клипы остаются."""
    while True:
        days = int(settings.get("keep_sources_days") or 0)
        if days > 0:
            cutoff = time.time() - days * 86400
            for j in db.list_jobs(5000):
                if j["status"] in ("done", "error") and j["updated"] < cutoff:
                    d = config.DATA_DIR / "jobs" / str(j["id"])
                    for pat in ("source.*", "audio.wav", "*/audio.wav", "*_tts", "*/*_tts", "tts"):
                        for f in d.glob(pat):
                            shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)
                    shutil.rmtree(d / "live", ignore_errors=True)
                    if j["source"].startswith("file:"):
                        up = config.DATA_DIR / "uploads"
                        src = __import__("pathlib").Path(j["source"][5:])
                        if up in src.parents:
                            shutil.rmtree(src.parent, ignore_errors=True)
        time.sleep(3600)


def start():
    for fn in (_watch_loop, _publish_loop, _cleanup_loop):
        threading.Thread(target=fn, daemon=True, name=fn.__name__).start()
