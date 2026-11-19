"""SQLite: задачи, клипы, шаблоны, автопилот (наблюдатели) и очередь публикаций."""
import json
import sqlite3
import threading
import time

import config

_lock = threading.RLock()
_JSON = {"options", "hashtags", "published", "data", "seen"}


def conn():
    c = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30)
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
        CREATE TABLE IF NOT EXISTS presets(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, data TEXT, updated REAL);
        CREATE TABLE IF NOT EXISTS watchers(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, url TEXT,
            mode TEXT, action TEXT, preset_id INTEGER, enabled INTEGER DEFAULT 1,
            seen TEXT DEFAULT '[]', last_check REAL DEFAULT 0, last_status TEXT DEFAULT '',
            active_job_id INTEGER, created REAL);
        CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, clip_id INTEGER, platform TEXT,
            run_at REAL, status TEXT DEFAULT 'pending', result TEXT DEFAULT '',
            attempts INTEGER DEFAULT 0, created REAL);
        """)
        cols = {r["name"] for r in c.execute("PRAGMA table_info(clips)")}
        if "status" not in cols:
            c.execute("ALTER TABLE clips ADD COLUMN status TEXT DEFAULT 'ready'")
        jcols = {r["name"] for r in c.execute("PRAGMA table_info(jobs)")}
        if "watcher_id" not in jcols:
            c.execute("ALTER TABLE jobs ADD COLUMN watcher_id INTEGER")
        if not c.execute("SELECT 1 FROM presets LIMIT 1").fetchone():
            import presets
            p = presets.full({"name": "Стандарт"})
            c.execute("INSERT INTO presets(name,data,updated) VALUES(?,?,?)", (p["name"], presets.dumps(p), time.time()))


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for k in _JSON & d.keys():
        d[k] = json.loads(d[k] or ("[]" if k in ("hashtags", "seen") else "{}"))
    return d


def _enc(kw: dict) -> dict:
    return {k: (json.dumps(v, ensure_ascii=False) if k in _JSON else v) for k, v in kw.items()}


def _insert(table: str, **kw) -> int:
    kw = _enc(kw)
    with _lock, conn() as c:
        return c.execute(f"INSERT INTO {table}({','.join(kw)}) VALUES({','.join('?' * len(kw))})",
                         tuple(kw.values())).lastrowid


def _update(table: str, id_: int, **kw):
    kw = _enc(kw)
    with _lock, conn() as c:
        c.execute(f"UPDATE {table} SET {','.join(f'{k}=?' for k in kw)} WHERE id=?", (*kw.values(), id_))


def _get(table: str, id_: int):
    with conn() as c:
        return _row(c.execute(f"SELECT * FROM {table} WHERE id=?", (id_,)).fetchone())


def _query(sql: str, *args):
    with conn() as c:
        return [_row(r) for r in c.execute(sql, args)]


# ---- jobs ----
def create_job(kind, source, options, watcher_id=None) -> int:
    return _insert("jobs", kind=kind, source=source, options=options, status="queued", progress="В очереди",
                   created=time.time(), updated=time.time(), watcher_id=watcher_id)


def update_job(job_id, **kw):
    _update("jobs", job_id, updated=time.time(), **kw)


def get_job(job_id):
    return _get("jobs", job_id)


def list_jobs(limit=50):
    return _query("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", limit)


# ---- clips ----
def add_clip(job_id, **kw) -> int:
    return _insert("clips", job_id=job_id, created=time.time(), **kw)


def clips_for(job_id):
    return _query("SELECT * FROM clips WHERE job_id=? ORDER BY score DESC, id", job_id)


def get_clip(clip_id):
    return _get("clips", clip_id)


def update_clip(clip_id, **kw):
    _update("clips", clip_id, **kw)


# ---- presets ----
def list_presets():
    return _query("SELECT * FROM presets ORDER BY id")


def get_preset(pid):
    return _get("presets", pid)


def save_preset(pid, data: dict) -> int:
    if pid:
        _update("presets", pid, name=data["name"], data=data, updated=time.time())
        return pid
    return _insert("presets", name=data["name"], data=data, updated=time.time())


def delete_preset(pid):
    with _lock, conn() as c:
        c.execute("DELETE FROM presets WHERE id=?", (pid,))


# ---- watchers ----
def list_watchers():
    return _query("SELECT * FROM watchers ORDER BY id")


def get_watcher(wid):
    return _get("watchers", wid)


def add_watcher(**kw) -> int:
    return _insert("watchers", created=time.time(), **kw)


def update_watcher(wid, **kw):
    _update("watchers", wid, **kw)


def delete_watcher(wid):
    with _lock, conn() as c:
        c.execute("DELETE FROM watchers WHERE id=?", (wid,))


# ---- posts (очередь публикаций) ----
def add_post(clip_id, platform, run_at) -> int:
    return _insert("posts", clip_id=clip_id, platform=platform, run_at=run_at, created=time.time())


def update_post(post_id, **kw):
    _update("posts", post_id, **kw)


def due_posts():
    return _query("SELECT * FROM posts WHERE status='pending' AND run_at<=? ORDER BY run_at", time.time())


def list_posts(limit=100):
    return _query("""SELECT p.*, c.title, c.thumb FROM posts p LEFT JOIN clips c ON c.id=p.clip_id
                     ORDER BY CASE p.status WHEN 'pending' THEN 0 ELSE 1 END, p.run_at DESC LIMIT ?""", limit)


def last_post_time(platform) -> float:
    r = _query("SELECT MAX(run_at) AS t FROM posts WHERE platform=? AND status IN ('pending','done')", platform)
    return (r[0]["t"] if r and r[0]["t"] else 0) or 0


def posts_on_day(platform, day_start, day_end) -> int:
    r = _query("SELECT COUNT(*) AS n FROM posts WHERE platform=? AND status IN ('pending','done') "
               "AND run_at>=? AND run_at<?", platform, day_start, day_end)
    return r[0]["n"]


def delete_post(post_id):
    with _lock, conn() as c:
        c.execute("DELETE FROM posts WHERE id=? AND status!='done'", (post_id,))
