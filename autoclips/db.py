"""SQLite: пользователи, задачи, клипы, шаблоны, аккаунты соцсетей, автопилот, очередь публикаций.

Все данные привязаны к user_id — пользователи видят только своё.
"""
import json
import sqlite3
import threading
import time

import config

_lock = threading.RLock()
_JSON = {"options", "hashtags", "published", "data", "seen", "meta", "post_ids"}


def conn():
    c = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE, name TEXT, pw_hash TEXT,
            is_admin INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0, minutes_limit INTEGER,
            eleven_key TEXT DEFAULT '', created REAL, last_login REAL);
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
        CREATE TABLE IF NOT EXISTS accounts(
            user_id INTEGER, platform TEXT, data TEXT, updated REAL, PRIMARY KEY(user_id, platform));
        CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, plan TEXT, months INTEGER,
            amount REAL, currency TEXT, invoice TEXT, link TEXT, status TEXT DEFAULT 'created',
            created REAL, paid_at REAL);
        """)

        def add_col(table, col, decl):
            if col not in {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        add_col("clips", "status", "TEXT DEFAULT 'ready'")
        add_col("jobs", "watcher_id", "INTEGER")
        add_col("jobs", "minutes", "REAL DEFAULT 0")
        for t in ("jobs", "presets", "watchers"):
            add_col(t, "user_id", "INTEGER")
        add_col("users", "plan", "TEXT DEFAULT 'free'")
        add_col("users", "plan_until", "REAL DEFAULT 0")
        for col, decl in [("ref_code", "TEXT"), ("referred_by", "INTEGER"), ("ref_rewarded", "INTEGER DEFAULT 0"),
                          ("signup_ip", "TEXT DEFAULT ''"), ("notify_email", "INTEGER DEFAULT 1")]:
            add_col("users", col, decl)
        for col, decl in [("pct", "REAL DEFAULT 0"), ("eta", "REAL DEFAULT 0"), ("started", "REAL DEFAULT 0")]:
            add_col("jobs", col, decl)
        for col, decl in [("meta", "TEXT DEFAULT '{}'"), ("cover", "TEXT DEFAULT ''"),
                          ("post_ids", "TEXT DEFAULT '{}'")]:
            add_col("clips", col, decl)
        c.execute("""CREATE TABLE IF NOT EXISTS stats(
            clip_id INTEGER, platform TEXT, views INTEGER DEFAULT 0, likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0, shares INTEGER DEFAULT 0, updated REAL,
            PRIMARY KEY(clip_id, platform))""")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_ref ON users(ref_code)")
        c.execute("CREATE INDEX IF NOT EXISTS jobs_user ON jobs(user_id, id)")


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


def _exec(sql: str, *args):
    with _lock, conn() as c:
        c.execute(sql, args)


# ---- users ----
def create_user(email, name, pw_hash, is_admin=False) -> int:
    uid = _insert("users", email=email.lower(), name=name, pw_hash=pw_hash, is_admin=int(is_admin),
                  created=time.time())
    if is_admin:  # данные со старой однопользовательской версии — первому админу
        for t in ("jobs", "presets", "watchers"):
            _exec(f"UPDATE {t} SET user_id=? WHERE user_id IS NULL", uid)
    return uid


def get_user(uid):
    return _get("users", uid) if uid else None


def user_by_email(email):
    r = _query("SELECT * FROM users WHERE email=?", email.lower())
    return r[0] if r else None


def update_user(uid, **kw):
    _update("users", uid, **kw)


def count_users() -> int:
    return _query("SELECT COUNT(*) AS n FROM users")[0]["n"]


def list_users():
    day = time.time() - 86400
    return _query("""SELECT u.*,
        (SELECT COALESCE(SUM(minutes),0) FROM jobs j WHERE j.user_id=u.id AND j.created>?) AS minutes_today,
        (SELECT COALESCE(SUM(minutes),0) FROM jobs j WHERE j.user_id=u.id) AS minutes_total,
        (SELECT COUNT(*) FROM jobs j WHERE j.user_id=u.id) AS jobs_total
        FROM users u ORDER BY u.id DESC""", day)


def minutes_today(uid) -> float:
    return _query("SELECT COALESCE(SUM(minutes),0) AS m FROM jobs WHERE user_id=? AND created>?",
                  uid, time.time() - 86400)[0]["m"]


def active_jobs(uid) -> int:
    return _query("SELECT COUNT(*) AS n FROM jobs WHERE user_id=? AND status IN ('queued','running')", uid)[0]["n"]


# ---- accounts (OAuth-токены соцсетей) ----
def get_account(uid, platform) -> dict:
    r = _query("SELECT data FROM accounts WHERE user_id=? AND platform=?", uid, platform)
    return r[0]["data"] if r else {}


def save_account(uid, platform, data: dict):
    cur = get_account(uid, platform)
    with _lock, conn() as c:
        c.execute("INSERT OR REPLACE INTO accounts(user_id,platform,data,updated) VALUES(?,?,?,?)",
                  (uid, platform, json.dumps({**cur, **data}, ensure_ascii=False), time.time()))


def remove_account(uid, platform):
    _exec("DELETE FROM accounts WHERE user_id=? AND platform=?", uid, platform)


# ---- jobs ----
def create_job(user_id, kind, source, options, watcher_id=None) -> int:
    return _insert("jobs", user_id=user_id, kind=kind, source=source, options=options, status="queued",
                   progress="В очереди", created=time.time(), updated=time.time(), watcher_id=watcher_id)


def update_job(job_id, **kw):
    _update("jobs", job_id, updated=time.time(), **kw)


def get_job(job_id):
    return _get("jobs", job_id)


def list_jobs(user_id=None, limit=50):
    if user_id is None:
        return _query("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", limit)
    return _query("SELECT * FROM jobs WHERE user_id=? ORDER BY id DESC LIMIT ?", user_id, limit)


# ---- clips ----
def add_clip(job_id, **kw) -> int:
    return _insert("clips", job_id=job_id, created=time.time(), **kw)


def clips_for(job_id):
    return _query("SELECT * FROM clips WHERE job_id=? ORDER BY score DESC, id", job_id)


def get_clip(clip_id):
    return _get("clips", clip_id)


def clip_owner(clip_id):
    r = _query("SELECT j.user_id FROM clips c JOIN jobs j ON j.id=c.job_id WHERE c.id=?", clip_id)
    return r[0]["user_id"] if r else None


def update_clip(clip_id, **kw):
    _update("clips", clip_id, **kw)


def old_clips(before: float):
    return _query("SELECT * FROM clips WHERE created<? AND path!=''", before)


# ---- presets ----
def list_presets(user_id):
    return _query("SELECT * FROM presets WHERE user_id=? ORDER BY id", user_id)


def get_preset(pid, user_id):
    r = _query("SELECT * FROM presets WHERE id=? AND user_id=?", pid, user_id)
    return r[0] if r else None


def save_preset(user_id, pid, data: dict) -> int:
    if pid and get_preset(pid, user_id):
        _update("presets", pid, name=data["name"], data=data, updated=time.time())
        return pid
    return _insert("presets", user_id=user_id, name=data["name"], data=data, updated=time.time())


def delete_preset(pid, user_id):
    _exec("DELETE FROM presets WHERE id=? AND user_id=?", pid, user_id)


# ---- watchers ----
def list_watchers(user_id=None):
    if user_id is None:
        return _query("SELECT * FROM watchers ORDER BY id")
    return _query("SELECT * FROM watchers WHERE user_id=? ORDER BY id", user_id)


def get_watcher(wid, user_id=None):
    w = _get("watchers", wid)
    return w if w and (user_id is None or w["user_id"] == user_id) else None


def add_watcher(**kw) -> int:
    return _insert("watchers", created=time.time(), **kw)


def update_watcher(wid, **kw):
    _update("watchers", wid, **kw)


def delete_watcher(wid, user_id):
    _exec("DELETE FROM watchers WHERE id=? AND user_id=?", wid, user_id)


# ---- posts (очередь публикаций) ----
def add_post(clip_id, platform, run_at) -> int:
    return _insert("posts", clip_id=clip_id, platform=platform, run_at=run_at, created=time.time())


def update_post(post_id, **kw):
    _update("posts", post_id, **kw)


def get_post(post_id):
    return _get("posts", post_id)


def due_posts():
    return _query("SELECT * FROM posts WHERE status='pending' AND run_at<=? ORDER BY run_at", time.time())


def list_posts(user_id, limit=100):
    return _query("""SELECT p.*, c.title, c.thumb FROM posts p JOIN clips c ON c.id=p.clip_id
                     JOIN jobs j ON j.id=c.job_id WHERE j.user_id=?
                     ORDER BY CASE p.status WHEN 'pending' THEN 0 ELSE 1 END, p.run_at DESC LIMIT ?""",
                  user_id, limit)


def post_owner(post_id):
    r = _query("""SELECT j.user_id FROM posts p JOIN clips c ON c.id=p.clip_id JOIN jobs j ON j.id=c.job_id
                  WHERE p.id=?""", post_id)
    return r[0]["user_id"] if r else None


def _user_posts_sql(extra: str) -> str:
    return ("SELECT {sel} FROM posts p JOIN clips c ON c.id=p.clip_id JOIN jobs j ON j.id=c.job_id "
            f"WHERE j.user_id=? AND p.platform=? AND p.status IN ('pending','done') {extra}")


def last_post_time(user_id, platform) -> float:
    r = _query(_user_posts_sql("").format(sel="MAX(p.run_at) AS t"), user_id, platform)
    return (r[0]["t"] if r and r[0]["t"] else 0) or 0


def posts_on_day(user_id, platform, day_start, day_end) -> int:
    return _query(_user_posts_sql("AND p.run_at>=? AND p.run_at<?").format(sel="COUNT(*) AS n"),
                  user_id, platform, day_start, day_end)[0]["n"]


def delete_post(post_id):
    _exec("DELETE FROM posts WHERE id=? AND status!='done'", post_id)


# ---- payments ----
def add_payment(**kw) -> int:
    return _insert("payments", created=time.time(), **kw)


def update_payment(pid, **kw):
    _update("payments", pid, **kw)


def get_payment(pid):
    return _get("payments", pid)


def payment_by_invoice(invoice):
    r = _query("SELECT * FROM payments WHERE invoice=?", invoice)
    return r[0] if r else None


def list_payments(user_id=None, limit=100):
    if user_id is None:
        return _query("""SELECT p.*, u.email FROM payments p LEFT JOIN users u ON u.id=p.user_id
                         ORDER BY p.id DESC LIMIT ?""", limit)
    return _query("SELECT * FROM payments WHERE user_id=? ORDER BY id DESC LIMIT ?", user_id, limit)


def pending_payments(since: float):
    return _query("SELECT * FROM payments WHERE status='created' AND invoice!='' AND created>?", since)


def revenue():
    return _query("""SELECT currency, SUM(amount) AS total, COUNT(*) AS n FROM payments
                     WHERE status='paid' GROUP BY currency""")


# ---- рефералы ----
def user_by_ref(code):
    r = _query("SELECT * FROM users WHERE ref_code=?", code)
    return r[0] if r else None


def referrals(uid):
    return _query("SELECT id, email, name, created, ref_rewarded FROM users WHERE referred_by=? ORDER BY id DESC", uid)


def rewards_count(uid) -> int:
    return _query("SELECT COUNT(*) AS n FROM users WHERE referred_by=? AND ref_rewarded=1", uid)[0]["n"]


def jobs_done(uid) -> int:
    return _query("SELECT COUNT(*) AS n FROM jobs WHERE user_id=? AND status='done'", uid)[0]["n"]


# ---- статистика просмотров ----
def save_stats(clip_id, platform, **kw):
    with _lock, conn() as c:
        c.execute("""INSERT OR REPLACE INTO stats(clip_id,platform,views,likes,comments,shares,updated)
                     VALUES(?,?,?,?,?,?,?)""", (clip_id, platform, kw.get("views", 0), kw.get("likes", 0),
                                               kw.get("comments", 0), kw.get("shares", 0), time.time()))


def published_clips(uid=None, since: float = 0):
    sql = """SELECT c.*, j.user_id FROM clips c JOIN jobs j ON j.id=c.job_id
             WHERE c.post_ids!='{}' AND c.post_ids IS NOT NULL AND c.created>?"""
    args = [since]
    if uid is not None:
        sql += " AND j.user_id=?"
        args.append(uid)
    return _query(sql + " ORDER BY c.id DESC", *args)


def stats_for_user(uid):
    return _query("""SELECT s.*, c.title, c.thumb, c.id AS cid FROM stats s JOIN clips c ON c.id=s.clip_id
                     JOIN jobs j ON j.id=c.job_id WHERE j.user_id=? ORDER BY s.views DESC""", uid)
