"""Веб-панель AutoClips: python app.py → http://localhost:8000"""
import logging
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

import config
import db
import jobs
import notify
import presets
import scheduler
import settings
from pipeline import fonts, media, render, subtitles, tts
from pipeline.render import MEDIA_DIR
from publishers import PLATFORMS, accounts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

app = FastAPI(title="AutoClips")
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))
templates.env.filters["dt"] = lambda t: time.strftime("%d.%m %H:%M", time.localtime(t)) if t else "—"
security = HTTPBasic(auto_error=False)
_oauth_states: dict[str, float] = {}
PLATFORM_NAMES = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube Shorts"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}


def auth(creds: HTTPBasicCredentials | None = Depends(security)):
    if not config.PANEL_PASSWORD:
        return
    if not creds or not secrets.compare_digest(creds.password, config.PANEL_PASSWORD):
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})


A = [Depends(auth)]


@app.on_event("startup")
def _startup():
    db.init()
    jobs.start_workers(2)
    scheduler.start()
    notify.start_bot()
    threading.Thread(target=fonts.ensure_defaults, daemon=True).start()


def page(request: Request, name: str, **ctx):
    return templates.TemplateResponse(request, name, {
        "connected": accounts.connected(), "platform_names": PLATFORM_NAMES, "path": request.url.path,
        "langs": presets.LANGS, **ctx})


def back(url="/"):
    return RedirectResponse(url, status_code=303)


async def _save_upload(f: UploadFile) -> str:
    d = config.DATA_DIR / "uploads" / f"{int(time.time())}_{secrets.token_hex(4)}"
    d.mkdir(parents=True, exist_ok=True)
    path = d / re.sub(r"[^\w.\-]", "_", Path(f.filename or "video.mp4").name)
    with open(path, "wb") as out:
        shutil.copyfileobj(f.file, out)
    return f"file:{path}"


def media_files(kind: str) -> list[str]:
    ext = IMG_EXT if kind == "image" else AUDIO_EXT
    return sorted(p.name for p in MEDIA_DIR.glob("*") if p.suffix.lower() in ext)


# ================= Главная =================

@app.get("/", response_class=HTMLResponse, dependencies=A)
def index(request: Request):
    js = db.list_jobs(40)
    for j in js:
        j["clips"] = db.clips_for(j["id"])
        j["preset_name"] = j["options"].get("preset", {}).get("name", "")
    return page(request, "index.html", jobs=js, presets=db.list_presets(),
                running=any(j["status"] in ("queued", "running") for j in js))


@app.post("/jobs/clips", dependencies=A)
async def new_clips(url: str = Form(""), file: UploadFile | None = File(None), preset_id: int = Form(0),
                    count: int = Form(0)):
    source = await _save_upload(file) if file and file.filename else url.strip()
    if not source:
        raise HTTPException(400, "Нужна ссылка или файл")
    jobs.submit("clips", source, preset_id, {"clips": {"count": count}} if count else None)
    return back()


@app.post("/jobs/translate", dependencies=A)
async def new_translate(url: str = Form(""), file: UploadFile | None = File(None), preset_id: int = Form(0),
                        target: str = Form("ru"), fmt: str = Form("preset"), voice: bool = Form(False),
                        subs: bool = Form(False)):
    source = await _save_upload(file) if file and file.filename else url.strip()
    if not source:
        raise HTTPException(400, "Нужна ссылка или файл")
    if not voice and not subs:
        voice = subs = True
    ov = {"translate": {"target": target}}
    if fmt == "original":
        ov["layout"] = {"mode": "original"}
    elif fmt == "vertical":
        ov["layout"] = {"mode": "blur"}
    jobs.submit("translate", source, preset_id, ov, extra={"voice": voice, "subs": subs})
    return back()


@app.post("/jobs/{job_id}/stop", dependencies=A)
def stop_job(job_id: int):
    jobs.stop(job_id)
    j = db.get_job(job_id)
    if j and j["status"] == "queued":
        db.update_job(job_id, status="cancelled", progress="Отменено")
    return back()


