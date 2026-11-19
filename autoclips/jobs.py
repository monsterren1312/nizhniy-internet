"""Оркестрация: очередь задач, пайплайны «нарезка» и «перевод», маршрутизация публикаций."""
import datetime as dt
import logging
import queue
import threading
import time
import traceback
from pathlib import Path

import config
import db
import presets
from pipeline import ai, download, media, render, subtitles, transcribe, tts
from publishers import PLATFORMS

log = logging.getLogger("jobs")
_q: "queue.Queue[int]" = queue.Queue()
_stop_flags: dict[int, threading.Event] = {}


def job_dir(job_id: int) -> Path:
    d = config.DATA_DIR / "jobs" / str(job_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


class QuotaError(Exception):
    pass


def load_preset(user_id, pid) -> dict:
    row = db.get_preset(int(pid), user_id) if pid else None
    if not row:
        rows = db.list_presets(user_id)
        row = rows[0] if rows else None
    p = presets.full(row["data"] if row else {})
    p["id"] = row["id"] if row else 0
    return p


def check_quota(user: dict):
    """Проверка лимитов перед запуском задачи."""
    if user["is_admin"]:
        return
    import billing
    lim = billing.limits(user)
    if db.active_jobs(user["id"]) >= lim["jobs"]:
        raise QuotaError(f"На тарифе {lim['plan'].capitalize()} одновременно можно запустить {lim['jobs']} "
                         f"задач(и) — дождись окончания или улучши тариф")
    import auth
    lim = auth.minutes_limit(user)
    if lim is not None and db.minutes_today(user["id"]) >= lim:
        raise QuotaError(f"Дневной лимит {lim} мин видео исчерпан — приходи завтра")


def submit(user_id: int, kind: str, source: str, preset_id=None, overrides: dict | None = None,
           watcher_id=None, extra: dict | None = None) -> int:
    """Снимок шаблона кладётся в задачу — правки шаблона потом не ломают идущие задачи."""
    p = presets.merge(load_preset(user_id, preset_id), overrides or {})
    jid = db.create_job(user_id, kind, source, {"preset": p, **(extra or {})}, watcher_id=watcher_id)
    _q.put(jid)
    return jid


def stop(job_id: int):
    _stop_flags.setdefault(job_id, threading.Event()).set()


def _progress(jid: int, msg: str):
    log.info("[job %s] %s", jid, msg)
    db.update_job(jid, status="running", progress=msg)


def preset_of_clip(clip: dict) -> dict:
    job = db.get_job(clip["job_id"])
    return presets.full((job or {}).get("options", {}).get("preset"))


# ---------------- публикация ----------------

def _caption(clip: dict, preset: dict) -> tuple[str, list[str]]:
    P = preset["publish"]
    desc = clip["description"] + (("\n\n" + P["caption_suffix"]) if P["caption_suffix"] else "")
    tags = list(dict.fromkeys([*clip["hashtags"], *P["extra_hashtags"]]))
    return desc, tags


def publish_now(clip_id: int, platform: str) -> str:
    clip = db.get_clip(clip_id)
    desc, tags = _caption(clip, preset_of_clip(clip))
    uid = db.clip_owner(clip_id)
    res = PLATFORMS[platform].publish(uid, Path(clip["path"]), clip["title"], desc, tags)
    pub = dict(db.get_clip(clip_id)["published"])
    pub[platform] = res
    db.update_clip(clip_id, published=pub, status="published")
    return res


def publish_clip(clip_id: int, platforms: list[str]) -> dict:
    results = {}
    for p in platforms:
        if p not in PLATFORMS:
            continue
        try:
            results[p] = publish_now(clip_id, p)
        except Exception as e:
            log.exception("Публикация %s не удалась", p)
            results[p] = f"ошибка: {e}"
            pub = dict(db.get_clip(clip_id)["published"])
            pub[p] = results[p]
            db.update_clip(clip_id, published=pub)
    return results


def next_slot(uid: int, platform: str, P: dict) -> float:
    """Следующее свободное время публикации: интервал, часы работы, лимит в сутки."""
    t = max(time.time() + 60, db.last_post_time(uid, platform) + P["interval_min"] * 60)
    for _ in range(400):
        d = dt.datetime.fromtimestamp(t)
        h_from, h_to = P["hours_from"], P["hours_to"]
        if not (h_from <= d.hour < h_to):
            day = d if d.hour < h_from else d + dt.timedelta(days=1)
            t = day.replace(hour=h_from, minute=0, second=0, microsecond=0).timestamp()
            continue
        ds = d.replace(hour=0, minute=0, second=0, microsecond=0)
        if P["daily_limit"] and db.posts_on_day(uid, platform, ds.timestamp(),
                                                (ds + dt.timedelta(days=1)).timestamp()) >= P["daily_limit"]:
            t = (ds + dt.timedelta(days=1)).replace(hour=h_from).timestamp()
            continue
        return t
    return t


def schedule_clip(clip_id: int, preset: dict) -> list[float]:
    P = preset["publish"]
    uid = db.clip_owner(clip_id)
    times = []
    for plat in P["platforms"]:
        if plat in PLATFORMS:
            t = next_slot(uid, plat, P)
            db.add_post(clip_id, plat, t)
            times.append(t)
    db.update_clip(clip_id, status="queued")
    return times


def _route(clip_id: int, preset: dict):
    """Что делать с готовым клипом: на проверку, сразу публиковать или в расписание."""
    clip = db.get_clip(clip_id)
    P = preset["publish"]
    good = (clip["score"] or 0) >= preset["clips"]["min_score"] or not clip["score"]
    mode = P["mode"] if P["platforms"] else "review"
    if mode == "instant" and good:
        publish_clip(clip_id, P["platforms"])
    elif mode == "queue" and good:
        schedule_clip(clip_id, preset)
    # иначе клип ждёт проверки на сайте (статус ready)


def _job_preset(job: dict) -> dict:
    import billing
    p = presets.full(job["options"].get("preset"))
    u = db.get_user(job["user_id"]) or {}
    p["voice"]["eleven_key"] = u.get("eleven_key", "")
    if u and billing.limits(u)["watermark"]:
        p["_watermark"] = config.WATERMARK_TEXT or config.SITE_NAME
    return p


def _charge(job: dict, seconds: float, charge: bool = True):
    """Учёт минут. Если видео не влезает в остаток дневного лимита — задача отклоняется."""
    import auth
    u = db.get_user(job["user_id"]) or {"is_admin": 1}
    minutes = round(seconds / 60, 1)
    lim = auth.minutes_limit(u) if u.get("id") else None
    if lim is not None:
        used = db.minutes_today(u["id"])
        if used + minutes > lim:
            raise QuotaError(f"Видео {minutes:.0f} мин не влезает в дневной лимит: осталось {max(0, lim - used):.0f} мин "
                             f"из {lim}")
    if charge:
        cur = (db.get_job(job["id"]) or {}).get("minutes") or 0
        db.update_job(job["id"], minutes=cur + minutes)


def _download(job: dict, work: Path) -> Path:
    """Сначала узнаём длительность (лимит), потом качаем."""
    _progress(job["id"], "Проверяю видео…")
    _charge(job, download.remote_duration(job["source"]), charge=False)
    _progress(job["id"], "Скачиваю видео…")
    return download.download(job["source"], work)


# ---------------- пайплайн 1: нарезка ----------------

def _render_one(video: Path, info: dict, work: Path, name: str, preset: dict, segs: list[dict],
                start: float, dur: float, hook: str, src_lang: str, uid: int) -> Path:
    S, V, T = preset["subs"], preset["voice"], preset["translate"]
    need_tr = (V["enabled"] or S["lang"] == "translate") and src_lang != T["target"] and segs
    vertical = preset["layout"]["mode"] != "original"
    w, h = (1080, 1920) if vertical else (info["width"] // 2 * 2, info["height"] // 2 * 2)
    texts = None
    if need_tr:
        texts = [s.ru for s in ai.translate({"segments": segs}, T["target"]).segments]
    ass = work / f"{name}.ass"
    sub_segs = [{**s, "text": t} for s, t in zip(segs, texts)] if texts else segs
    subtitles.build_ass(ass, sub_segs, dur, preset, hook=hook, w=w, h=h, has_word_timing=not texts)
    dub = None
    if V["enabled"] and texts:
        dub = tts.dub_track(segs, texts, dur, work / f"{name}_tts", V)
    out = work / f"{name}.mp4"
    render.compose(video, out, preset, start, dur, ass, info["has_audio"], dub=dub,
                   src_size=(info["width"], info["height"]), user_id=uid)
    return out


def make_clips(job: dict, video: Path, work: Path, context: str = "", label: str = "") -> int:
    jid = job["id"]
    preset = _job_preset(job)
    C = preset["clips"]
    info = media.probe(video)
    _charge(job, info["duration"])
    _progress(jid, f"{label}Распознаю речь…")
    tr = transcribe.transcribe(media.extract_audio(video, work / "audio.wav"))
    _progress(jid, f"{label}Ищу громкие моменты…")
    loud = media.loudness_peaks(video)
    _progress(jid, f"{label}ИИ выбирает лучшие моменты…")
    hl = ai.find_highlights(tr, info["duration"], loud, C["count"], C["min_sec"], C["max_sec"],
                            context=" ".join(x for x in (C["context"], context) if x))
    for i, hgl in enumerate(hl, 1):
        if _stop_flags.get(jid, threading.Event()).is_set() and not label:
            break
        _progress(jid, f"{label}Рендер клипа {i}/{len(hl)}: {hgl.hook}")
        part = transcribe.slice_transcript(tr, hgl.start, hgl.end)
        name = f"{video.stem}_clip{i:02d}"
        out = _render_one(video, info, work, name, preset, part["segments"], hgl.start, hgl.end - hgl.start,
                          hgl.hook, tr.get("language") or "", job["user_id"])
        thumb = render.thumbnail(out, work / f"{name}.jpg")
        cid = db.add_clip(jid, path=str(out), thumb=str(thumb), title=hgl.title, description=hgl.description,
                          hashtags=hgl.hashtags, hook=hgl.hook, score=hgl.score, start=hgl.start,
                          end_=hgl.end, status="ready")
        _route(cid, preset)
    return len(hl)


def run_clips(job: dict):
    work = job_dir(job["id"])
    src = job["source"]
    if not src.startswith("file:") and download.is_live(src):
        flag = _stop_flags.setdefault(job["id"], threading.Event())
        import billing
        if not billing.limits(db.get_user(job["user_id"]) or {})["live"]:
            raise QuotaError("Запись live-стримов доступна на тарифе Pro — или вставь ссылку на запись стрима (VOD)")
        total = 0
        chunk_min = config.LIVE_CHUNK_MINUTES
        for k, chunk in enumerate(download.record_live_chunks(src, work / "live", chunk_min, flag.is_set)):
            cw = work / f"part{k:04d}"
            cw.mkdir(exist_ok=True)
            try:
                total += make_clips(job, chunk, cw, context="Это фрагмент идущего стрима.",
                                    label=f"[кусок {k + 1}] ")
            except QuotaError:
                raise
            except Exception:
                log.exception("Кусок %s не обработан", k)
            _progress(job["id"], f"Готово клипов: {total}. Записываю дальше…")
        return f"Стрим завершён. Клипов: {total}"
    if src.startswith("file:"):
        video = Path(src[5:])
    else:
        video = _download(job, work)
    n = make_clips(job, video, work)
    return f"Готово: {n} клипов"


# ---------------- пайплайн 2: перевод + озвучка ----------------

def run_translate(job: dict):
    jid = job["id"]
    preset = _job_preset(job)
    # перевод: субтитры на языке перевода; озвучка включена, если не выключена в форме
    preset["subs"]["lang"] = "translate"
    preset["voice"]["enabled"] = job["options"].get("voice", True)
    preset["subs"]["enabled"] = job["options"].get("subs", preset["subs"]["enabled"])
    work = job_dir(jid)
    if job["source"].startswith("file:"):
        video = Path(job["source"][5:])
    else:
        video = _download(job, work)
    info = media.probe(video)
    _charge(job, info["duration"])
    _progress(jid, "Распознаю речь…")
    tr = transcribe.transcribe(media.extract_audio(video, work / "audio.wav"))
    if not tr["segments"]:
        raise RuntimeError("В видео не найдено речи")
    T = preset["translate"]
    _progress(jid, f"Перевожу {len(tr['segments'])} фраз…")
    t = ai.translate(tr, T["target"])
    texts = [s.ru for s in t.segments]
    vertical = preset["layout"]["mode"] != "original"
    w, h = (1080, 1920) if vertical else (info["width"] // 2 * 2, info["height"] // 2 * 2)
    ass = work / "sub.ass"
    segs = [{**s, "text": x} for s, x in zip(tr["segments"], texts)]
    subtitles.build_ass(ass, segs, info["duration"], preset, w=w, h=h, has_word_timing=False)
    dub = None
    if preset["voice"]["enabled"]:
        _progress(jid, "Озвучиваю…")
        dub = tts.dub_track(tr["segments"], texts, info["duration"], work / "tts", preset["voice"])
    _progress(jid, "Свожу видео…")
    out = work / "translated.mp4"
    render.compose(video, out, preset, 0, info["duration"], ass, info["has_audio"], dub=dub,
                   src_size=(info["width"], info["height"]), user_id=job["user_id"])
    (work / "subtitles.srt").write_text(_srt(segs), encoding="utf-8")
    thumb = render.thumbnail(out, work / "translated.jpg", at=min(2.0, info["duration"] / 2))
    cid = db.add_clip(jid, path=str(out), thumb=str(thumb), title=t.title, description=t.description,
                      hashtags=t.hashtags, hook="", score=0, start=0, end_=info["duration"], status="ready")
    _route(cid, preset)
    return "Готово: видео переведено"


def _srt(segs):
    def ts(x):
        h, r = divmod(x, 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    return "\n".join(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n" for i, s in enumerate(segs, 1))


# ---------------- воркеры ----------------

def _worker():
    while True:
        jid = _q.get()
        job = db.get_job(jid)
        if not job or job["status"] == "cancelled":
            continue
        try:
            db.update_job(jid, status="running")
            msg = (run_translate if job["kind"] == "translate" else run_clips)(job)
            db.update_job(jid, status="done", progress=msg)
        except QuotaError as e:
            log.info("Job %s: лимит — %s", jid, e)
            db.update_job(jid, status="error", error=str(e), progress="Лимит")
        except Exception as e:
            log.error("Job %s failed: %s", jid, traceback.format_exc())
            db.update_job(jid, status="error", error=str(e)[:2000], progress="Ошибка")


def start_workers(n: int = 0):
    """n потоков: live-запись не блокирует обработку остальных задач."""
    for j in db.list_jobs(1000):
        if j["status"] in ("queued", "running"):
            db.update_job(j["id"], status="queued", progress="Перезапуск после рестарта")
            _q.put(j["id"])
    for _ in range(n or config.WORKERS):
        threading.Thread(target=_worker, daemon=True).start()
