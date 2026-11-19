"""Сайт AutoClips: python app.py → http://localhost:8000"""
import logging
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

import auth
import backup
import billing
import config
import db
import diagnostics
import emailer
import jobs
import presets
import referrals
import scheduler
import stats
from pipeline import fonts, media, render, subtitles, tts
from publishers import PLATFORMS, accounts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("app")

if not config.SECRET_KEY:
    key_file = config.DATA_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_urlsafe(48))
    config.SECRET_KEY = key_file.read_text().strip()

app = FastAPI(title=config.SITE_NAME, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY, session_cookie="ac_session",
                   max_age=30 * 86400, same_site="lax", https_only=config.PUBLIC_BASE_URL.startswith("https"))
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))
templates.env.filters["dt"] = lambda t: time.strftime("%d.%m %H:%M", time.localtime(t)) if t else "—"
_oauth_states: dict[str, tuple[float, int]] = {}
PLATFORM_NAMES = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube Shorts"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}
U = Depends(auth.require_user)


@app.on_event("startup")
def _startup():
    db.init()
    jobs.start_workers()
    scheduler.start()
    billing.start()
    stats.start()
    backup.start()
    threading.Thread(target=fonts.ensure_defaults, daemon=True).start()


def page(request: Request, tpl: str, user: dict | None = None, **ctx):
    usage = None
    if user:
        lim = billing.limits(user)
        usage = {"used": round(db.minutes_today(user["id"])), "limit": lim["minutes"], "plan": lim["plan"],
                 "until": user.get("plan_until") or 0}
    return templates.TemplateResponse(request, tpl, {
        "user": user, "usage": usage, "site": config.SITE_NAME, "path": request.url.path,
        "connected": accounts.connected(user["id"]) if user else {}, "platform_names": PLATFORM_NAMES,
        "langs": presets.LANGS, "msg": request.query_params.get("msg", ""), **ctx})


def back(url="/app", msg: str = ""):
    if msg:
        url += ("&" if "?" in url else "?") + "msg=" + msg
    return RedirectResponse(url, status_code=303)


def _ensure_preset(uid: int):
    if not db.list_presets(uid):
        db.save_preset(uid, 0, presets.full({"name": "Стандарт"}))


async def _save_upload(user: dict, f: UploadFile) -> str:
    d = config.DATA_DIR / "uploads" / f"{user['id']}_{int(time.time())}_{secrets.token_hex(4)}"
    d.mkdir(parents=True, exist_ok=True)
    path = d / re.sub(r"[^\w.\-]", "_", Path(f.filename or "video.mp4").name)
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    size = 0
    with open(path, "wb") as out:
        while chunk := await f.read(1024 * 1024):
            size += len(chunk)
            if size > limit and not user["is_admin"]:
                out.close()
                shutil.rmtree(d, ignore_errors=True)
                raise HTTPException(413, f"Файл больше {config.MAX_UPLOAD_MB} МБ")
            out.write(chunk)
    return f"file:{path}"


def media_files(uid: int, kind: str) -> list[str]:
    ext = IMG_EXT if kind == "image" else AUDIO_EXT
    return sorted(p.name for p in render.media_dir(uid).glob("*") if p.suffix.lower() in ext)