@app.post("/jobs/{job_id}/retry", dependencies=A)
def retry_job(job_id: int):
    j = db.get_job(job_id)
    if j:
        db.update_job(job_id, status="queued", error=None, progress="Повтор")
        jobs._q.put(job_id)
    return back()


@app.get("/jobs/{job_id}/srt", dependencies=A)
def job_srt(job_id: int):
    p = jobs.job_dir(job_id) / "subtitles.srt"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, filename=f"subtitles_{job_id}.srt")


@app.get("/clips/{clip_id}/video", dependencies=A)
def clip_video(clip_id: int):
    c = db.get_clip(clip_id)
    if not c or not Path(c["path"]).exists():
        raise HTTPException(404)
    return FileResponse(c["path"], media_type="video/mp4", filename=Path(c["path"]).name)


@app.get("/clips/{clip_id}/thumb", dependencies=A)
def clip_thumb(clip_id: int):
    c = db.get_clip(clip_id)
    if not c or not Path(c["thumb"]).exists():
        raise HTTPException(404)
    return FileResponse(c["thumb"], media_type="image/jpeg")


@app.post("/clips/{clip_id}/edit", dependencies=A)
def edit_clip(clip_id: int, title: str = Form(...), description: str = Form(""), hashtags: str = Form("")):
    tags = [t.strip().lstrip("#") for t in hashtags.replace(",", " ").split() if t.strip()]
    db.update_clip(clip_id, title=title, description=description, hashtags=tags)
    return back()


@app.post("/clips/{clip_id}/publish", dependencies=A)
def publish(clip_id: int, platforms: list[str] = Form([]), when: str = Form("now")):
    if when == "queue":
        p = jobs.preset_of_clip(db.get_clip(clip_id))
        p["publish"]["platforms"] = platforms
        jobs.schedule_clip(clip_id, p)
    else:
        threading.Thread(target=jobs.publish_clip, args=(clip_id, platforms), daemon=True).start()
    return back()


@app.post("/clips/{clip_id}/reject", dependencies=A)
def reject(clip_id: int):
    db.update_clip(clip_id, status="rejected")
    return back()


# ================= Шаблоны =================

@app.get("/presets", response_class=HTMLResponse, dependencies=A)
def presets_list(request: Request):
    return page(request, "presets.html", presets=db.list_presets())


@app.get("/presets/{pid}", response_class=HTMLResponse, dependencies=A)
def preset_edit(request: Request, pid: int):
    row = db.get_preset(pid) if pid else None
    p = presets.full(row["data"] if row else {})
    target = p["translate"]["target"]
    return page(request, "preset_edit.html", pid=pid, p=p, font_names=fonts.names(),
                images=media_files("image"), audios=media_files("audio"),
                edge_voices=tts.edge_voices(target), eleven_voices=tts.eleven_voices(),
                positions=list(subtitles.ALIGN), ts=int(time.time()))


@app.post("/presets/{pid}", dependencies=A)
async def preset_save(request: Request, pid: int):
    form = await request.form()
    pid = db.save_preset(pid, presets.from_form(form))
    return back(f"/presets/{pid}#preview")


@app.post("/presets/{pid}/duplicate", dependencies=A)
def preset_dup(pid: int):
    p = presets.full(db.get_preset(pid)["data"])
    p["name"] += " (копия)"
    return back(f"/presets/{db.save_preset(0, p)}")


@app.post("/presets/{pid}/delete", dependencies=A)
def preset_del(pid: int):
    if len(db.list_presets()) > 1:
        db.delete_preset(pid)
    return back("/presets")


def _preview_source() -> tuple[Path, dict]:
    """Последнее скачанное видео или тестовая картинка."""
    cands = sorted(list((config.DATA_DIR / "jobs").glob("*/source.mp4")) +
                   list((config.DATA_DIR / "uploads").glob("*/*.mp4")), key=lambda p: -p.stat().st_mtime)
    for c in cands:
        try:
            return c, media.probe(c)
        except Exception:
            continue
    test = config.DATA_DIR / "preview_src.mp4"
    if not test.exists():
        media.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=8",
                   "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "8", "-c:v", "libx264",
                   "-c:a", "aac", "-shortest", test])
    return test, media.probe(test)


