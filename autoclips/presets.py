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
    "effects": {
        "cut_pauses": True,       # вырезать паузы внутри клипа
        "min_pause": 0.6,         # паузы длиннее N сек
        "fillers": True,          # вырезать «эээ», «ммм», «uh»
        "punch_zoom": True,       # наезд камеры на эмоциях
        "zoom_strength": 12,      # сила наезда, %
        "emoji": True,            # цветные эмодзи над субтитрами по ключевым словам
    },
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


# ---------- Готовые стили (галерея «одним кликом») ----------
# fonts: ключ → (семейство Google Fonts, насыщенность); в overrides на место "{ключ}" подставится имя шрифта.
STYLES = {
    "gaming": {
        "title": "🎮 Игровой", "desc": "Слова выпрыгивают, камера следит за лицом, сильный наезд на эмоциях",
        "fonts": {"main": ("Russo One", 400)},
        "css": {"font": "'Russo One'", "color": "#FFFFFF", "hl": "#39FF14", "outline": "#000000"},
        "overrides": {
            "layout": {"mode": "crop", "track": True},
            "subs": {"style": "pop", "font": "{main}", "size": 92, "color": "#FFFFFF", "highlight": "#39FF14",
                     "outline": "#000000", "outline_width": 7, "uppercase": True, "position": 24},
            "hook": {"font": "{main}", "color": "#000000", "bg": "#39FF14"},
            "effects": {"cut_pauses": True, "punch_zoom": True, "zoom_strength": 15, "emoji": True},
            "progress": {"enabled": True, "color": "#39FF14", "height": 10},
        }},
    "mrbeast": {
        "title": "💥 Как у MrBeast", "desc": "Крупные жёлтые слова по 2, толстая обводка, максимум динамики",
        "fonts": {"main": ("Montserrat", 900)},
        "css": {"font": "'Montserrat'", "color": "#FFFFFF", "hl": "#FFE500", "outline": "#000000"},
        "overrides": {
            "layout": {"mode": "crop", "track": True},
            "subs": {"style": "karaoke", "font": "{main}", "size": 104, "words": 2, "color": "#FFFFFF",
                     "highlight": "#FFE500", "outline": "#000000", "outline_width": 9, "shadow": 4,
                     "uppercase": True, "position": 30},
            "hook": {"font": "{main}", "size": 70, "color": "#FFFFFF", "bg": "#E50914"},
            "effects": {"cut_pauses": True, "min_pause": 0.4, "punch_zoom": True, "zoom_strength": 18, "emoji": True},
        }},
    "podcast": {
        "title": "🎙 Подкаст", "desc": "Спокойные фразы на плашке, видео целиком, без лишних эффектов",
        "fonts": {"main": ("Manrope", 800)},
        "css": {"font": "'Manrope'", "color": "#FFFFFF", "hl": "#FFFFFF", "outline": "#111111", "box": True},
        "overrides": {
            "layout": {"mode": "blur"},
            "subs": {"style": "box", "font": "{main}", "size": 70, "color": "#FFFFFF", "outline": "#111111",
                     "uppercase": False, "position": 18},
            "hook": {"font": "{main}", "color": "#111111", "bg": "#FFFFFF"},
            "effects": {"cut_pauses": True, "min_pause": 0.8, "punch_zoom": False, "emoji": False},
        }},
    "minimal": {
        "title": "🤍 Минимализм", "desc": "Тонкий аккуратный текст, без заголовка и эмодзи",
        "fonts": {"main": ("Montserrat", 600)},
        "css": {"font": "'Montserrat'", "color": "#FFFFFF", "hl": "#FFFFFF", "outline": "#000000", "thin": True},
        "overrides": {
            "layout": {"mode": "blur"},
            "subs": {"style": "phrase", "font": "{main}", "size": 76, "color": "#FFFFFF", "outline": "#000000",
                     "outline_width": 2, "shadow": 1, "uppercase": False, "position": 15},
            "hook": {"enabled": False},
            "effects": {"cut_pauses": True, "punch_zoom": False, "emoji": False},
        }},
    "neon": {
        "title": "💜 Неон", "desc": "Розово-фиолетовая подсветка, выпрыгивающие слова, прогресс-бар",
        "fonts": {"main": ("Unbounded", 800)},
        "css": {"font": "'Unbounded'", "color": "#FFFFFF", "hl": "#FF3CAC", "outline": "#2B00FF"},
        "overrides": {
            "layout": {"mode": "blur"},
            "subs": {"style": "karaoke", "font": "{main}", "size": 78, "words": 3, "color": "#FFFFFF",
                     "highlight": "#FF3CAC", "outline": "#2B00FF", "outline_width": 6, "uppercase": True},
            "hook": {"font": "{main}", "color": "#FFFFFF", "bg": "#7B2FF7"},
            "effects": {"cut_pauses": True, "punch_zoom": True, "zoom_strength": 10, "emoji": True},
            "progress": {"enabled": True, "color": "#FF3CAC", "height": 8},
        }},
}


def from_style(key: str, font_names: dict[str, str]) -> dict:
    """Шаблон из готового стиля. font_names: ключ шрифта → установленное имя."""
    st = STYLES[key]

    def sub(v):
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        if isinstance(v, str) and v.startswith("{") and v.endswith("}"):
            return font_names.get(v[1:-1], DEFAULT["subs"]["font"])
        return v
    p = full(sub(st["overrides"]))
    p["name"] = st["title"].split(" ", 1)[1]
    return p
