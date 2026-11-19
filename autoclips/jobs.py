"""Оркестрация: очередь задач и два пайплайна — «нарезка» и «перевод с озвучкой»."""
import logging
import queue
import threading
import traceback
from pathlib import Path

import config
import db
from pipeline import ai, download, media, render, subtitles, transcribe, tts
from publishers import PLATFORMS

log = logging.getLogger("jobs")
_q: "queue.Queue[int]" = queue.Queue()
_stop_flags: dict[int, threading.Event] = {}


def job_dir(job_id: int) -> Path:
    d = config.DATA_DIR / "jobs" / str(job_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def submit(kind: str, source: str, options: dict) -> int:
    jid = db.create_job(kind, source, options)
    _q.put(jid)
    return jid


def stop(job_id: int):
    if job_id in _stop_flags:
        _stop_flags[job_id].set()


def _progress(jid: int, msg: str):
    log.info("[job %s] %s", jid, msg)
    db.update_job(jid, status="running", progress=msg)


def _source_file(job: dict, work: Path) -> Path:
    src = job["source"]
    if src.startswith("file:"):
        return Path(src[5:])
    _progress(job["id"], "Скачиваю видео…")
    return download.download(src, work)


# ---------------- публикация ----------------

def publish_clip(clip_id: int, platforms: list[str]) -> dict:
    clip = db.get_clip(clip_id)
    results = dict(clip["published"])
    for p in platforms:
        if p not in PLATFORMS:
            continue
        try:
            results[p] = PLATFORMS[p].publish(Path(clip["path"]), clip["title"], clip["description"],
                                              clip["hashtags"])
        except Exception as e:
            log.exception("Публикация %s не удалась", p)
            results[p] = f"ошибка: {e}"
        db.update_clip(clip_id, published=results)
    return results


def _maybe_autopublish(job: dict, clip_id: int):
    plats = job["options"].get("autopublish") or []
    if plats:
        publish_clip(clip_id, plats)


# ---------------- пайплайн 1: нарезка ----------------

def make_clips(job: dict, video: Path, work: Path, context: str = "", offset_label: str = ""):
    jid, opt = job["id"], job["options"]
    info = media.probe(video)
    _progress(jid, f"{offset_label}Распознаю речь…")
    audio = media.extract_audio(video, work / "audio.wav")
    tr = transcribe.transcribe(audio, language=opt.get("language") or None)
    _progress(jid, f"{offset_label}Ищу громкие моменты…")
    loud = media.loudness_peaks(video)
    _progress(jid, f"{offset_label}ИИ выбирает лучшие моменты…")
    hl = ai.find_highlights(tr, info["duration"], loud, int(opt.get("count", config.CLIPS_PER_VIDEO)),
                            int(opt.get("min_sec", config.CLIP_MIN_SEC)),
                            int(opt.get("max_sec", config.CLIP_MAX_SEC)), context=context)
    translate_subs = opt.get("subs_lang") == "ru" and tr.get("language") != "ru"
    for i, h in enumerate(hl, 1):
        _progress(jid, f"{offset_label}Рендер клипа {i}/{len(hl)}: {h.hook}")
        part = transcribe.slice_transcript(tr, h.start, h.end)
        name = f"{video.stem}_clip{i:02d}"
        ass = work / f"{name}.ass"
        dur = h.end - h.start
        out = work / f"{name}.mp4"
        if opt.get("voiceover") and tr.get("language") != "ru" and part["segments"]:
            t = ai.translate(part)
            ru = [s.ru for s in t.segments]
            subtitles.build_ass(ass, [{**s, "text": r} for s, r in zip(part["segments"], ru)],
                                dur, hook=h.hook, phrase_mode=True)
            dub = tts.dub_track(part["segments"], ru, dur, work / f"{name}_tts")
            render.dubbed_video(video, dub, out, ass, config.ORIGINAL_AUDIO_VOLUME, vertical=True,
                                has_audio=info["has_audio"], start=h.start, dur=dur)
        elif translate_subs and part["segments"]:
            t = ai.translate(part)
            subtitles.build_ass(ass, [{**s, "text": x.ru} for s, x in zip(part["segments"], t.segments)],
                                dur, hook=h.hook, phrase_mode=True)
            render.vertical_clip(video, out, h.start, h.end, ass, opt.get("layout", "blur"), info["has_audio"])
        else:
            subtitles.build_ass(ass, part["segments"], dur, hook=h.hook)
            render.vertical_clip(video, out, h.start, h.end, ass if opt.get("subs", True) else None,
                                 opt.get("layout", "blur"), info["has_audio"])
        thumb = render.thumbnail(out, work / f"{name}.jpg")
        cid = db.add_clip(jid, path=str(out), thumb=str(thumb), title=h.title, description=h.description,
                          hashtags=h.hashtags, hook=h.hook, score=h.score, start=h.start, end_=h.end)
        _maybe_autopublish(job, cid)
    return len(hl)


def run_clips(job: dict):
    work = job_dir(job["id"])
    src = job["source"]
    if not src.startswith("file:") and download.is_live(src):
        # Идёт live-трансляция: пишем кусками и режем каждый кусок
        flag = _stop_flags.setdefault(job["id"], threading.Event())
        total = 0
        for k, chunk in enumerate(download.record_live_chunks(
                src, work / "live", int(job["options"].get("chunk_minutes", config.LIVE_CHUNK_MINUTES)),
                flag.is_set)):
            cw = work / f"part{k:04d}"
            cw.mkdir(exist_ok=True)
            total += make_clips(job, chunk, cw, context="Это фрагмент идущего стрима.",
                                offset_label=f"[кусок {k + 1}] ")
            _progress(job["id"], f"Готово клипов: {total}. Записываю следующий кусок стрима…")
        return f"Стрим завершён/остановлен. Клипов: {total}"
    video = _source_file(job, work)
    n = make_clips(job, video, work, context=job["options"].get("context", ""))
    return f"Готово: {n} клипов"


# ---------------- пайплайн 2: перевод + озвучка ----------------

def run_translate(job: dict):
    jid, opt = job["id"], job["options"]
    work = job_dir(jid)
    video = _source_file(job, work)
    info = media.probe(video)
    _progress(jid, "Распознаю английскую речь…")
    audio = media.extract_audio(video, work / "audio.wav")
    tr = transcribe.transcribe(audio, language="en")
    if not tr["segments"]:
        raise RuntimeError("В видео не найдено речи")
    _progress(jid, f"Перевожу {len(tr['segments'])} фраз…")
    t = ai.translate(tr)
    ru = [s.ru for s in t.segments]
    vertical = opt.get("format", "vertical") == "vertical"
    w, h = (1080, 1920) if vertical else (info["width"], info["height"])
    ass = work / "ru.ass"
    ru_segs = [{**s, "text": r} for s, r in zip(tr["segments"], ru)]
    if opt.get("subs", True):
        subtitles.build_ass(ass, ru_segs, info["duration"], w=w, h=h, phrase_mode=True)
    out = work / "translated.mp4"
    if opt.get("voiceover", True):
        _progress(jid, "Озвучиваю по-русски…")
        dub = tts.dub_track(tr["segments"], ru, info["duration"], work / "tts")
        _progress(jid, "Свожу видео…")
        render.dubbed_video(video, dub, out, ass if opt.get("subs", True) else None,
                            config.ORIGINAL_AUDIO_VOLUME, vertical, info["has_audio"])
    else:
        _progress(jid, "Вшиваю субтитры…")
        if vertical:
            render.vertical_clip(video, out, 0, info["duration"], ass, "blur", info["has_audio"])
        else:
            media.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", render._ass_filter(ass),
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "copy", out])
    # заодно сохраняем .srt
    (work / "ru.srt").write_text(_srt(ru_segs), encoding="utf-8")
    thumb = render.thumbnail(out, work / "translated.jpg", at=min(2.0, info["duration"] / 2))
    cid = db.add_clip(jid, path=str(out), thumb=str(thumb), title=t.title, description=t.description,
                      hashtags=t.hashtags, hook="", score=0, start=0, end_=info["duration"])
    _maybe_autopublish(job, cid)
    return "Готово: видео переведено"


def _srt(segs):
    def ts(x):
        h, r = divmod(x, 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    return "\n".join(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n" for i, s in enumerate(segs, 1))


# ---------------- воркер ----------------

def _worker():
    while True:
        jid = _q.get()
        job = db.get_job(jid)
        try:
            db.update_job(jid, status="running")
            msg = (run_translate if job["kind"] == "translate" else run_clips)(job)
            db.update_job(jid, status="done", progress=msg)
        except Exception as e:
            log.error("Job %s failed: %s", jid, traceback.format_exc())
            db.update_job(jid, status="error", error=str(e)[:2000], progress="Ошибка")


def start_workers(n: int = 1):
    db.init()
    # задачи, прерванные перезапуском, — снова в очередь
    for j in db.list_jobs(1000):
        if j["status"] in ("queued", "running"):
            _q.put(j["id"])
    for _ in range(n):
        threading.Thread(target=_worker, daemon=True).start()