@app.get("/presets/{pid}/preview.jpg", dependencies=A)
def preset_preview(pid: int):
    row = db.get_preset(pid)
    if not row:
        raise HTTPException(404)
    p = presets.full(row["data"])
    src, info = _preview_source()
    at = min(info["duration"] / 2, 30)
    vertical = p["layout"]["mode"] != "original"
    w, h = (1080, 1920) if vertical else (info["width"] // 2 * 2, info["height"] // 2 * 2)
    words = [("ЭТО", 0.0, 0.6), ("ПРОСТО", 0.6, 1.2), ("ЖЕСТЬ", 1.2, 3.0)]
    segs = [{"start": 0.0, "end": 3.0, "text": "это просто жесть",
             "words": [{"start": s, "end": e, "word": wd.lower()} for wd, s, e in words]}]
    out = config.DATA_DIR / "cache"
    out.mkdir(exist_ok=True)
    ass = subtitles.build_ass(out / f"preview_{pid}.ass", segs, 3.0, p, hook="ПРИМЕР ЗАГОЛОВКА", w=w, h=h)
    img = render.preview_frame(src, out / f"preview_{pid}.jpg", p, ass, at, info["has_audio"],
                               (info["width"], info["height"]))
    return FileResponse(img, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


# ================= Библиотека: шрифты, медиа, голоса =================

@app.get("/library", response_class=HTMLResponse, dependencies=A)
def library(request: Request, lang: str = "ru", msg: str = ""):
    return page(request, "library.html", fonts=fonts.installed(), suggested=fonts.SUGGESTED,
                images=media_files("image"), audios=media_files("audio"), lang=lang,
                edge_voices=tts.edge_voices(lang), eleven_voices=tts.eleven_voices(),
                has_eleven=bool(settings.get("elevenlabs_api_key")), msg=msg)


@app.post("/fonts/google", dependencies=A)
def font_google(family: str = Form(...), weight: int = Form(400)):
    try:
        name = fonts.install_google(family.strip(), weight)
        msg = f"Установлен шрифт: {name}"
    except Exception as e:
        msg = f"Ошибка: {e}"
    return back(f"/library?msg={msg}")


@app.post("/fonts/upload", dependencies=A)
async def font_upload(file: UploadFile = File(...)):
    try:
        msg = "Загружен шрифт: " + fonts.save_upload(file.filename, await file.read())
    except Exception as e:
        msg = f"Ошибка: {e}"
    return back(f"/library?msg={msg}")


@app.post("/fonts/{file}/delete", dependencies=A)
def font_delete(file: str):
    fonts.delete(file)
    return back("/library")


@app.post("/media/upload", dependencies=A)
async def media_upload(files: list[UploadFile] = File(...)):
    for f in files:
        name = re.sub(r"[^\w.\-]", "_", Path(f.filename or "file").name)
        if Path(name).suffix.lower() not in IMG_EXT | AUDIO_EXT:
            continue
        with open(MEDIA_DIR / name, "wb") as out:
            shutil.copyfileobj(f.file, out)
    return back("/library")


@app.get("/media/{name}", dependencies=A)
def media_get(name: str):
    p = MEDIA_DIR / Path(name).name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


@app.post("/media/{name}/delete", dependencies=A)
def media_delete(name: str):
    (MEDIA_DIR / Path(name).name).unlink(missing_ok=True)
    return back("/library")


@app.get("/voices/preview", dependencies=A)
def voice_preview(provider: str = "edge", voice: str = "ru-RU-DmitryNeural", rate: int = 0, pitch: int = 0,
                  text: str = "Привет! Это пример озвучки для твоих клипов."):
    out = config.DATA_DIR / "cache"
    out.mkdir(exist_ok=True)
    f = out / f"voice_{secrets.token_hex(4)}.mp3"
    v = {"provider": provider, "voice": voice, "eleven_voice_id": voice, "rate": rate, "pitch": pitch}
    try:
        tts.synth(text[:300], f, v)
    except Exception as e:
        return Response(f"Ошибка озвучки: {e}", status_code=502)
    data = f.read_bytes()
    f.unlink(missing_ok=True)
    return Response(data, media_type="audio/mpeg")


@app.post("/voices/clone", dependencies=A)
async def voice_clone(name: str = Form(...), files: list[UploadFile] = File(...)):
    try:
        vid = tts.eleven_clone(name, [(f.filename, await f.read()) for f in files])
        msg = f"Голос «{name}» создан ({vid}). Выбери его в шаблоне → Озвучка → ElevenLabs."
    except Exception as e:
        msg = f"Ошибка клонирования: {e}"
    return back(f"/library?msg={msg}")


# ================= Автопилот =================

@app.get("/autopilot", response_class=HTMLResponse, dependencies=A)
def autopilot(request: Request):
    return page(request, "autopilot.html", watchers=db.list_watchers(), presets=db.list_presets(),
                posts=db.list_posts(), now=time.time())


@app.post("/watchers", dependencies=A)
def watcher_add(name: str = Form(""), url: str = Form(...), mode: str = Form("live"),
                action: str = Form("clips"), preset_id: int = Form(0)):
    url = url.strip()
    if mode == "live" and re.fullmatch(r"[\w]+", url):
        url = f"https://www.twitch.tv/{url}"
    db.add_watcher(name=name or url.rstrip("/").split("/")[-1], url=url, mode=mode, action=action,
                   preset_id=preset_id, enabled=1, seen=[])
    return back("/autopilot")


@app.post("/watchers/{wid}/toggle", dependencies=A)
def watcher_toggle(wid: int):
    w = db.get_watcher(wid)
    db.update_watcher(wid, enabled=0 if w["enabled"] else 1)
    return back("/autopilot")


@app.post("/watchers/{wid}/check", dependencies=A)
def watcher_check(wid: int):
    threading.Thread(target=scheduler.check_watcher, args=(db.get_watcher(wid),), daemon=True).start()
    return back("/autopilot")


@app.post("/watchers/{wid}/delete", dependencies=A)
def watcher_delete(wid: int):
    db.delete_watcher(wid)
    return back("/autopilot")


@app.post("/posts/{post_id}/delete", dependencies=A)
def post_delete(post_id: int):
    db.delete_post(post_id)
    return back("/autopilot")


@app.post("/posts/{post_id}/now", dependencies=A)
def post_now(post_id: int):
    db.update_post(post_id, run_at=time.time())
    return back("/autopilot")


# ================= Настройки и аккаунты =================

@app.get("/settings", response_class=HTMLResponse, dependencies=A)
def settings_page(request: Request, msg: str = ""):
    return page(request, "settings.html", values=settings.all_(), fields=settings.FIELDS,
                accounts=accounts.load(), presets=db.list_presets(), msg=msg)


@app.post("/settings", dependencies=A)
async def settings_save(request: Request):
    settings.save(dict(await request.form()))
    return back("/settings?msg=Сохранено")


@app.post("/settings/test-telegram", dependencies=A)
def settings_test_tg():
    notify.send("✅ AutoClips на связи! Сюда будут приходить клипы и уведомления.")
    return back("/settings?msg=Тестовое сообщение отправлено (если токен и chat id верны)")


def _redirect_uri(request: Request, platform: str) -> str:
    base = config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    return f"{base}/auth/{platform}/callback"


@app.get("/auth/{platform}", dependencies=A)
def connect(platform: str, request: Request):
    if platform not in PLATFORMS:
        raise HTTPException(404)
    state = secrets.token_urlsafe(16)
    _oauth_states[state] = time.time()
    return RedirectResponse(PLATFORMS[platform].auth_url(_redirect_uri(request, platform), state))


@app.get("/auth/{platform}/callback")
def callback(platform: str, request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code:
        raise HTTPException(400, f"Авторизация отменена: {error}")
    if _oauth_states.pop(state, 0) < time.time() - 900:
        raise HTTPException(400, "Неверный state, попробуйте ещё раз")
    PLATFORMS[platform].exchange_code(code, _redirect_uri(request, platform))
    return back("/settings?msg=Аккаунт подключён")


@app.post("/auth/{platform}/disconnect", dependencies=A)
def disconnect(platform: str):
    accounts.remove(platform)
    return back("/settings")


if __name__ == "__main__":
    import os
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
