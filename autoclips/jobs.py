"""Оркестрация: очередь задач (с приоритетом по тарифу), пайплайны «нарезка», «перевод» и «перерендер»,
прогресс в % с оценкой времени, маршрутизация публикаций."""
import datetime as dt
import itertools
import json
import logging
import queue
import threading
import time
import traceback
from pathlib import Path

import config
import db
import presets
from pipeline import ai, download, effects, media, reframe, render, subtitles, transcribe, tts
from publishers import PLATFORMS

log = logging.getLogger("jobs")
_q: "queue.PriorityQueue[tuple[int, int, int]]" = queue.PriorityQueue()
_seq = itertools.count()
_stop_flags: dict[int, threading.Event] = {}
PRIORITY = {"admin": 0, "max": 1, "pro": 2, "basic": 3, "free": 5}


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
    if lim["minutes"] is not None and db.minutes_today(user["id"]) >= lim["minutes"]:
        raise QuotaError(f"Дневной лимит {lim['minutes']} мин видео исчерпан — приходи завтра или улучши тариф")


def enqueue(jid: int):
    """Платные тарифы обрабатываются раньше бесплатных."""
    import billing
    job = db.get_job(jid)
    u = db.get_user(job["user_id"]) if job else None
    prio = PRIORITY.get(billing.limits(u)["plan"] if u else "free", 5)
    _q.put((prio, next(_seq), jid))


def queue_position(jid: int) -> int:
    with _q.mutex:
        items = sorted(_q.queue)
    for i, (_, _, j) in enumerate(items, 1):
        if j == jid:
            return i
    return 0


def submit(user_id: int, kind: str, source: str, preset_id=None, overrides: dict | None = None,
           watcher_id=None, extra: dict | None = None) -> int:
    """Снимок шаблона кладётся в задачу — правки шаблона потом не ломают идущие задачи."""
    p = presets.merge(load_preset(user_id, preset_id), overrides or {})
    jid = db.create_job(user_id, kind, source, {"preset": p, **(extra or {})}, watcher_id=watcher_id)
    enqueue(jid)
    return jid


def stop(job_id: int):
    _stop_flags.setdefault(job_id, threading.Event()).set()


class Progress:
    """Прогресс 0–100% с оценкой оставшегося времени."""

    def __init__(self, jid: int, label: str = ""):
        self.jid, self.label, self.t0 = jid, label, time.time()
        self._last = 0.0

    def __call__(self, pct: float, msg: str | None = None, force: bool = False):
        pct = max(0.0, min(100.0, pct))
        if not force and msg is None and time.time() - self._last < 3:
            return
        self._last = time.time()
        el = time.time() - self.t0
        eta = el * (100 - pct) / pct if pct >= 3 and el > 10 else 0
        kw = {"status": "running", "pct": round(pct, 1), "eta": round(eta)}
        if msg is not None:
            kw["progress"] = self.label + msg
            log.info("[job %s] %s (%.0f%%)", self.jid, msg, pct)
        db.update_job(self.jid, **kw)

    def span(self, a: float, b: float, msg: str | None = None):
        """Колбэк для подзадачи: доля 0..1 → проценты a..b."""
        return lambda frac: self(a + (b - a) * frac, msg)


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
    c = db.get_clip(clip_id)
    pub = dict(c["published"])
    pub[platform] = res
    ids = dict(c.get("post_ids") or {})
    pid = PLATFORMS[platform].post_id(res) if hasattr(PLATFORMS[platform], "post_id") else None
    if pid:
        ids[platform] = pid
    db.update_clip(clip_id, published=pub, post_ids=ids, status="published")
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


def _download(job: dict, work: Path, prog: Progress) -> Path:
    """Сначала узнаём длительность (лимит), потом качаем."""
    prog(1, "Проверяю видео…")
    _charge(job, download.remote_duration(job["source"]), charge=False)
    prog(2, "Скачиваю видео…")
    return download.download(job["source"], work)


# ---------------- сборка одного клипа (используется и редактором) ----------------

def clip_segments(tr: dict, start: float, end: float, texts: dict | None = None,
                  overrides: dict | None = None) -> tuple[list[dict], bool]:
    """Фразы клипа (таймкоды от начала клипа). texts/overrides: {абсолютный индекс фразы: текст}.
    Возвращает (фразы, есть ли пословные таймкоды)."""
    texts, overrides = texts or {}, overrides or {}
    out, word_timing = [], not texts
    for idx, s in enumerate(tr["segments"]):
        if s["end"] <= start or s["start"] >= end:
            continue
        key = str(idx)
        text = overrides.get(key, texts.get(key, s["text"]))
        words = [{"start": max(0.0, w["start"] - start), "end": min(end, w["end"]) - start, "word": w["word"]}
                 for w in s.get("words", []) if start <= w["start"] < end]
        if key in overrides and text != s["text"]:
            # текст исправлен вручную — раскладываем новые слова равномерно по времени фразы
            ws = text.split()
            a, b = max(0.0, s["start"] - start), min(end, s["end"]) - start
            step = (b - a) / max(1, len(ws))
            words = [{"start": a + i * step, "end": a + (i + 1) * step, "word": w} for i, w in enumerate(ws)]
        out.append({"idx": idx, "start": max(0.0, s["start"] - start), "end": min(end, s["end"]) - start,
                    "text": text, "words": words})
    return out, word_timing


