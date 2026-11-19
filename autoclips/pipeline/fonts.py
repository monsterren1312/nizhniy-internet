"""Шрифты: системные + загруженные + установка из Google Fonts в один клик."""
import logging
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import requests

import config

log = logging.getLogger(__name__)
FONTS_DIR = config.DATA_DIR / "fonts"
FONTS_DIR.mkdir(parents=True, exist_ok=True)

# Популярные шрифты с кириллицей, которые хорошо смотрятся в шортсах
SUGGESTED = [
    ("Montserrat", 800, "ExtraBold"), ("Montserrat", 900, "Black"), ("Rubik", 800, "ExtraBold"),
    ("Oswald", 700, "Bold"), ("Russo One", 400, ""), ("Unbounded", 800, "ExtraBold"),
    ("Exo 2", 800, "ExtraBold"), ("Dela Gothic One", 400, ""), ("Rubik Mono One", 400, ""),
    ("Comfortaa", 700, "Bold"), ("Lobster", 400, ""), ("Press Start 2P", 400, ""),
    ("Manrope", 800, "ExtraBold"), ("Roboto Condensed", 800, "ExtraBold"), ("Play", 700, "Bold"),
    ("Neucha", 400, ""), ("Amatic SC", 700, "Bold"), ("Yeseva One", 400, ""), ("Ruslan Display", 400, ""),
    ("PT Sans Narrow", 700, "Bold"),
]
WEIGHT_NAMES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "", 500: "Medium", 600: "SemiBold",
                700: "Bold", 800: "ExtraBold", 900: "Black"}


def _family_of(path: Path) -> str:
    try:
        out = subprocess.run(["fc-scan", "--format", "%{fullname[0]}|%{family[0]}", str(path)],
                             capture_output=True, text=True).stdout
        full, fam = (out.split("|") + [""])[:2]
        return (full or fam).strip()
    except FileNotFoundError:
        return path.stem


@lru_cache(maxsize=1)
def _system_families() -> tuple[str, ...]:
    try:
        out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return ()
    fams = {f.split(",")[0].strip() for f in out.splitlines() if f.strip()}
    return tuple(sorted(fams))


def installed() -> list[dict]:
    res = [{"name": _family_of(p), "file": p.name, "custom": True}
           for p in sorted(FONTS_DIR.glob("*")) if p.suffix.lower() in (".ttf", ".otf")]
    names = {r["name"] for r in res}
    res += [{"name": f, "file": "", "custom": False} for f in _system_families() if f not in names]
    return res


def names() -> list[str]:
    return [f["name"] for f in installed()]


def save_upload(filename: str, data: bytes) -> str:
    name = re.sub(r"[^\w.\- ]", "_", Path(filename).name)
    if Path(name).suffix.lower() not in (".ttf", ".otf"):
        raise ValueError("Нужен файл .ttf или .otf")
    p = FONTS_DIR / name
    p.write_bytes(data)
    return _family_of(p)


def install_google(family: str, weight: int = 400) -> str:
    """Скачивает шрифт из Google Fonts (ttf), возвращает имя для субтитров. Уже установленный не качает."""
    existing = FONTS_DIR / f"{family.replace(' ', '')}-{weight}.ttf"
    if existing.exists() and existing.stat().st_size > 10000:
        return _family_of(existing)
    url = f"https://fonts.googleapis.com/css2?family={family.replace(' ', '+')}:wght@{weight}"
    # Без браузерного User-Agent Google отдаёт ссылки на .ttf
    css = requests.get(url, headers={"User-Agent": "Wget/1.21"}, timeout=30)
    if css.status_code != 200:
        raise ValueError(f"Шрифт «{family}» ({weight}) не найден в Google Fonts")
    m = re.search(r"url\((https://[^)]+\.ttf)\)", css.text)
    if not m:
        raise ValueError("Google Fonts не вернул TTF")
    data = requests.get(m.group(1), timeout=60).content
    p = FONTS_DIR / f"{family.replace(' ', '')}-{weight}.ttf"
    p.write_bytes(data)
    name = _family_of(p)
    log.info("Установлен шрифт %s → %s", family, name)
    return name


def delete(file: str):
    p = FONTS_DIR / Path(file).name
    if p.exists():
        p.unlink()


def ensure_defaults():
    """При первом запуске ставим Montserrat ExtraBold (шрифт шаблона по умолчанию)."""
    if not list(FONTS_DIR.glob("Montserrat-800.ttf")):
        try:
            install_google("Montserrat", 800)
        except Exception as e:
            log.warning("Не удалось скачать шрифт по умолчанию: %s", e)
