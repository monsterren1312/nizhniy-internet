"""ASS-субтитры по шаблону: стили karaoke/pop/word/phrase/box, хук сверху, текстовые плашки."""
from pathlib import Path


def _ts(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(s: str) -> str:
    from .effects import strip_emoji
    s = strip_emoji(s)
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def color(hex_: str, alpha: int = 0) -> str:
    """#RRGGBB → &HAABBGGRR"""
    h = (hex_ or "#FFFFFF").lstrip("#").ljust(6, "F")[:6]
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


ALIGN = {"top-left": 7, "top": 8, "top-right": 9, "left": 4, "center": 5, "right": 6,
         "bottom-left": 1, "bottom": 2, "bottom-right": 3}

STYLE_FMT = ("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
             "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
             "Alignment, MarginL, MarginR, MarginV, Encoding")


def _style(name, font, size, primary, secondary, outline, back, border_style, outline_w, shadow, align, mv,
           ml=60, mr=60):
    return (f"Style: {name},{font},{size},{primary},{secondary},{outline},{back},0,0,0,0,100,100,0,0,"
            f"{border_style},{outline_w},{shadow},{align},{ml},{mr},{mv},1")


def _groups(segments, n):
    for s in segments:
        words = s.get("words") or []
        if not words:
            yield s["start"], s["end"], [(s["start"], s["end"], s["text"])]
            continue
        for i in range(0, len(words), n):
            g = words[i:i + n]
            yield g[0]["start"], g[-1]["end"], [(w["start"], w["end"], w["word"]) for w in g]


def build_ass(path: Path, segments: list[dict], duration: float, preset: dict, hook: str = "",
              w: int = 1080, h: int = 1920, has_word_timing: bool = True) -> Path:
    k = (min(w, h) / 1080) * (1.0 if h > w else 0.75)   # масштаб размеров для горизонтального видео
    S, HK = preset["subs"], preset["hook"]
    style = S["style"] if has_word_timing else ("box" if S["style"] == "box" else "phrase")
    up = (lambda x: x.upper()) if S["uppercase"] else (lambda x: x)
    styles = []
    box = style == "box"
    styles.append(_style(
        "Sub", S["font"], int(S["size"] * k * (0.75 if style in ("phrase", "box") else 1)),
        color(S["highlight"] if style == "karaoke" else S["color"]), color(S["color"]),
        color(S["outline"], 0x40 if box else 0), color("#000000", 0x80),
        3 if box else 1, max(4, S["outline_width"]) * k if box else S["outline_width"] * k,
        0 if box else S["shadow"], 2, int(h * S["position"] / 100)))
    styles.append(_style("Hook", HK["font"], int(HK["size"] * k), color(HK["color"]), color(HK["color"]),
                         color(HK["bg"]), color(HK["bg"]), 3, 18 * k, 0, 8, int(h * HK["position"] / 100)))
    for i, t in enumerate(preset.get("texts", [])):
        if t.get("text"):
            styles.append(_style(f"T{i}", t["font"], int(t["size"] * k), color(t["color"]), color(t["color"]),
                                 color(t["bg"]), color(t["bg"]), 3, 12 * k, 0, ALIGN.get(t["pos"], 2),
                                 int(h * t["margin"] / 100), ml=int(w * t["margin"] / 100),
                                 mr=int(w * t["margin"] / 100)))

    wm = preset.get("_watermark")
    if wm:  # водяной знак бесплатного тарифа
        styles.append(_style("WM", "DejaVu Sans", int(34 * k), color("#FFFFFF", 0x60), color("#FFFFFF", 0x60),
                             color("#000000", 0xA0), color("#000000", 0xA0), 1, 2, 0, 9,
                             int(h * 0.035), mr=int(w * 0.04)))

    ev = []
    if wm:
        ev.append((3, 0, duration, "WM", _esc(wm)))
    if S["enabled"]:
        if style in ("phrase", "box"):
            for s in segments:
                ev.append((0, s["start"], s["end"], "Sub", _esc(up(s["text"]))))
        elif style in ("word", "pop"):
            for s in segments:
                for wd in (s.get("words") or []):
                    tag = "{\\fscx70\\fscy70\\t(0,120,\\fscx108\\fscy108)\\t(120,200,\\fscx100\\fscy100)}" \
                        if style == "pop" else ""
                    ev.append((0, wd["start"], max(wd["end"], wd["start"] + 0.25), "Sub",
                               tag + _esc(up(wd["word"]))))
        else:  # karaoke
            for st, en, words in _groups(segments, max(1, S["words"])):
                parts = [f"{{\\k{max(1, int((we - ws) * 100))}}}{_esc(up(wd))}" for ws, we, wd in words]
                ev.append((0, st, max(en, st + 0.3), "Sub", " ".join(parts)))
    if hook and HK["enabled"]:
        ev.append((2, 0, min(duration, HK["duration"] or duration), "Hook",
                   "{\\fad(150,200)}" + _esc(hook)))
    for i, t in enumerate(preset.get("texts", [])):
        if t.get("text"):
            end = t["end"] if t["end"] else duration
            start = t["start"] if t["start"] >= 0 else max(0, duration + t["start"])
            if t["end"] < 0:
                end = max(0, duration + t["end"])
            ev.append((1, start, end, f"T{i}", _esc(t["text"])))

    out = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n"
           f"ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n{STYLE_FMT}\n" + "\n".join(styles) +
           "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"]
    for layer, st, en, sty, text in ev:
        out.append(f"Dialogue: {layer},{_ts(st)},{_ts(en)},{sty},,0,0,0,,{text}\n")
    path.write_text("".join(out), encoding="utf-8")
    return path


def build_cover_ass(path: Path, hook: str, preset: dict, w: int = 1080, h: int = 1920) -> Path:
    """Крупный заголовок по центру для обложки (+ водяной знак, если есть)."""
    HK = preset["hook"]
    k = min(w, h) / 1080
    text = _esc(hook or preset.get("name", ""))
    size = int((120 if len(text) < 24 else 96 if len(text) < 40 else 78) * k)
    styles = [_style("Cover", HK["font"], size, color(HK["color"]), color(HK["color"]), color(HK["bg"]),
                     color(HK["bg"]), 3, 26 * k, 0, 5, 0, ml=int(w * 0.07), mr=int(w * 0.07))]
    ev = [f"Dialogue: 1,{_ts(0)},{_ts(10)},Cover,,0,0,0,,{text}\n"]
    if preset.get("_watermark"):
        styles.append(_style("WM", "DejaVu Sans", int(34 * k), color("#FFFFFF", 0x60), color("#FFFFFF", 0x60),
                             color("#000000", 0xA0), color("#000000", 0xA0), 1, 2, 0, 9, int(h * 0.035),
                             mr=int(w * 0.04)))
        ev.append(f"Dialogue: 3,{_ts(0)},{_ts(10)},WM,,0,0,0,,{_esc(preset['_watermark'])}\n")
    path.write_text(f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n"
                    f"ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n{STYLE_FMT}\n" + "\n".join(styles) +
                    "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
                    + "".join(ev), encoding="utf-8")
    return path