def render_clip(video: Path, info: dict, work: Path, name: str, preset: dict, tr: dict, start: float,
                end: float, hook: str, uid: int, texts: dict | None = None, overrides: dict | None = None,
                need_translate: bool = False, allow_cuts: bool = True) -> tuple[Path, Path, dict]:
    """Рендерит клип. Возвращает (видео, обложка, тексты перевода {idx: текст})."""
    dur = end - start
    S, V, T = preset["subs"], preset["voice"], preset["translate"]
    E = preset.get("effects") or {}
    texts = dict(texts or {})
    if need_translate and not texts:
        raw, _ = clip_segments(tr, start, end)
        if raw:
            res = ai.translate({"segments": raw}, T["target"]).segments
            texts = {str(s["idx"]): r.ru for s, r in zip(raw, res)}
    segs, word_timing = clip_segments(tr, start, end, texts, overrides)

    # 1. вырезаем паузы и «эээ» (не для озвучки: голос привязан к исходному таймингу)
    src, s0, d0 = video, start, dur
    if allow_cuts and E.get("cut_pauses") and not (V["enabled"] and texts):
        raw, _ = clip_segments(tr, start, end)
        keep = effects.plan_cuts(raw, dur, float(E.get("min_pause", 0.6)), bool(E.get("fillers", True)))
        if keep:
            src = effects.cut_video(video, start, dur, keep, work / f"{name}_cut.mp4", info["has_audio"])
            s0, d0 = 0.0, sum(b - a for a, b in keep)
            segs = effects.remap_segments(segs, keep, drop_fillers=bool(E.get("fillers", True)) and word_timing)
            log.info("Паузы: %.1f → %.1f с", dur, d0)

    vertical = preset["layout"]["mode"] != "original"
    w, h = (1080, 1920) if vertical else (info["width"] // 2 * 2, info["height"] // 2 * 2)
    ass = work / f"{name}.ass"
    subtitles.build_ass(ass, segs, d0, preset, hook=hook, w=w, h=h, has_word_timing=word_timing)
    # 2. цветные эмодзи (из заголовка и по ключевым словам фраз)
    overlays = effects.emoji_overlays(segs, hook, preset, w, h, d0, auto=bool(E.get("emoji", True)))
    dub = None
    if V["enabled"] and texts:
        dub = tts.dub_track(segs, [s["text"] for s in segs], d0, work / f"{name}_tts", V)
    track = None
    if preset["layout"]["mode"] == "crop" and preset["layout"].get("track"):
        track = reframe.track(src, s0, d0, info["width"], info["height"])
    # 5. наезд камеры на эмоциях
    zoom = None
    if E.get("punch_zoom") and d0 < 300:
        zoom = effects.emphasis_moments(segs, media.loudness_window(src, s0, d0), d0)
    out = work / f"{name}.mp4"
    render.compose(src, out, preset, s0, d0, ass, info["has_audio"], dub=dub,
                   src_size=(info["width"], info["height"]), user_id=uid, track=track,
                   zoom=zoom, zoom_strength=float(E.get("zoom_strength", 12)) / 100, overlays=overlays)
    if src != video:
        Path(src).unlink(missing_ok=True)
    t_cover = min(dur / 3, 4)
    cx = min(track, key=lambda p: abs(p[0] - t_cover))[1] if track else None
    cover = render.cover(video, work / f"{name}_cover.jpg", preset, start + t_cover, hook,
                         (info["width"], info["height"]), uid, cx)
    return out, cover, texts


# ---------------- пайплайн 1: нарезка ----------------

def make_clips(job: dict, video: Path, work: Path, prog: Progress, context: str = "", base: float = 5) -> int:
    jid = job["id"]
    preset = _job_preset(job)
    C = preset["clips"]
    info = media.probe(video)
    _charge(job, info["duration"])
    span = 100 - base
    prog(base, "Распознаю речь…")
    tr = transcribe.transcribe(media.extract_audio(video, work / f"{video.stem}_audio.wav"),
                               progress=prog.span(base, base + span * 0.4), duration=info["duration"])
    tr_path = work / f"{video.stem}_transcript.json"
    tr_path.write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")
    prog(base + span * 0.42, "Ищу громкие моменты…")
    loud = media.loudness_peaks(video)
    prog(base + span * 0.46, "ИИ выбирает лучшие моменты…")
    n = C["count"]
    cands = ai.find_highlights(tr, info["duration"], loud, min(n * 2, n + 6), C["min_sec"], C["max_sec"],
                               context=" ".join(x for x in (C["context"], context) if x))
    prog(base + span * 0.52, "ИИ просматривает кадры…")
    hl = ai.visual_rerank(video, cands, n, C["context"])
    src_lang = tr.get("language") or ""
    T, S, V = preset["translate"], preset["subs"], preset["voice"]
    need_tr = (V["enabled"] or S["lang"] == "translate") and src_lang != T["target"]
    r0 = base + span * 0.56
    for i, hgl in enumerate(hl, 1):
        if _stop_flags.get(jid, threading.Event()).is_set():
            break
        prog(r0 + (100 - r0) * (i - 1) / max(1, len(hl)), f"Рендер клипа {i}/{len(hl)}: {hgl.hook}")
        name = f"{video.stem}_clip{i:02d}"
        out, cover, texts = render_clip(video, info, work, name, preset, tr, hgl.start, hgl.end, hgl.hook,
                                        job["user_id"], need_translate=need_tr)
        thumb = render.thumbnail(out, work / f"{name}.jpg")
        meta = {"src": str(video), "transcript": str(tr_path), "texts": texts, "overrides": {},
                "hooks": list(dict.fromkeys([hgl.hook, *getattr(hgl, "alt_hooks", [])]))[:4],
                "duration": info["duration"], "name": name, "version": 1}
        cid = db.add_clip(jid, path=str(out), thumb=str(thumb), cover=str(cover), title=hgl.title,
                          description=hgl.description, hashtags=hgl.hashtags, hook=hgl.hook, score=hgl.score,
                          start=hgl.start, end_=hgl.end, status="ready", meta=meta)
        _route(cid, preset)
    return len(hl)


def run_clips(job: dict):
    work = job_dir(job["id"])
    src = job["source"]
    prog = Progress(job["id"])
    if not src.startswith("file:") and download.is_live(src):
        flag = _stop_flags.setdefault(job["id"], threading.Event())
        import billing
        if not billing.limits(db.get_user(job["user_id"]) or {})["live"]:
            raise QuotaError("Запись live-стримов доступна на тарифе Pro — или вставь ссылку на запись стрима (VOD)")
        total = 0
        chunk_min = config.LIVE_CHUNK_MINUTES
        db.update_job(job["id"], pct=-1)
        for k, chunk in enumerate(download.record_live_chunks(src, work / "live", chunk_min, flag.is_set)):
            cw = work / f"part{k:04d}"
            cw.mkdir(exist_ok=True)
            try:
                total += make_clips(job, chunk, cw, Progress(job["id"], f"[кусок {k + 1}] "),
                                    context="Это фрагмент идущего стрима.", base=0)
            except QuotaError:
                raise
            except Exception:
                log.exception("Кусок %s не обработан", k)
            db.update_job(job["id"], pct=-1, eta=0, progress=f"Готово клипов: {total}. Записываю дальше…")
        return f"Стрим завершён. Клипов: {total}"
    video = Path(src[5:]) if src.startswith("file:") else _download(job, work, prog)
    n = make_clips(job, video, work, prog)
    return f"Готово: {n} клипов"


# ---------------- пайплайн 2: перевод + озвучка ----------------

def run_translate(job: dict):
    jid = job["id"]
    prog = Progress(jid)
    preset = _job_preset(job)
    # перевод: субтитры на языке перевода; озвучка включена, если не выключена в форме
    preset["subs"]["lang"] = "translate"
    preset["voice"]["enabled"] = job["options"].get("voice", True)
    preset["subs"]["enabled"] = job["options"].get("subs", preset["subs"]["enabled"])
    work = job_dir(jid)
    video = Path(job["source"][5:]) if job["source"].startswith("file:") else _download(job, work, prog)
    info = media.probe(video)
    _charge(job, info["duration"])
    prog(5, "Распознаю речь…")
    tr = transcribe.transcribe(media.extract_audio(video, work / "audio.wav"), progress=prog.span(5, 45),
                               duration=info["duration"])
    if not tr["segments"]:
        raise RuntimeError("В видео не найдено речи")
    tr_path = work / "transcript.json"
    tr_path.write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")
    T = preset["translate"]
    prog(46, f"Перевожу {len(tr['segments'])} фраз…")
    t = ai.translate(tr, T["target"])
    texts = {str(i): s.ru for i, s in enumerate(t.segments)}
    prog(55, "Озвучиваю и свожу видео…" if preset["voice"]["enabled"] else "Свожу видео…")
    out, cover, texts = render_clip(video, info, work, "translated", preset, tr, 0, info["duration"], "",
                                    job["user_id"], texts=texts, allow_cuts=False)
    segs, _ = clip_segments(tr, 0, info["duration"], texts)
    (work / "subtitles.srt").write_text(_srt(segs), encoding="utf-8")
    thumb = render.thumbnail(out, work / "translated.jpg", at=min(2.0, info["duration"] / 2))
    meta = {"src": str(video), "transcript": str(tr_path), "texts": texts, "overrides": {}, "hooks": [],
            "duration": info["duration"], "name": "translated", "version": 1, "kind": "translate"}
    cid = db.add_clip(jid, path=str(out), thumb=str(thumb), cover=str(cover), title=t.title,
                      description=t.description, hashtags=t.hashtags, hook="", score=0, start=0,
                      end_=info["duration"], status="ready", meta=meta)
    _route(cid, preset)
    return "Готово: видео переведено"


# ---------------- пайплайн 3: перерендер из редактора ----------------

def run_rerender(job: dict):
    prog = Progress(job["id"])
    clip = db.get_clip(job["options"]["clip_id"])
    meta = clip["meta"]
    src = Path(meta.get("src", ""))
    if not src.exists():
        raise RuntimeError("Исходное видео уже удалено по сроку хранения — перемонтаж невозможен")
    preset = _job_preset(job)
    if meta.get("kind") == "translate":
        preset["subs"]["lang"] = "translate"
    info = media.probe(src)
    tr = json.loads(Path(meta["transcript"]).read_text(encoding="utf-8"))
    prog(10, "Перемонтирую клип…")
    work = Path(clip["path"]).parent
    ver = int(meta.get("version", 1)) + 1
    name = f"{meta.get('name', 'clip')}_v{ver}"
    texts = meta.get("texts") or {}
    T, S, V = preset["translate"], preset["subs"], preset["voice"]
    need_tr = bool(texts) or ((V["enabled"] or S["lang"] == "translate") and tr.get("language") != T["target"])
    out, cover, texts = render_clip(src, info, work, name, preset, tr, clip["start"], clip["end_"], clip["hook"],
                                    job["user_id"], texts=texts, overrides=meta.get("overrides"),
                                    need_translate=need_tr, allow_cuts=meta.get("kind") != "translate")
    thumb = render.thumbnail(out, work / f"{name}.jpg")
    old = [clip["path"], clip["thumb"], clip.get("cover")]
    meta.update(texts=texts, version=ver)
    db.update_clip(clip["id"], path=str(out), thumb=str(thumb), cover=str(cover), meta=meta,
                   status="ready" if clip["status"] in ("ready", "rejected") else clip["status"])
    for f in old:
        if f and f not in (str(out), str(thumb), str(cover)):
            Path(f).unlink(missing_ok=True)
    return "Клип перемонтирован"


def _srt(segs):
    def ts(x):
        h, r = divmod(x, 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    return "\n".join(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n" for i, s in enumerate(segs, 1))


# ---------------- воркеры ----------------

RUNNERS = {"clips": run_clips, "translate": run_translate, "rerender": run_rerender}


def _after(job: dict, ok: bool, msg: str):
    """Письмо о готовности и награда за приглашение."""
    try:
        import emailer
        import referrals
        if job["kind"] != "rerender":
            emailer.job_finished(job, ok, msg)
        if ok:
            referrals.on_job_done(job["user_id"])
    except Exception:
        log.exception("after-job hooks")


def _worker():
    while True:
        _, _, jid = _q.get()
        job = db.get_job(jid)
        if not job or job["status"] == "cancelled":
            continue
        try:
            db.update_job(jid, status="running", started=time.time(), pct=0, eta=0)
            msg = RUNNERS.get(job["kind"], run_clips)(job)
            db.update_job(jid, status="done", progress=msg, pct=100, eta=0)
            _after(job, True, msg)
        except QuotaError as e:
            log.info("Job %s: лимит — %s", jid, e)
            db.update_job(jid, status="error", error=str(e), progress="Лимит")
        except Exception as e:
            log.error("Job %s failed: %s", jid, traceback.format_exc())
            db.update_job(jid, status="error", error=str(e)[:2000], progress="Ошибка")
            _after(job, False, str(e))


def start_workers(n: int = 0):
    """n потоков: live-запись не блокирует обработку остальных задач."""
    for j in db.list_jobs(None, 1000):
        if j["status"] in ("queued", "running"):
            db.update_job(j["id"], status="queued", progress="Перезапуск после рестарта")
            enqueue(j["id"])
    for _ in range(n or config.WORKERS):
        threading.Thread(target=_worker, daemon=True).start()