def check_url(url: str) -> str | None:
    """Только публичные http(s)-ссылки: никаких file:, localhost и внутренних адресов сервера."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return "Ссылка должна начинаться с https://"
    try:
        for info in socket.getaddrinfo(u.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return "Эта ссылка недоступна"
    except socket.gaierror:
        return "Сайт по ссылке не найден"
    return None


def _own_job(job_id: int, user: dict) -> dict:
    j = db.get_job(job_id)
    if not j or (j["user_id"] != user["id"] and not user["is_admin"]):
        raise HTTPException(404)
    return j


def _own_clip(clip_id: int, user: dict) -> dict:
    c = db.get_clip(clip_id)
    if not c or (db.clip_owner(clip_id) != user["id"] and not user["is_admin"]):
        raise HTTPException(404)
    return c


# ================= Публичные страницы и вход =================

@app.get("/", response_class=HTMLResponse)
def landing(request: Request, ref: str = ""):
    if ref:
        request.session["ref"] = ref[:20]
    user = auth.current_user(request)
    if user:
        return back("/app")
    return page(request, "landing.html", free_minutes=config.FREE_MINUTES_PER_DAY, signup=config.ALLOW_SIGNUP)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = "/app"):
    return page(request, "auth.html", mode="login", next=next, signup=config.ALLOW_SIGNUP)


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request, ref: str = ""):
    if ref:
        request.session["ref"] = ref[:20]
    inviter = db.user_by_ref(request.session.get("ref", "")) if request.session.get("ref") else None
    return page(request, "auth.html", mode="register", next="/app", signup=config.ALLOW_SIGNUP,
                invited=bool(inviter), trial_days=config.REF_FRIEND_DAYS if inviter else config.TRIAL_DAYS)


@app.get("/r/{code}")
def ref_link(request: Request, code: str):
    """Реферальная ссылка: запоминаем, кто пригласил, и ведём на регистрацию."""
    request.session["ref"] = code[:20]
    return back("/register")


def _safe_next(n: str) -> str:
    return n if n.startswith("/") and not n.startswith("//") else "/app"


@app.post("/login")
def do_login(request: Request, email: str = Form(...), password: str = Form(...), next: str = Form("/app")):
    ip = request.client.host if request.client else "?"
    if auth.rate_limited(f"login:{ip}"):
        return page(request, "auth.html", mode="login", next=next, error="Слишком много попыток, подожди 10 минут",
                    signup=config.ALLOW_SIGNUP)
    try:
        u = auth.login(email, password)
    except ValueError as e:
        return page(request, "auth.html", mode="login", next=next, error=str(e), email=email,
                    signup=config.ALLOW_SIGNUP)
    request.session["uid"] = u["id"]
    return back(_safe_next(next))


@app.post("/register")
def do_register(request: Request, email: str = Form(...), password: str = Form(...), name: str = Form(""),
                agree: bool = Form(False)):
    ip = request.client.host if request.client else "?"
    err = None
    if auth.rate_limited(f"reg:{ip}", limit=5, window=3600):
        err = "Слишком много регистраций с этого адреса, попробуй позже"
    elif not agree:
        err = "Нужно согласиться с правилами"
    if not err:
        try:
            u = auth.register(email, password, name)
            _ensure_preset(u["id"])
            referrals.on_register(u, request.session.pop("ref", None), ip)
            request.session["uid"] = u["id"]
            u = db.get_user(u["id"])
            gift = (f" Тебе включён Pro на {round((u['plan_until'] - time.time()) / 86400)} дн. — бесплатно."
                    if billing.active_plan(u) == "pro" else "")
            return back("/app", "Добро пожаловать!" + gift + " Вставь ссылку на стрим или видео и нажми «Запустить».")
        except ValueError as e:
            err = str(e)
    return page(request, "auth.html", mode="register", next="/app", error=err, email=email, name=name,
                signup=config.ALLOW_SIGNUP, trial_days=config.TRIAL_DAYS)


def _reset_serializer():
    from itsdangerous import URLSafeTimedSerializer
    return URLSafeTimedSerializer(config.SECRET_KEY, salt="password-reset")


@app.get("/forgot", response_class=HTMLResponse)
def forgot_page(request: Request):
    return page(request, "forgot.html", sent=False, mail_ok=emailer.enabled())


@app.post("/forgot", response_class=HTMLResponse)
def forgot(request: Request, email: str = Form(...)):
    ip = request.client.host if request.client else "?"
    if not auth.rate_limited(f"forgot:{ip}", limit=5, window=3600):
        u = db.user_by_email(email.strip())
        if u and not u["blocked"]:
            # хвост хэша пароля в токене: после смены пароля ссылка перестаёт работать
            token = _reset_serializer().dumps({"uid": u["id"], "h": u["pw_hash"][-16:]})
            base = config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
            emailer.password_reset(u, f"{base}/reset/{token}")
    # одинаковый ответ, чтобы нельзя было проверять, какие email зарегистрированы
    return page(request, "forgot.html", sent=True, mail_ok=emailer.enabled())


def _reset_user(token: str):
    from itsdangerous import BadData
    try:
        data = _reset_serializer().loads(token, max_age=3600)
    except BadData:
        return None
    u = db.get_user(data.get("uid"))
    return u if u and u["pw_hash"][-16:] == data.get("h") else None


@app.get("/reset/{token}", response_class=HTMLResponse)
def reset_page(request: Request, token: str):
    return page(request, "reset.html", token=token, valid=bool(_reset_user(token)))


@app.post("/reset/{token}", response_class=HTMLResponse)
def reset(request: Request, token: str, password: str = Form(...)):
    u = _reset_user(token)
    if not u:
        return page(request, "reset.html", token=token, valid=False)
    if len(password) < 8:
        return page(request, "reset.html", token=token, valid=True, error="Пароль должен быть не короче 8 символов")
    db.update_user(u["id"], pw_hash=auth.hash_password(password))
    request.session["uid"] = u["id"]
    return back("/app", "Пароль изменён")


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return back("/")


@app.get("/terms", response_class=HTMLResponse)
def terms(request: Request):
    return page(request, "terms.html", user=auth.current_user(request))


# ================= Кабинет: задачи =================

@app.get("/app", response_class=HTMLResponse)
def dashboard(request: Request, user=U):
    _ensure_preset(user["id"])
    js = db.list_jobs(user["id"], 40)
    for j in js:
        j["clips"] = db.clips_for(j["id"]) if j["kind"] != "rerender" else []
        j["preset_name"] = j["options"].get("preset", {}).get("name", "")
        j["position"] = jobs.queue_position(j["id"]) if j["status"] == "queued" else 0
    js = [j for j in js if j["kind"] != "rerender" or j["status"] in ("queued", "running", "error")]
    return page(request, "index.html", user, jobs=js, presets=db.list_presets(user["id"]),
                running=any(j["status"] in ("queued", "running") for j in js))


def _submit(user, kind, source, preset_id, overrides=None, extra=None):
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        return back("/app", str(e))
    jobs.submit(user["id"], kind, source, preset_id, overrides, extra=extra)
    return back("/app")


@app.post("/jobs/clips")
async def new_clips(user=U, url: str = Form(""), file: UploadFile | None = File(None), preset_id: int = Form(0),
                    count: int = Form(0)):
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        return back("/app", str(e))
    if file and file.filename:
        source = await _save_upload(user, file)
    else:
        source = url.strip()
        if not source:
            return back("/app", "Вставь ссылку или выбери файл")
        if err := check_url(source):
            return back("/app", err)
    return _submit(user, "clips", source, preset_id, {"clips": {"count": min(count, 30)}} if count else None)


@app.post("/jobs/translate")
async def new_translate(user=U, url: str = Form(""), file: UploadFile | None = File(None),
                        preset_id: int = Form(0), target: str = Form("ru"), fmt: str = Form("preset"),
                        voice: bool = Form(False), subs: bool = Form(False)):
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        return back("/app", str(e))
    if file and file.filename:
        source = await _save_upload(user, file)
    else:
        source = url.strip()
        if not source:
            return back("/app", "Вставь ссылку или выбери файл")
        if err := check_url(source):
            return back("/app", err)
    if not voice and not subs:
        voice = subs = True
    ov = {"translate": {"target": target if target in presets.LANGS else "ru"}}
    if fmt == "original":
        ov["layout"] = {"mode": "original"}
    elif fmt == "vertical":
        ov["layout"] = {"mode": "blur"}
    return _submit(user, "translate", source, preset_id, ov, extra={"voice": voice, "subs": subs})


@app.post("/jobs/{job_id}/stop")
def stop_job(job_id: int, user=U):
    j = _own_job(job_id, user)
    jobs.stop(job_id)
    if j["status"] == "queued":
        db.update_job(job_id, status="cancelled", progress="Отменено")
    return back("/app")


@app.post("/jobs/{job_id}/retry")
def retry_job(job_id: int, user=U):
    _own_job(job_id, user)
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        return back("/app", str(e))
    db.update_job(job_id, status="queued", error=None, progress="Повтор")
    jobs.enqueue(job_id)
    return back("/app")


@app.get("/jobs/{job_id}/srt")
def job_srt(job_id: int, user=U):
    _own_job(job_id, user)
    p = jobs.job_dir(job_id) / "subtitles.srt"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, filename=f"subtitles_{job_id}.srt")


@app.get("/clips/{clip_id}/video")
def clip_video(clip_id: int, user=U):
    c = _own_clip(clip_id, user)
    if not c["path"] or not Path(c["path"]).exists():
        raise HTTPException(404, "Клип удалён по сроку хранения")
    return FileResponse(c["path"], media_type="video/mp4", filename=Path(c["path"]).name)


@app.get("/clips/{clip_id}/thumb")
def clip_thumb(clip_id: int, user=U):
    c = _own_clip(clip_id, user)
    if not c["thumb"] or not Path(c["thumb"]).exists():
        raise HTTPException(404)
    return FileResponse(c["thumb"], media_type="image/jpeg")


@app.post("/clips/{clip_id}/edit")
def edit_clip(clip_id: int, user=U, title: str = Form(...), description: str = Form(""),
              hashtags: str = Form("")):
    _own_clip(clip_id, user)
    tags = [t.strip().lstrip("#") for t in hashtags.replace(",", " ").split() if t.strip()]
    db.update_clip(clip_id, title=title[:200], description=description[:2000], hashtags=tags[:30])
    return back("/app")


@app.post("/clips/{clip_id}/publish")
def publish(clip_id: int, user=U, platforms: list[str] = Form([]), when: str = Form("now")):
    _own_clip(clip_id, user)
    platforms = [p for p in platforms if p in PLATFORMS]
    if not platforms:
        return back("/app", "Отметь хотя бы одну площадку")
    if when == "queue":
        p = jobs.preset_of_clip(db.get_clip(clip_id))
        p["publish"]["platforms"] = platforms
        jobs.schedule_clip(clip_id, p)
        return back("/app", "Добавлено в очередь публикаций")
    threading.Thread(target=jobs.publish_clip, args=(clip_id, platforms), daemon=True).start()
    return back("/app", "Публикуем… результат появится под клипом через минуту")


@app.get("/clips/{clip_id}/cover")
def clip_cover(clip_id: int, user=U):
    c = _own_clip(clip_id, user)
    if not c.get("cover") or not Path(c["cover"]).exists():
        raise HTTPException(404)
    return FileResponse(c["cover"], media_type="image/jpeg", filename=f"cover_{clip_id}.jpg")


# ---------- редактор клипа ----------

def _editor_ctx(clip: dict) -> dict:
    import json as _json
    meta = clip.get("meta") or {}
    tr_path = Path(meta.get("transcript", ""))
    src_ok = Path(meta.get("src", "")).exists() and tr_path.exists()
    segs = []
    if tr_path.exists():
        tr = _json.loads(tr_path.read_text(encoding="utf-8"))
        texts, over = meta.get("texts") or {}, meta.get("overrides") or {}
        lo, hi = clip["start"] - 60, clip["end_"] + 60
        for i, sg in enumerate(tr["segments"]):
            if sg["end"] < lo or sg["start"] > hi:
                continue
            k = str(i)
            segs.append({"idx": i, "start": sg["start"], "end": sg["end"],
                         "text": over.get(k, texts.get(k, sg["text"])), "orig": sg["text"],
                         "inside": sg["end"] > clip["start"] and sg["start"] < clip["end_"]})
    return {"meta": meta, "segs": segs, "src_ok": src_ok,
            "duration": meta.get("duration") or clip["end_"], "hooks": meta.get("hooks") or []}


@app.get("/clips/{clip_id}/editor", response_class=HTMLResponse)
def clip_editor(request: Request, clip_id: int, user=U):
    c = _own_clip(clip_id, user)
    j = db.get_job(c["job_id"])
    busy = any(x["kind"] == "rerender" and x["status"] in ("queued", "running")
               and x["options"].get("clip_id") == clip_id for x in db.list_jobs(user["id"], 30))
    return page(request, "editor.html", user, c=c, job=j, busy=busy, ts=int(time.time()), **_editor_ctx(c))


@app.post("/clips/{clip_id}/editor")
async def clip_editor_save(request: Request, clip_id: int, user=U):
    c = _own_clip(clip_id, user)
    form = await request.form()
    ctx = _editor_ctx(c)
    if not ctx["src_ok"]:
        return back(f"/clips/{clip_id}/editor", "Исходное видео уже удалено — перемонтаж недоступен")
    try:
        start = max(0.0, float(form.get("start", c["start"])))
        end = min(float(ctx["duration"]), float(form.get("end", c["end_"])))
    except ValueError:
        return back(f"/clips/{clip_id}/editor", "Неверное время")
    if end - start < 3 or end - start > 180:
        return back(f"/clips/{clip_id}/editor", "Клип должен быть от 3 до 180 секунд")
    hook = (form.get("hook_custom") or form.get("hook") or c["hook"]).strip()[:80]
    meta = dict(ctx["meta"])
    texts, over = meta.get("texts") or {}, dict(meta.get("overrides") or {})
    for sg in ctx["segs"]:
        k = str(sg["idx"])
        val = form.get(f"seg_{sg['idx']}")
        if val is None:
            continue
        val = val.strip()[:300]
        base = texts.get(k, sg["orig"])
        if val and val != base:
            over[k] = val
        else:
            over.pop(k, None)
    meta["overrides"] = over
    db.update_clip(clip_id, start=round(start, 2), end_=round(end, 2), hook=hook, meta=meta,
                   title=(form.get("title") or c["title"])[:200])
    try:
        jobs.check_quota(user)
    except jobs.QuotaError as e:
        return back(f"/clips/{clip_id}/editor", f"Сохранено, но перемонтаж не запущен: {e}")
    job = db.get_job(c["job_id"])
    jid = db.create_job(user["id"], "rerender", f"clip:{clip_id}",
                        {"preset": job["options"].get("preset"), "clip_id": clip_id})
    jobs.enqueue(jid)
    return back(f"/clips/{clip_id}/editor", "Перемонтирую… обычно это занимает до минуты")


@app.post("/clips/{clip_id}/reject")
def reject(clip_id: int, user=U):
    _own_clip(clip_id, user)
    db.update_clip(clip_id, status="rejected")
    return back("/app")


# ================= Шаблоны =================

@app.get("/presets", response_class=HTMLResponse)
def presets_list(request: Request, user=U):
    _ensure_preset(user["id"])
    return page(request, "presets.html", user, presets=db.list_presets(user["id"]), styles=presets.STYLES)


@app.get("/presets/{pid}", response_class=HTMLResponse)
def preset_edit(request: Request, pid: int, user=U):
    row = db.get_preset(pid, user["id"]) if pid else None
    if pid and not row:
        raise HTTPException(404)
    p = presets.full(row["data"] if row else {})
    return page(request, "preset_edit.html", user, pid=pid, p=p, font_names=fonts.names(),
                images=media_files(user["id"], "image"), audios=media_files(user["id"], "audio"),
                edge_voices=tts.edge_voices(p["translate"]["target"]),
                eleven_voices=tts.eleven_voices(user["eleven_key"]), ts=int(time.time()))


@app.post("/presets/{pid}")
async def preset_save(request: Request, pid: int, user=U):
    data = presets.from_form(await request.form())
    data["clips"]["count"] = max(1, min(30, data["clips"]["count"]))
    pid = db.save_preset(user["id"], pid, data)
    return back(f"/presets/{pid}#preview")


@app.post("/presets/style/{key}")
def preset_from_style(key: str, user=U):
    """Создать шаблон из готового стиля (нужные шрифты ставятся автоматически)."""
    if key not in presets.STYLES:
        raise HTTPException(404)
    names = {}
    for k, (family, weight) in presets.STYLES[key]["fonts"].items():
        try:
            names[k] = fonts.install_google(family, weight)
        except Exception as e:
            log.warning("Шрифт %s не установлен: %s", family, e)
    pid = db.save_preset(user["id"], 0, presets.from_style(key, names))
    return back(f"/presets/{pid}", "Стиль добавлен — можно сразу выбрать его при нарезке или подправить здесь")


@app.post("/presets/{pid}/duplicate")
def preset_dup(pid: int, user=U):
    row = db.get_preset(pid, user["id"])
    if not row:
        raise HTTPException(404)
    p = presets.full(row["data"])
    p["name"] += " (копия)"
    return back(f"/presets/{db.save_preset(user['id'], 0, p)}")


@app.post("/presets/{pid}/delete")
def preset_del(pid: int, user=U):
    if len(db.list_presets(user["id"])) > 1:
        db.delete_preset(pid, user["id"])
    return back("/presets")


def _preview_source(uid: int) -> tuple[Path, dict]:
    """Последнее видео пользователя или тестовая картинка."""
    cands = []
    for j in db.list_jobs(uid, 10):
        cands += list((config.DATA_DIR / "jobs" / str(j["id"])).glob("source.mp4"))
        if j["source"].startswith("file:"):
            cands.append(Path(j["source"][5:]))
    for c in cands:
        try:
            if c.exists():
                return c, media.probe(c)
        except Exception:
            continue
    test = config.DATA_DIR / "preview_src.mp4"
    if not test.exists():
        media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=8",
                   "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "8", "-c:v", "libx264",
                   "-c:a", "aac", "-shortest", test])
    return test, media.probe(test)


@app.get("/presets/{pid}/preview.jpg")
def preset_preview(pid: int, user=U):
    row = db.get_preset(pid, user["id"])
    if not row:
        raise HTTPException(404)
    p = presets.full(row["data"])
    src, info = _preview_source(user["id"])
    # кэш: пересчитываем только после изменения шаблона или смены исходника
    cache = config.DATA_DIR / "cache" / "previews"
    cache.mkdir(parents=True, exist_ok=True)
    cached = cache / f"{user['id']}_{pid}_{int(row['updated'] or 0)}_{abs(hash(str(src))) % 10**8}.jpg"
    if cached.exists():
        return FileResponse(cached, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
    for old in cache.glob(f"{user['id']}_{pid}_*.jpg"):
        old.unlink(missing_ok=True)
    at = min(info["duration"] / 2, 30)
    vertical = p["layout"]["mode"] != "original"
    w, h = (1080, 1920) if vertical else (info["width"] // 2 * 2, info["height"] // 2 * 2)
    words = [("это", 0.0, 0.6), ("просто", 0.6, 1.2), ("жесть", 1.2, 3.0)]
    segs = [{"start": 0.0, "end": 3.0, "text": "это просто жесть",
             "words": [{"start": s, "end": e, "word": wd} for wd, s, e in words]}]
    out = config.DATA_DIR / "cache"
    out.mkdir(exist_ok=True)
    tag = f"{user['id']}_{pid}_{secrets.token_hex(3)}"
    ass = subtitles.build_ass(out / f"preview_{tag}.ass", segs, 3.0, p, hook="ПРИМЕР ЗАГОЛОВКА", w=w, h=h)
    img = render.preview_frame(src, out / f"preview_{tag}.jpg", p, ass, at, info["has_audio"],
                               (info["width"], info["height"]), user_id=user["id"])
    img.replace(cached)
    ass.unlink(missing_ok=True)
    return FileResponse(cached, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# ================= Библиотека: шрифты, медиа, голоса =================

@app.get("/library", response_class=HTMLResponse)
def library(request: Request, user=U, lang: str = "ru"):
    used = sum(p.stat().st_size for p in render.media_dir(user["id"]).glob("*")) // (1024 * 1024)
    return page(request, "library.html", user, fonts=fonts.installed(), suggested=fonts.SUGGESTED,
                images=media_files(user["id"], "image"), audios=media_files(user["id"], "audio"), lang=lang,
                edge_voices=tts.edge_voices(lang), eleven_voices=tts.eleven_voices(user["eleven_key"]),
                has_eleven=bool(user["eleven_key"]), media_used=used, media_limit=billing.limits(user)["media_mb"])


@app.post("/fonts/google")
def font_google(user=U, family: str = Form(...), weight: int = Form(400)):
    family = re.sub(r"[^\w ]", "", family).strip()[:60]
    try:
        return back("/library", "Установлен шрифт: " + fonts.install_google(family, weight))
    except Exception as e:
        return back("/library", f"Ошибка: {e}")


@app.post("/fonts/upload")
async def font_upload(user=U, file: UploadFile = File(...)):
    data = await file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        return back("/library", "Шрифт больше 20 МБ")
    try:
        return back("/library", "Загружен шрифт: " + fonts.save_upload(file.filename, data))
    except Exception as e:
        return back("/library", f"Ошибка: {e}")


@app.post("/fonts/{file}/delete")
def font_delete(file: str, user=Depends(auth.require_admin)):
    fonts.delete(file)
    return back("/library")


@app.post("/media/upload")
async def media_upload(user=U, files: list[UploadFile] = File(...)):
    d = render.media_dir(user["id"])
    mb = billing.limits(user)["media_mb"]
    limit = mb * 1024 * 1024
    used = sum(p.stat().st_size for p in d.glob("*"))
    for f in files:
        name = re.sub(r"[^\w.\-]", "_", Path(f.filename or "file").name)
        if Path(name).suffix.lower() not in IMG_EXT | AUDIO_EXT:
            continue
        data = await f.read()
        if used + len(data) > limit and not user["is_admin"]:
            return back("/library", f"Превышен лимит медиатеки {mb} МБ на твоём тарифе")
        (d / name).write_bytes(data)
        used += len(data)
    return back("/library")


@app.get("/media/{name}")
def media_get(name: str, user=U):
    p = render.media_dir(user["id"]) / Path(name).name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


@app.post("/media/{name}/delete")
def media_delete(name: str, user=U):
    (render.media_dir(user["id"]) / Path(name).name).unlink(missing_ok=True)
    return back("/library")


@app.get("/voices/preview")
def voice_preview(request: Request, user=U, provider: str = "edge", voice: str = "ru-RU-DmitryNeural",
                  rate: int = 0, pitch: int = 0, text: str = "Привет! Это пример озвучки для твоих клипов."):
    if auth.rate_limited(f"voice:{user['id']}", limit=30, window=600):
        return Response("Слишком много прослушиваний, подожди пару минут", status_code=429)
    out = config.DATA_DIR / "cache"
    out.mkdir(exist_ok=True)
    f = out / f"voice_{secrets.token_hex(6)}.mp3"
    v = {"provider": provider, "voice": voice, "eleven_voice_id": voice, "rate": rate, "pitch": pitch,
         "eleven_key": user["eleven_key"]}
    try:
        tts.synth(text[:200], f, v)
    except Exception as e:
        return Response(f"Ошибка озвучки: {e}", status_code=502)
    data = f.read_bytes()
    f.unlink(missing_ok=True)
    return Response(data, media_type="audio/mpeg")


@app.post("/voices/clone")
async def voice_clone(user=U, name: str = Form(...), files: list[UploadFile] = File(...)):
    try:
        vid = tts.eleven_clone(user["eleven_key"], name[:50], [(f.filename, await f.read()) for f in files[:5]])
        return back("/library", f"Голос «{name}» создан. Выбери его в шаблоне → Озвучка → ElevenLabs.")
    except Exception as e:
        return back("/library", f"Ошибка клонирования: {e}")


# ================= Автопилот =================

@app.get("/autopilot", response_class=HTMLResponse)
def autopilot(request: Request, user=U):
    return page(request, "autopilot.html", user, watchers=db.list_watchers(user["id"]),
                presets=db.list_presets(user["id"]), posts=db.list_posts(user["id"]),
                max_watchers=billing.limits(user)["watchers"], live_allowed=billing.limits(user)["live"],
                chunk_min=config.LIVE_CHUNK_MINUTES)


@app.post("/watchers")
def watcher_add(user=U, name: str = Form(""), url: str = Form(...), mode: str = Form("live"),
                action: str = Form("clips"), preset_id: int = Form(0)):
    lim = billing.limits(user)
    if len(db.list_watchers(user["id"])) >= lim["watchers"]:
        return back("/autopilot", f"На твоём тарифе можно следить максимум за {lim['watchers']} канал(ами)")
    if mode == "live" and not lim["live"]:
        return back("/autopilot", "Слежение за стримами доступно на тарифе Pro")
    url = url.strip()
    if mode == "live" and re.fullmatch(r"\w+", url):
        url = f"https://www.twitch.tv/{url}"
    if err := check_url(url):
        return back("/autopilot", err)
    if not db.get_preset(preset_id, user["id"]):
        preset_id = db.list_presets(user["id"])[0]["id"]
    db.add_watcher(user_id=user["id"], name=(name or url.rstrip("/").split("/")[-1])[:60], url=url,
                   mode="live" if mode == "live" else "videos",
                   action="translate" if action == "translate" else "clips",
                   preset_id=preset_id, enabled=1, seen=[])
    return back("/autopilot")


def _own_watcher(wid, user):
    w = db.get_watcher(wid, user["id"])
    if not w:
        raise HTTPException(404)
    return w


@app.post("/watchers/{wid}/toggle")
def watcher_toggle(wid: int, user=U):
    w = _own_watcher(wid, user)
    db.update_watcher(wid, enabled=0 if w["enabled"] else 1)
    return back("/autopilot")


@app.post("/watchers/{wid}/check")
def watcher_check(wid: int, user=U):
    w = _own_watcher(wid, user)
    threading.Thread(target=scheduler.check_watcher, args=(w,), daemon=True).start()
    return back("/autopilot", "Проверяю… обнови страницу через минуту")


@app.post("/watchers/{wid}/delete")
def watcher_delete(wid: int, user=U):
    _own_watcher(wid, user)
    db.delete_watcher(wid, user["id"])
    return back("/autopilot")


@app.post("/posts/{post_id}/delete")
def post_delete(post_id: int, user=U):
    if db.post_owner(post_id) == user["id"]:
        db.delete_post(post_id)
    return back("/autopilot")


@app.post("/posts/{post_id}/now")
def post_now(post_id: int, user=U):
    if db.post_owner(post_id) == user["id"]:
        db.update_post(post_id, run_at=time.time())
    return back("/autopilot")


# ================= Профиль и аккаунты соцсетей =================

@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, user=U):
    accs = {p: db.get_account(user["id"], p) for p in PLATFORMS}
    return page(request, "settings.html", user, accounts=accs)


@app.post("/settings")
def settings_save(user=U, name: str = Form(""), eleven_key: str = Form(""), notify_email: bool = Form(False)):
    db.update_user(user["id"], name=name.strip()[:60] or user["name"], eleven_key=eleven_key.strip(),
                   notify_email=int(notify_email))
    return back("/settings", "Сохранено")


@app.post("/settings/password")
def settings_password(user=U, old: str = Form(...), new: str = Form(...)):
    if not auth.verify_password(old, user["pw_hash"]):
        return back("/settings", "Старый пароль неверный")
    if len(new) < 8:
        return back("/settings", "Новый пароль должен быть не короче 8 символов")
    db.update_user(user["id"], pw_hash=auth.hash_password(new))
    return back("/settings", "Пароль изменён")


def _redirect_uri(request: Request, platform: str) -> str:
    base = config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    return f"{base}/auth/{platform}/callback"


@app.get("/auth/{platform}")
def connect(platform: str, request: Request, user=U):
    if platform not in PLATFORMS:
        raise HTTPException(404)
    state = secrets.token_urlsafe(16)
    _oauth_states[state] = (time.time(), user["id"])
    return RedirectResponse(PLATFORMS[platform].auth_url(_redirect_uri(request, platform), state))


@app.get("/auth/{platform}/callback")
def callback(platform: str, request: Request, code: str = "", state: str = "", error: str = ""):
    if platform not in PLATFORMS:
        raise HTTPException(404)
    if error or not code:
        return back("/settings", f"Подключение отменено {error}")
    ts, uid = _oauth_states.pop(state, (0, 0))
    user = auth.current_user(request)
    if ts < time.time() - 900 or not user or user["id"] != uid:
        return back("/settings", "Ссылка устарела, попробуй подключить ещё раз")
    try:
        PLATFORMS[platform].exchange_code(uid, code, _redirect_uri(request, platform))
    except Exception as e:
        log.exception("OAuth %s", platform)
        return back("/settings", f"Не удалось подключить: {e}")
    return back("/settings", f"{PLATFORM_NAMES[platform]} подключён")


@app.post("/auth/{platform}/disconnect")
def disconnect(platform: str, user=U):
    accounts.remove(user["id"], platform)
    return back("/settings")


# ================= Тарифы и оплата =================

def _plans_ctx():
    return {"plans": config.PLANS, "periods": config.PERIODS, "currency": config.PRICE_CURRENCY,
            "price": billing.price, "pay_enabled": billing.enabled()}


@app.get("/pricing", response_class=HTMLResponse)
def pricing(request: Request):
    return page(request, "pricing.html", auth.current_user(request), **_plans_ctx())


@app.get("/billing", response_class=HTMLResponse)
def billing_page(request: Request, user=U):
    code = referrals.ensure_code(user)
    base = config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    return page(request, "billing.html", user, payments=db.list_payments(user["id"], 50),
                current=billing.active_plan(user), ref_link=f"{base}/r/{code}",
                refs=db.referrals(user["id"]), ref_rewards=db.rewards_count(user["id"]),
                ref_friend_days=config.REF_FRIEND_DAYS, ref_inviter_days=config.REF_INVITER_DAYS,
                ref_max=config.REF_MAX_REWARDS, **_plans_ctx())


@app.post("/billing/buy")
def billing_buy(request: Request, user=U, plan: str = Form(...), months: int = Form(1)):
    if auth.rate_limited(f"buy:{user['id']}", limit=10, window=3600):
        return back("/billing", "Слишком много попыток, подожди немного")
    try:
        link = billing.create_invoice(user, plan, months)
    except Exception as e:
        log.warning("invoice: %s", e)
        return back("/billing", f"Не удалось создать счёт: {e}")
    return RedirectResponse(link, status_code=303)


@app.post("/billing/postback")
async def billing_postback(request: Request):
    """Уведомление CryptoCloud об оплате (URL указывается в настройках проекта CryptoCloud)."""
    try:
        data = dict(await request.form())
    except Exception:
        data = {}
    if not data:
        try:
            data = await request.json()
        except Exception:
            data = {}
    try:
        ok = billing.handle_postback(data)
    except Exception as e:
        log.warning("postback: %s", e)
        return Response("error", status_code=500)  # CryptoCloud повторит позже
    return {"message": "ok", "paid": ok}


@app.get("/billing/return")
def billing_return(user=U):
    """Сюда CryptoCloud возвращает пользователя после оплаты — сразу проверяем его последние счета."""
    paid = False
    for p in db.list_payments(user["id"], 5):
        if p["status"] == "created":
            try:
                paid = billing.check_payment(p) == "paid" or paid
            except Exception as e:
                log.warning("return check: %s", e)
    return back("/billing", "Оплата получена, тариф активирован 🎉" if paid else
                "Платёж ещё подтверждается сетью — тариф включится автоматически через несколько минут")


# ================= Статистика =================

@app.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request, user=U):
    rows = db.stats_for_user(user["id"])
    by_clip: dict[int, dict] = {}
    totals = {"views": 0, "likes": 0, "comments": 0, "shares": 0}
    plat = {}
    for r in rows:
        c = by_clip.setdefault(r["cid"], {"id": r["cid"], "title": r["title"], "views": 0, "likes": 0,
                                          "comments": 0, "platforms": {}, "updated": r["updated"]})
        for k in totals:
            totals[k] += r[k] or 0
            if k in c:
                c[k] += r[k] or 0
        c["platforms"][r["platform"]] = r["views"]
        p = plat.setdefault(r["platform"], {"views": 0, "clips": 0})
        p["views"] += r["views"] or 0
        p["clips"] += 1
    clips = sorted(by_clip.values(), key=lambda c: -c["views"])
    published = len(db.published_clips(user["id"]))
    return page(request, "stats.html", user, clips=clips, totals=totals, plat=plat, published=published,
                refresh_hours=config.STATS_REFRESH_HOURS)


@app.post("/stats/refresh")
def stats_refresh(user=U):
    if auth.rate_limited(f"stats:{user['id']}", limit=3, window=3600):
        return back("/stats", "Обновлять можно не чаще 3 раз в час")
    threading.Thread(target=stats.refresh, args=(user["id"],), daemon=True).start()
    return back("/stats", "Обновляю… данные появятся через минуту")


# ================= Админка =================

@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request, user=Depends(auth.require_admin)):
    jobs_all = db.list_jobs(None, 30)
    emails = {u["id"]: u["email"] for u in db.list_users()}
    for j in jobs_all:
        j["email"] = emails.get(j["user_id"], "?")
    users = db.list_users()
    for u in users:
        u["active_plan"] = billing.active_plan(u)
    return page(request, "admin.html", user, users=users, jobs=jobs_all, plans=config.PLANS,
                default_limit=config.FREE_MINUTES_PER_DAY, queue_size=jobs._q.qsize(),
                payments=db.list_payments(None, 50), revenue=db.revenue(), pay_enabled=billing.enabled())


@app.post("/admin/users/{uid}")
def admin_user(uid: int, user=Depends(auth.require_admin), minutes_limit: str = Form(""),
               blocked: bool = Form(False), is_admin: bool = Form(False)):
    if uid == user["id"]:
        blocked, is_admin = False, True  # себя не заблокировать
    lim = int(minutes_limit) if minutes_limit.strip().lstrip("-").isdigit() else None
    db.update_user(uid, minutes_limit=lim, blocked=int(blocked), is_admin=int(is_admin))
    if blocked:
        for j in db.list_jobs(uid, 100):
            if j["status"] in ("queued", "running"):
                jobs.stop(j["id"])
                db.update_job(j["id"], status="cancelled", progress="Пользователь заблокирован")
    return back("/admin", "Сохранено")


@app.get("/admin/backups", response_class=HTMLResponse)
def admin_backups(request: Request, user=Depends(auth.require_admin)):
    return page(request, "backups.html", user, backups=backup.listing(), every=config.BACKUP_EVERY_HOURS,
                keep=config.BACKUP_KEEP, email=config.BACKUP_EMAIL)


@app.post("/admin/backups")
def admin_backup_now(user=Depends(auth.require_admin)):
    try:
        f = backup.make()
        return back("/admin/backups", f"Копия создана: {f.name}")
    except Exception as e:
        return back("/admin/backups", f"Ошибка: {e}")


@app.get("/admin/backups/{name}")
def admin_backup_get(name: str, user=Depends(auth.require_admin)):
    p = backup.path_of(name)
    if not p:
        raise HTTPException(404)
    return FileResponse(p, media_type="application/zip", filename=p.name)


@app.get("/admin/diagnostics", response_class=HTMLResponse)
def admin_diag(request: Request, user=Depends(auth.require_admin)):
    st = diagnostics.state()
    groups: dict[str, list] = {}
    for r in st["results"]:
        groups.setdefault(r["group"], []).append(r)
    counts = {k: sum(1 for r in st["results"] if r["status"] == k) for k in ("ok", "warn", "fail")}
    return page(request, "diagnostics.html", user, st=st, groups=groups, counts=counts)


@app.post("/admin/diagnostics")
def admin_diag_run(user=Depends(auth.require_admin)):
    diagnostics.start()
    return back("/admin/diagnostics")


@app.post("/admin/users/{uid}/plan")
def admin_plan(uid: int, user=Depends(auth.require_admin), plan: str = Form("free"), days: int = Form(30)):
    if plan not in config.PLANS:
        raise HTTPException(400)
    billing.grant(uid, plan, days)
    return back("/admin", "Тариф выдан")


@app.get("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    import os
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), proxy_headers=True,
                forwarded_allow_ips="*")
