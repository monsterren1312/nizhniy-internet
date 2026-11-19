"""Генерация ASS-субтитров: крупные «тиктоковские» слова + заголовок-хук сверху."""
from pathlib import Path

import config


def _ts(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font},{sub_size},&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{outline},3,2,60,60,{sub_margin},1
Style: Hook,{font},{hook_size},&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,18,0,8,60,60,{hook_margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _groups(segments: list[dict], max_words: int = 3):
    """Группирует слова по 2-3 для динамичных субтитров."""
    for s in segments:
        words = s.get("words") or []
        if not words:
            yield s["start"], s["end"], [(s["start"], s["end"], s["text"])]
            continue
        for i in range(0, len(words), max_words):
            g = words[i:i + max_words]
            yield g[0]["start"], g[-1]["end"], [(w["start"], w["end"], w["word"]) for w in g]


def build_ass(path: Path, segments: list[dict], duration: float, hook: str = "",
              w: int = 1080, h: int = 1920, karaoke: bool = True, phrase_mode: bool = False) -> Path:
    out = [HEADER.format(w=w, h=h, font=config.FONT_NAME, sub_size=86, outline=6,
                         sub_margin=int(h * 0.22), hook_size=64, hook_margin=int(h * 0.09))]
    if hook:
        out.append(f"Dialogue: 1,{_ts(0)},{_ts(min(duration, 6.0))},Hook,,0,0,0,,{_esc(hook)}\n")
    if phrase_mode:
        # Целые фразы (для перевода — нет пословных таймкодов)
        for s in segments:
            text = _esc(s["text"])
            out.append(f"Dialogue: 0,{_ts(s['start'])},{_ts(s['end'])},Sub,,0,0,0,,{{\\fs64\\c&HFFFFFF&}}{text}\n")
    else:
        for start, end, words in _groups(segments):
            if karaoke:
                parts = []
                for ws, we, word in words:
                    cs = max(1, int((we - ws) * 100))
                    parts.append(f"{{\\k{cs}}}{_esc(word).upper()}")
                text = " ".join(parts)
            else:
                text = " ".join(_esc(wd).upper() for _, _, wd in words)
            out.append(f"Dialogue: 0,{_ts(start)},{_ts(max(end, start + 0.3))},Sub,,0,0,0,,{text}\n")
    path.write_text("".join(out), encoding="utf-8")
    return path
