"""SQLite: задачи и готовые клипы."""
import json
import sqlite3
import threading
import time

import config

_lock = threading.Lock()


def conn():
    c = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT, source TEXT, options TEXT, status TEXT, progress TEXT,
            error TEXT, created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS clips(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER, path TEXT, thumb TEXT, title TEXT, description TEXT,
            hashtags TEXT, hook TEXT, score INTEGER, start REAL, end_ REAL,
            published TEXT DEFAULT '{}', created REAL);
        """)


def create_job(kind: str, source: str, options: dict) -> int:
    with _lock, conn() as c:
        cur = c.execute(
            "INSERT INTO jobs(kind,source,options,status,progress,created,updated) VALUES(?,?,?,?,?,?,?)",
            (kind, source, json.dumps(options, ensure_ascii=False), "queued", "В очереди", time.time(), time.time()))
        return cur.lastrowid


def update_job(job_id: int, **kw):
    kw["updated"] = time.time()
    cols = ",".join(f"{k}=?" for k in kw)
    with _lock, conn() as c:
        c.execute(f"UPDATE jobs SET {cols} WHERE id=?", (*kw.values(), job_id))


def get_job(job_id: int):
    with conn() as c:
        r = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return _job(r) if r else None


def _job(r):
    d = dict(r)
    d["options"] = json.loads(d["options"] or "{}")
    return d


def list_jobs(limit=50):
    with conn() as c:
        return [_job(r) for r in c.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,))]


def add_clip(job_id: int, **kw) -> int:
    kw["hashtags"] = json.dumps(kw.get("hashtags", []), ensure_ascii=False)
    kw["job_id"], kw["created"] = job_id, time.time()
    cols = ",".join(kw)
    with _lock, conn() as c:
        return c.execute(f"INSERT INTO clips({cols}) VALUES({','.join('?' * len(kw))})",
                         tuple(kw.values())).lastrowid


def _clip(r):
    d = dict(r)
    d["hashtags"] = json.loads(d["hashtags"] or "[]")
    d["published"] = json.loads(d["published"] or "{}")
    return d


def clips_for(job_id: int):
    with conn() as c:
        return [_clip(r) for r in c.execute("SELECT * FROM clips WHERE job_id=? ORDER BY id", (job_id,))]


def get_clip(clip_id: int):
    with conn() as c:
        r = c.execute("SELECT * FROM clips WHERE id=?", (clip_id,)).fetchone()
    return _clip(r) if r else None


def update_clip(clip_id: int, **kw):
    if "published" in kw:
        kw["published"] = json.dumps(kw["published"], ensure_ascii=False)
    if "hashtags" in kw:
        kw["hashtags"] = json.dumps(kw["hashtags"], ensure_ascii=False)
    cols = ",".join(f"{k}=?" for k in kw)
    with _lock, conn() as c:
        c.execute(f"UPDATE clips SET {cols} WHERE id=?", (*kw.values(), clip_id))
