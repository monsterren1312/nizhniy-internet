"""Резервные копии базы: каждый день, хранятся последние BACKUP_KEEP штук.

Копия — zip с базой (пользователи, тарифы, платежи, шаблоны, подключённые соцсети) и секретным ключом сайта.
По желанию копия отправляется письмом на BACKUP_EMAIL — так она хранится не только на сервере.
"""
import logging
import sqlite3
import threading
import time
import zipfile
from pathlib import Path

import config

log = logging.getLogger("backup")
DIR = config.DATA_DIR / "backups"
DIR.mkdir(parents=True, exist_ok=True)


def make() -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    tmp = DIR / f"db-{stamp}.sqlite3"
    src = sqlite3.connect(config.DB_PATH)
    dst = sqlite3.connect(tmp)
    with dst:
        src.backup(dst)          # корректная копия даже во время работы сайта
    dst.close()
    src.close()
    out = DIR / f"autoclips-{stamp}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, "jobs.sqlite3")
        key = config.DATA_DIR / "secret_key"
        if key.exists():
            z.write(key, "secret_key")
    tmp.unlink(missing_ok=True)
    _rotate()
    log.info("Резервная копия: %s (%.1f МБ)", out.name, out.stat().st_size / 1e6)
    if config.BACKUP_EMAIL:
        _mail(out)
    return out


def _rotate():
    files = sorted(DIR.glob("autoclips-*.zip"))
    for f in files[:-max(1, config.BACKUP_KEEP)]:
        f.unlink(missing_ok=True)


def _mail(f: Path):
    import emailer
    if f.stat().st_size > 20 * 1024 * 1024:
        log.warning("Копия больше 20 МБ — по почте не отправляю")
        return
    emailer.send(config.BACKUP_EMAIL, f"{config.SITE_NAME}: резервная копия {f.stem[-15:]}",
                 "Резервная копия базы во вложении. Храни её в надёжном месте.\n"
                 "Восстановление: останови сайт, распакуй jobs.sqlite3 и secret_key в папку data/, запусти сайт.",
                 attachments=[f])


def listing() -> list[dict]:
    return [{"name": f.name, "size": f.stat().st_size, "time": f.stat().st_mtime}
            for f in sorted(DIR.glob("autoclips-*.zip"), reverse=True)]


def path_of(name: str) -> Path | None:
    p = DIR / Path(name).name
    return p if p.exists() and p.name.startswith("autoclips-") and p.suffix == ".zip" else None


def _loop():
    time.sleep(120)
    while True:
        files = sorted(DIR.glob("autoclips-*.zip"))
        last = files[-1].stat().st_mtime if files else 0
        if time.time() - last > config.BACKUP_EVERY_HOURS * 3600:
            try:
                make()
            except Exception:
                log.exception("Резервная копия не создана")
        time.sleep(1800)


def start():
    threading.Thread(target=_loop, daemon=True, name="backup").start()
