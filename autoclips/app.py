"""Веб-панель AutoClips: python app.py → http://localhost:8000"""
import logging
import secrets
import shutil
import time
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

import config
import db
import jobs
from publishers import PLATFORMS, accounts

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

app = FastAPI(title="AutoClips")
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))
security = HTTPBasic(auto_error=False)
_oauth_states: dict[str, float] = {}


def auth(creds: HTTPBasicCredentials | None = Depends(security)):
    if not config.PANEL_PASSWORD:
        return
    if not creds or not secrets.compare_digest(creds.password, config.PANEL_PASSWORD):
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})


@app.on_event("startup")
def _startup():
    jobs.start_workers(1)


def _opts(autopublish: list[str], **kw) -> dict:
    return {"autopublish": [p for p in autopublish if p in PLATFORMS], **kw}


async def _save_upload(f: UploadFile) -> str:
    d = config.DATA_DIR / "uploads" / f"{int(time.time())}_{secrets.token_hex(4)}"
    d.mkdir(parents=True, exist_ok=True)
    path = d / Path(f.filename or "video.mp4").name
    with open(path, "wb") as out:
        shutil.copyfileobj(f.file, out)
    return f"file:{path}"


@app.get("/", response_class=HTMLResponse, dependencies=[Depends(auth)])
def index(request: Request):
    js = db.list_jobs()
    for j in js:
        j["clips"] = db.clips_for(j["id"])
    return templates.TemplateResponse(request, "index.html", {
        "jobs": js, "connected": accounts.connected(), "accounts": accounts.load(),
    })


@app.post("/jobs/clips", dependencies=[Depends(auth)])
async def new_clips(url: str = Form(""), file: UploadFile | None = File(None), count: int = Form(5),
                    min_sec: int = Form(15), max_sec: int = Form(60), layout: str = Form("blur"),
                    subs_lang: str = Form("orig"), voiceover: bool = Form(False), context: str = Form(""),
                    autopublish: list[str] = Form([])):
    source = await _save_upload(file) if file and file.filename else url.strip()
    if not source:
        raise HTTPException(400, "Нужна ссылка или файл")
    jobs.submit("clips", source, _opts(autopublish, count=count, min_sec=min_sec, max_sec=max_sec,
                                       layout=layout, subs_lang=subs_lang, voiceover=voiceover,
                                       context=context))
    return RedirectResponse("/", status_code=303)


@app.post("/jobs/translate", dependencies=[Depends(auth)])
async def new_translate(url: str = Form(""), file: UploadFile | None = File(None),
                        format: str = Form("vertical"), voiceover: bool = Form(False), subs: bool = Form(False),
                        autopublish: list[str] = Form([])):
    source = await _save_upload(file) if file and file.filename else url.strip()
    if not source:
        raise HTTPException(400, "Нужна ссылка или файл")
    if not voiceover and not subs:
        voiceover = subs = True
    jobs.submit("translate", source, _opts(autopublish, format=format, voiceover=voiceover, subs=subs))
    return RedirectResponse("/", status_code=303)


@app.post("/jobs/{job_id}/stop", dependencies=[Depends(auth)])
def stop_job(job_id: int):
    jobs.stop(job_id)
    return RedirectResponse("/", status_code=303)


@app.get("/clips/{clip_id}/video", dependencies=[Depends(auth)])
def clip_video(clip_id: int):
    c = db.get_clip(clip_id) or {}
    if not c or not Path(c["path"]).exists():
        raise HTTPException(404)
    return FileResponse(c["path"], media_type="video/mp4", filename=Path(c["path"]).name)


@app.get("/clips/{clip_id}/thumb", dependencies=[Depends(auth)])
def clip_thumb(clip_id: int):
    c = db.get_clip(clip_id) or {}
    if not c or not Path(c["thumb"]).exists():
        raise HTTPException(404)
    return FileResponse(c["thumb"], media_type="image/jpeg")


@app.post("/clips/{clip_id}/edit", dependencies=[Depends(auth)])
def edit_clip(clip_id: int, title: str = Form(...), description: str = Form(""), hashtags: str = Form("")):
    tags = [t.strip().lstrip("#") for t in hashtags.replace(",", " ").split() if t.strip()]
    db.update_clip(clip_id, title=title, description=description, hashtags=tags)
    return RedirectResponse("/", status_code=303)


@app.post("/clips/{clip_id}/publish", dependencies=[Depends(auth)])
def publish(clip_id: int, platforms: list[str] = Form([])):
    jobs.publish_clip(clip_id, platforms)
    return RedirectResponse("/", status_code=303)


# ---------- подключение аккаунтов (OAuth) ----------

def _redirect_uri(request: Request, platform: str) -> str:
    base = config.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    return f"{base}/auth/{platform}/callback"


@app.get("/auth/{platform}", dependencies=[Depends(auth)])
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
    return RedirectResponse("/", status_code=303)


@app.post("/auth/{platform}/disconnect", dependencies=[Depends(auth)])
def disconnect(platform: str):
    accounts.remove(platform)
    return RedirectResponse("/", status_code=303)


if __name__ == "__main__":
    import os
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
