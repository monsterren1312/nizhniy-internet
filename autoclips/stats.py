"""Статистика просмотров опубликованных клипов (YouTube, TikTok, Instagram)."""
import logging
import threading
import time

import requests

import config
import db
from publishers import accounts, instagram, tiktok, youtube

log = logging.getLogger("stats")


def _yt(uid, ids: dict[int, str]):
    token = youtube._access_token(uid)
    vid_to_clip = {v: c for c, v in ids.items()}
    keys = list(vid_to_clip)
    for i in range(0, len(keys), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=30,
                         params={"part": "statistics", "id": ",".join(keys[i:i + 50])},
                         headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        for it in r.json().get("items", []):
            st = it.get("statistics", {})
            db.save_stats(vid_to_clip[it["id"]], "youtube", views=int(st.get("viewCount", 0)),
                          likes=int(st.get("likeCount", 0)), comments=int(st.get("commentCount", 0)))


def _tt(uid, ids: dict[int, str]):
    token = tiktok._access_token(uid)
    vid_to_clip = {v: c for c, v in ids.items()}
    keys = list(vid_to_clip)
    for i in range(0, len(keys), 20):
        r = requests.post("https://open.tiktokapis.com/v2/video/query/", timeout=30,
                          params={"fields": "id,view_count,like_count,comment_count,share_count"},
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                          json={"filters": {"video_ids": keys[i:i + 20]}})
        r.raise_for_status()
        for v in (r.json().get("data") or {}).get("videos", []):
            db.save_stats(vid_to_clip[str(v["id"])], "tiktok", views=v.get("view_count", 0),
                          likes=v.get("like_count", 0), comments=v.get("comment_count", 0),
                          shares=v.get("share_count", 0))


def _ig(uid, ids: dict[int, str]):
    tok = accounts.get(uid, "instagram").get("access_token")
    for cid, mid in ids.items():
        r = requests.get(f"{instagram.GRAPH}/{mid}", timeout=30,
                         params={"fields": "like_count,comments_count", "access_token": tok})
        if not r.ok:
            continue
        d = r.json()
        views = 0
        ins = requests.get(f"{instagram.GRAPH}/{mid}/insights", timeout=30,
                           params={"metric": "views,shares", "access_token": tok})
        shares = 0
        if ins.ok:
            for m in ins.json().get("data", []):
                val = (m.get("values") or [{}])[0].get("value", 0)
                if m.get("name") == "views":
                    views = val
                elif m.get("name") == "shares":
                    shares = val
        db.save_stats(cid, "instagram", views=views, likes=d.get("like_count", 0),
                      comments=d.get("comments_count", 0), shares=shares)


FETCH = {"youtube": _yt, "tiktok": _tt, "instagram": _ig}


def refresh(uid: int | None = None):
    """Обновить статистику клипов, опубликованных за последние 60 дней."""
    by_user: dict[int, dict[str, dict[int, str]]] = {}
    for c in db.published_clips(uid, time.time() - 60 * 86400):
        for plat, pid in (c.get("post_ids") or {}).items():
            by_user.setdefault(c["user_id"], {}).setdefault(plat, {})[c["id"]] = str(pid)
    for u, plats in by_user.items():
        for plat, ids in plats.items():
            try:
                FETCH[plat](u, ids)
            except Exception as e:
                log.info("Статистика %s для пользователя %s: %s", plat, u, e)


def _loop():
    while True:
        time.sleep(300)
        try:
            refresh()
        except Exception:
            log.exception("stats refresh")
        time.sleep(max(1, config.STATS_REFRESH_HOURS) * 3600)


def start():
    threading.Thread(target=_loop, daemon=True, name="stats").start()
