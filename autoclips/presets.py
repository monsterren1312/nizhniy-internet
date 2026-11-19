"""Шаблоны оформления и публикации. Хранятся в SQLite как JSON поверх DEFAULT."""
import copy
import json

DEFAULT = {
    "name": "Новый шаблон",
    "clips": {"count": 5, "min_sec": 15, "max_sec": 60, "min_score": 0, "context": ""},
    "layout": {
        "mode": "blur",           # blur | crop | split | original
        "fx": 0, "fy": 0, "fw": 30, "fh": 35,   # прямоугольник вебки в % от кадра (для split)
        "top_pct": 38,            # доля экрана под вебку (split)
        "zoom": 100,              # приближение основного видео, %
        "track": True,            # «обрезка по центру»: камера следит за лицом/действием
    },
    "subs": {
        "enabled": True,
        "lang": "orig",           # orig | translate
        "style": "karaoke",       # karaoke | pop | word | phrase | box
        "font": "Montserrat ExtraBold",
        "size": 86, "words": 3, "uppercase": True,
        "color": "#FFFFFF", "highlight": "#FFE500", "outline": "#000000", "outline_width": 6,
        "shadow": 3, "position": 22,
    },
    "hook": {
        "enabled": True, "font": "Montserrat ExtraBold", "size": 64, "duration": 6,
        "color": "#000000", "bg": "#FFFFFF", "position": 9,
    },
    "banners": [
        {"file": "", "pos": "top-right", "size": 22, "margin": 3, "opacity": 100, "start": 0, "end": 0},
        {"file": "", "pos": "bottom", "size": 60, "margin": 6, "opacity": 100, "start": 0, "end": 0},
        {"file": "", "pos": "center", "size": 50, "margin": 0, "opacity": 100, "start": 0, "end": 0},
    ],
    "texts": [
        {"text": "", "pos": "bottom", "font": "Montserrat ExtraBold", "size": 42, "color": "#FFFFFF",
         "bg": "#9147FF", "margin": 5, "start": 0, "end": 0},
        {"text": "", "pos": "top", "font": "Montserrat ExtraBold", "size": 42, "color": "#FFFFFF",
         "bg": "#000000", "margin": 3, "start": 0, "end": 0},
    ],
    "progress": {"enabled": False, "color": "#FFE500", "height": 10},
    "music": {"file": "", "volume": 12, "duck": True},
    "voice": {
        "enabled": False, "provider": "edge", "voice": "ru-RU-DmitryNeural",
        "rate": 0, "pitch": 0, "original_volume": 15, "eleven_voice_id": "",
    },
    "translate": {"target": "ru"},
    "publish": {
        "mode": "review",         # review | instant | queue
        "platforms": [],
        "interval_min": 120, "hours_from": 10, "hours_to": 23, "daily_limit": 6,
        "caption_suffix": "", "extra_hashtags": [],
    },
}

LANGS = {"ru": "русский", "uk": "украинский", "en": "английский", "kk": "казахский",
         "es": "испанский", "de": "немецкий", "fr": "французский", "pt": "португальский"}


def merge(base, over):
    """Глубокое слияние: в результате всегда есть все ключи DEFAULT."""
    if isinstance(base, dict) and isinstance(over, dict):
        out = {k: merge(v, over.get(k, v)) if k in over else copy.deepcopy(v) for k, v in base.items()}
        return out
    if isinstance(base, list) and base and isinstance(base[0], dict) and isinstance(over, list):
        n = max(len(base), len(over))
        return [merge(base[min(i, len(base) - 1)], over[i] if i < len(over) else base[i]) for i in range(n)]
    return copy.deepcopy(over)


def full(data: dict | None) -> dict:
    return merge(DEFAULT, data or {})


def _coerce(proto, raw: str):
    if isinstance(proto, bool):
        return raw not in ("", "0", "false", "off", None)
    if isinstance(proto, int):
        try:
            return int(float(raw))
        except (TypeError, ValueError):
            return proto
    if isinstance(proto, float):
        try:
            return float(raw)
        except (TypeError, ValueError):
            return proto
    return raw


def from_form(form) -> dict:
    """Форма с полями вида subs.size, banners.0.file → словарь шаблона."""
    out = copy.deepcopy(DEFAULT)

    def walk(node, prefix):
        if isinstance(node, dict):
            for k, v in node.items():
                path = f"{prefix}.{k}" if prefix else k
                if isinstance(v, (dict, list)) and not (isinstance(v, list) and (not v or not isinstance(v[0], dict))):
                    walk(v, path)
                elif isinstance(v, list):  # список строк
                    vals = form.getlist(path)
                    if len(vals) == 1:
                        vals = [x.strip().lstrip("#") for x in vals[0].replace(",", " ").split() if x.strip()]
                    node[k] = [x for x in vals if x]
                elif isinstance(v, bool):
                    node[k] = path in form and _coerce(v, form.get(path))
                elif path in form:
                    node[k] = _coerce(v, form.get(path))
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{prefix}.{i}")

    walk(out, "")
    out["name"] = (form.get("name") or "Шаблон").strip()
    return out


def dumps(p: dict) -> str:
    return json.dumps(p, ensure_ascii=False)
